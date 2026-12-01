# Ngăn SSRF hoặc đọc nội dung ngoài phạm vi qua dữ liệu đầu vào

## 1. Mục tiêu và bối cảnh

Backstage thường phải đọc nội dung từ Git provider, Catalog location, TechDocs, API bên ngoài hoặc file trong workspace của Scaffolder. Những thao tác này thường được thực hiện ở backend bằng quyền của service account hoặc integration token. Nếu URL hay đường dẫn đến từ dữ liệu người dùng mà không được kiểm soát, backend có thể bị lợi dụng để truy cập tài nguyên nội bộ hoặc đọc file ngoài phạm vi dự kiến.

Hai nhóm rủi ro cần phân biệt:

- **Server-Side Request Forgery (SSRF):** người dùng điều khiển request do Backstage backend gửi đi, khiến backend truy cập host, port hoặc địa chỉ IP không được phép.
- **Đọc nội dung ngoài phạm vi (out-of-scope read):** người dùng làm cho plugin đọc file, repository, object storage hoặc URL mà họ không có quyền truy cập trực tiếp, sau đó nội dung được đưa vào Catalog, task output hoặc response của API.

Hai rủi ro có thể xuất hiện cùng lúc. Ví dụ một Catalog descriptor dùng `$text` trỏ tới URL do người dùng kiểm soát; `UrlReaderService` đọc URL đó bằng integration credential của Backstage. Một ví dụ khác là custom Scaffolder action ghép đường dẫn do người dùng nhập vào workspace path rồi đọc file.

Trong developer portal DEVOPS_BACKSTAGE, Software Catalog và ownership metadata kết hợp với Software Templates, TechDocs và các tích hợp DevOps để tạo trải nghiệm tự phục vụ. Vì các thành phần này đọc repository, tài liệu và API bằng backend integrations, cần giới hạn rõ nội dung mà từng luồng được phép lấy.

Bài học thuộc chương **Bảo mật** của module `DEVOPS_BACKSTAGE`, tập trung vào trust boundary giữa dữ liệu đầu vào, URL reader, filesystem, credentials và network của backend. Sau bài học, bạn có thể:

1. Nhận diện các luồng đầu vào có thể khiến backend đọc URL hoặc file.
2. Giới hạn host, path, protocol và port được phép truy cập.
3. Ngăn redirect bypass, DNS rebinding và truy cập địa chỉ nội bộ.
4. Giới hạn Catalog placeholder và Scaffolder fetch theo nguồn tin cậy.
5. Dùng `resolveSafeChildPath` khi thao tác filesystem với đường dẫn từ input.
6. Bảo vệ proxy, custom action, integration credential và quyền đọc dữ liệu.
7. Viết kiểm thử cho SSRF, path traversal và truy cập repository ngoài phạm vi.

## 2. Hiểu trust boundary và đường đi của dữ liệu

### 2.1. Backend có thể truy cập nhiều tài nguyên hơn người dùng

Backstage backend thường có network access tới PostgreSQL, Kubernetes API, cloud metadata, Git provider, object storage, internal API và secret được cấu hình cho integrations. Một người dùng nội bộ có thể không truy cập trực tiếp các tài nguyên đó, nhưng có thể yêu cầu Backstage thực hiện thao tác đọc thay họ.

Các nguồn input đáng chú ý:

- Catalog `Location` URL và `catalog-info.yaml`.
- Placeholder `$text`, `$json`, `$yaml` trong Catalog descriptor.
- URL của `fetch:plain`, `fetch:template` và các custom Scaffolder actions.
- Repository host, owner, repo và path từ form.
- URL webhook, image, OpenAPI definition hoặc tài liệu do người dùng khai báo.
- `targetPath`, filename hoặc path được dùng trong custom action.
- Proxy route, query parameter hoặc header nếu backend cho phép chọn đích động.

### 2.2. Luồng SSRF điển hình

```mermaid
flowchart TD
    U["Người dùng / Catalog input / Template parameter"]
    V["Backend nhận URL hoặc host"]
    R["URL reader / HTTP client / proxy"]
    N["Network của Backstage"]
    I["Internal service, metadata endpoint hoặc host ngoài allowlist"]
    D["Response được trả về task, Catalog hoặc API"]
    U --> V --> R --> N --> I
    I --> D
```

Backend trở thành proxy cho request do input điều khiển. Nếu đích đến không được giới hạn, request có thể chạm vào endpoint nội bộ hoặc đọc dữ liệu bằng credential của backend.

### 2.3. Luồng đọc file ngoài workspace

```mermaid
flowchart TD
    U["Input filename / targetPath"]
    J["Ghép đường dẫn bằng path.join hoặc nối chuỗi"]
    F["Filesystem của backend"]
    S["File bí mật ngoài workspace"]
    O["Nội dung bị đưa vào output hoặc response"]
    U --> J --> F --> S --> O
```

Nếu input có thể thoát khỏi thư mục gốc được phép, custom action có thể đọc hoặc ghi file ở nơi khác. `path.join` và nối chuỗi chỉ tạo đường dẫn; chúng không chứng minh đường dẫn nằm trong workspace.

### 2.4. Backstage không sandbox plugin theo mặc định

Backstage threat model xem builder và operator là nhóm có độ tin cậy cao; plugin backend được cài đặt chạy trên host và có thể truy cập configuration, secrets cùng các tài nguyên mà process có quyền dùng. Người dùng nội bộ vẫn cần được xem là nguồn input không hoàn toàn đáng tin cậy đối với confidentiality và integrity.

Do đó, cần review plugin và custom action như code server-side có quyền thật. Không giả định plugin được cách ly chỉ vì nó nằm trong package riêng hoặc có tên module riêng.

## 3. URL Reader và Catalog: kiểm soát nguồn nội dung

### 3.1. UrlReaderService làm việc trong service context

`UrlReaderService` được dùng bởi Catalog và các plugin khác để đọc nội dung từ URL hoặc tích hợp source control. Backend đọc nội dung bằng quyền của integration đã cấu hình, ví dụ GitHub App hoặc token của service account.

Điểm cần nhớ: `UrlReaderService` hoạt động bằng service context và không tự tích hợp với Backstage Permission Framework theo từng người dùng. Một người dùng có thể khiến Catalog đọc nội dung từ repository mà chính họ không có quyền đọc, nếu backend integration có quyền đó và nguồn được cho phép.

Ví dụ:

- User đăng ký `catalog-info.yaml` trong repository.
- Descriptor chứa `$text` trỏ tới file khác trong repository hoặc URL tuyệt đối.
- Catalog placeholder processor yêu cầu `UrlReaderService` tải file.
- Backend sử dụng integration credential để đọc nội dung.
- Nội dung được resolve và có thể xuất hiện trong entity đã xử lý.

Nếu chính sách tổ chức yêu cầu người dùng chỉ đọc được tài liệu mà họ có quyền trực tiếp, phải thiết kế delegated user credentials hoặc tắt/thay resolver có khả năng đọc thay user. Allowlist host không thay thế kiểm tra quyền repository.

### 3.2. `$text`, `$json` và `$yaml` là các điểm đọc nội dung

Catalog descriptor hỗ trợ:

- `$text`: đọc nội dung file và chèn dưới dạng chuỗi.
- `$json`: đọc file và parse JSON.
- `$yaml`: đọc file và parse YAML.

Nguồn có thể là URL tuyệt đối được hỗ trợ bởi integration hoặc đường dẫn tương đối so với thư mục chứa `catalog-info.yaml`. Vì vậy, một descriptor không chỉ chứa metadata; nó còn có thể yêu cầu backend tải thêm nội dung.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $text: https://github.com/acme/payments-api/blob/main/openapi.yaml
```

Chỉ cho phép descriptor từ repository và branch đã được tổ chức tin cậy. Nếu Catalog nhận descriptor từ nguồn mà user có thể tự do sửa, hãy review việc sử dụng placeholder và các URL tuyệt đối.

### 3.3. Giới hạn `backend.reading.allow`

`backend.reading.allow` là allowlist của các host mà backend được phép đọc nội dung. Giữ danh sách này tối thiểu và chỉ thêm nguồn cần thiết. Có thể giới hạn cả path:

```yaml
backend:
  reading:
    allow:
      - host: github.com
        paths:
          - /acme/platform-catalog/
      - host: gitlab.acme.example
        paths:
          - /platform/
      - host: docs.acme.example
        paths:
          - /public-api/
```

Ví dụ trên minh họa chính sách theo host và path; hãy kiểm tra cú pháp wildcard/path với phiên bản Backstage đang chạy. Ưu tiên hostname cụ thể thay vì wildcard rộng như toàn bộ subdomain của một domain.

Nguyên tắc cấu hình:

- Không thêm `localhost`, loopback, private network, cloud metadata endpoint hoặc host quản trị nội bộ vào allowlist chỉ để “cho tiện”.
- Không allow toàn bộ domain của Git provider nếu chỉ cần một tổ chức/repository cụ thể.
- Dùng `paths` khi chỉ cần một khu vực trong host.
- Kiểm tra allowlist khi thêm integration mới hoặc mở Catalog import cho user.
- Review custom `UrlReader` implementations với cùng tiêu chuẩn.

Allowlist host/path giới hạn nơi URL reader có thể đọc. Nó không xác định user nào có quyền đọc repository cụ thể. Nếu cần phân quyền theo user, dùng cơ chế credential/authorization tương ứng hoặc giới hạn resolver.

### 3.4. Redirect có thể làm sai lệch đích đến

Một URL ban đầu có thể nằm trong allowlist nhưng trả HTTP redirect sang host hoặc path khác. Nếu HTTP client tự động follow redirect mà không kiểm tra lại đích đến, allowlist ban đầu có thể bị bypass.

Backstage đã có một advisory về SSRF trong `FetchUrlReader`:

- Công bố ngày 21-01-2026: `GHSA-q2x5-4xjx-c6p9`.
- Các dải bị ảnh hưởng: thấp hơn `0.12.2`; từ `0.13.0` đến trước `0.13.2`; và từ `0.14.0` đến trước `0.14.1`.
- Các bản vá được advisory liệt kê gồm `0.12.2`, `0.13.2`, `0.14.1` và `0.15.0`.
- Nguyên nhân là reader tự động follow redirect từ host được allow sang URL nội bộ hoặc URL nhạy cảm ngoài allowlist.

Hãy nâng cấp theo release train Backstage tương thích và kiểm tra dependency đã resolved trong lockfile. Không chỉ sửa version trực tiếp của một package nếu việc đó làm lệch dependency matrix của Backstage.

Từ Backstage v1.47.0, `coreServices.urlReader` kiểm tra redirect chain theo `backend.reading.allow`. Nếu hệ thống cần redirect sang host khác, host đích cũng phải được allow rõ ràng. Với custom HTTP client, phải tự kiểm tra từng redirect hop hoặc tắt redirect tự động.

### 3.5. Allowlist phải đi cùng network egress policy

Không dựa duy nhất vào cấu hình ứng dụng. Network policy/firewall nên chặn backend truy cập tới:

- Loopback và địa chỉ của chính host.
- Private IPv4 ranges và IPv6 unique-local.
- Link-local và cloud instance metadata.
- Control plane, Kubernetes API hoặc database nếu plugin không cần gọi trực tiếp.
- Các port không được sử dụng trong luồng tích hợp.

Áp dụng deny-by-default cho outbound traffic, sau đó mở đúng đích mà Backstage cần. Nếu một URL reader có lỗ hổng hoặc allowlist bị cấu hình rộng, network egress vẫn giới hạn được mức ảnh hưởng.

## 4. Xác thực URL và chống SSRF

### 4.1. Không nhận URL tùy ý nếu chỉ cần chọn một repository

Nếu nghiệp vụ chỉ cần chọn repository, hãy nhận các trường có cấu trúc như provider, organization, repository và path. Backend tự xây URL từ integration đã cấu hình. Tránh nhận một chuỗi URL tùy ý rồi gọi `fetch()` trực tiếp.

Ví dụ input tốt:

```json
{
  "provider": "github",
  "owner": "acme",
  "repo": "payments-api",
  "path": "catalog-info.yaml"
}
```

Backend ánh xạ provider tới integration đã cấu hình, kiểm tra owner/repo/path rồi sử dụng reader tương ứng. Không cho user gửi `targetUrl` bất kỳ nếu chức năng không thực sự cần.

### 4.2. Parse URL bằng parser chuẩn và allowlist chính xác

Nếu nghiệp vụ bắt buộc nhận URL, hãy parse bằng `URL` thay vì dùng regex để kiểm tra toàn bộ URL. Ví dụ custom action chỉ chấp nhận một số repository trên GitHub:

```ts
import { isIP } from 'node:net';
import { InputError } from '@backstage/errors';

const allowedHosts = new Set(['github.com']);
const allowedOwners = new Set(['acme']);
const allowedRepos = new Set(['payments-api']);

export function parseRepositoryUrl(input: string): URL {
  let url: URL;

  try {
    if (input !== input.trim()) {
      throw new Error('Unexpected whitespace');
    }
    url = new URL(input);
  } catch {
    throw new InputError('Repository URL is invalid');
  }

  const host = url.hostname.toLowerCase().replace(/\.$/, '');
  const pathParts = url.pathname.split('/').filter(Boolean);

  if (
    url.protocol !== 'https:' ||
    url.username !== '' ||
    url.password !== '' ||
    url.search !== '' ||
    url.hash !== '' ||
    (url.port !== '' && url.port !== '443') ||
    isIP(host) !== 0 ||
    !allowedHosts.has(host)
  ) {
    throw new InputError('Repository URL is not allowed');
  }

  if (
    pathParts.length !== 2 ||
    !allowedOwners.has(pathParts[0].toLowerCase()) ||
    !allowedRepos.has(pathParts[1].toLowerCase())
  ) {
    throw new InputError('Repository owner or name is not allowed');
  }

  return url;
}
```

Đây là lớp kiểm tra cú pháp, protocol, host, port và owner. Nó chưa đủ để tự chống DNS rebinding, redirect hoặc path normalization ở upstream. Nếu dùng URL để kết nối mạng, vẫn cần egress policy và kiểm tra địa chỉ đích tại thời điểm kết nối.

Ví dụ này chỉ nhận URL gốc của repository đã liệt kê trong allowlist. Nếu nghiệp vụ cần đọc một file cụ thể, hãy nhận path ở field riêng, giới hạn thư mục/đuôi file, chuẩn hóa path và kiểm tra nó nằm trong repository được phép trước khi gọi reader.

### 4.3. Kiểm tra scheme, port và URL authority

Chỉ cho phép scheme cần thiết, thường là `https:`. Từ chối:

- `file:`, `ftp:`, `gopher:`, `data:` và scheme không nằm trong hợp đồng nghiệp vụ.
- URL chứa username/password.
- Port không được phê duyệt.
- IP literal nếu luồng tích hợp chỉ chấp nhận hostname.
- Host không khớp chính xác allowlist.
- URL có fragment/query không cần thiết nếu chúng có thể làm thay đổi cách upstream xử lý.

Không dùng denylist như “chặn chuỗi localhost” hoặc regex đơn giản. Parser URL có thể chuẩn hóa IPv4/IPv6, encoding và authority theo cách khác với kiểm tra chuỗi thủ công.

### 4.4. DNS rebinding và TOCTOU

Một hostname được allow có thể resolve sang IP khác theo thời gian. Nếu ứng dụng kiểm tra DNS một lần rồi HTTP client tự resolve lần nữa khi kết nối, kết quả kiểm tra và địa chỉ thực tế có thể khác nhau. Đây là dạng time-of-check/time-of-use (TOCTOU).

Với custom HTTP client hoặc chức năng fetch URL động:

1. Resolve cả A và AAAA records.
2. Kiểm tra mọi địa chỉ trả về; từ chối loopback, private, link-local, multicast, reserved và địa chỉ nội bộ không được phép.
3. Kết nối tới chính địa chỉ IP đã xác thực, tránh DNS lookup thứ hai không được kiểm soát.
4. Vẫn giữ hostname gốc cho HTTP Host header, TLS SNI và certificate verification.
5. Lặp lại policy cho redirect, retry và fallback connection.

Không tự viết DNS/IP security bằng một đoạn kiểm tra `dns.lookup()` rồi gọi `fetch(hostname)`. Cách đó vẫn có thể resolve lần nữa ở bước kết nối. Hãy dùng outbound proxy/HTTP transport có khả năng pin địa chỉ đã xác thực hoặc dùng network egress gateway thực thi chính sách này.

### 4.5. Kiểm tra từng redirect hop

Nếu redirect được cho phép:

- Parse URL đích mới.
- Kiểm tra scheme, hostname, port và path theo allowlist.
- Không tự động forward Authorization, Cookie hoặc integration token sang origin khác.
- Giới hạn số redirect và phát hiện loop.
- Revalidate DNS/IP trước khi kết nối đến từng đích.

Nếu không cần redirect, tắt redirect follow và trả lỗi cho caller. Đối với `coreServices.urlReader`, dùng phiên bản Backstage có redirect validation và khai báo mọi redirect destination cần thiết trong allowlist.

### 4.6. Giới hạn response và thời gian

SSRF không chỉ là đọc metadata. Endpoint do attacker kiểm soát còn có thể trả response rất lớn hoặc giữ connection lâu để tiêu tốn tài nguyên.

- Đặt connect timeout và total request timeout.
- Giới hạn response size và số lượng file khi dùng `readTree`.
- Chỉ nhận content type cần thiết.
- Không tải archive không giới hạn kích thước.
- Giới hạn số request đồng thời và tốc độ theo user/task.
- Không ghi raw response hoặc secret vào log.

## 5. Scaffolder: giới hạn nguồn fetch và quyền SCM

### 5.1. RepoUrlPicker là kiểm soát giao diện

`RepoUrlPicker` hỗ trợ `allowedHosts`, `allowedOwners` và `allowedRepos` để giới hạn lựa chọn trong form:

```yaml
parameters:
  - title: Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme
          allowedRepos:
            - payments-api
```

Đây là kiểm soát trải nghiệm người dùng và validation của form. Custom action hoặc backend API vẫn phải xác thực lại input, vì request có thể được gửi trực tiếp mà không đi qua UI.

### 5.2. Chỉ fetch từ nguồn template tin cậy

Các action `fetch:plain`, `fetch:template`, `fetch:plain:file` và `fetch:template:file` có thể đọc nội dung từ source được chỉ định. Hãy:

- Giữ template source trong repository/branch được quản lý.
- Tránh để user nhập URL tùy ý làm source của action.
- Dùng relative path như `./template` khi muốn đọc thư mục con thuộc template hiện tại.
- Không đặt template base ở root filesystem hoặc một thư mục quá rộng.
- Kiểm tra URL và path ở backend khi custom action thực hiện fetch.
- Giới hạn danh sách integration hosts trong `app-config.yaml`.

`RepoUrlPicker.allowedHosts` không giới hạn tất cả URL mà một custom action có thể fetch. Nó chỉ điều khiển field picker tương ứng.

### 5.3. Dùng user credential khi cần quyền theo người dùng

Backstage có cấu hình:

```yaml
scaffolder:
  requireScmUserCredentials: true
```

Khi bật, các built-in SCM actions được hỗ trợ yêu cầu token do user đã đăng nhập cung cấp cho thao tác tương ứng. Cấu hình này cũng áp dụng với các fetch actions GitHub/GitLab được tài liệu nêu rõ, gồm `fetch:plain`, `fetch:plain:file`, `fetch:template` và `fetch:template:file`.

Phạm vi này không tự động áp dụng cho mọi custom action hoặc mọi custom SCM reader. Hãy xác minh từng action có sử dụng delegated user token hay service credential. Nếu action dùng token có quyền đọc toàn tổ chức, mọi user được phép chạy action có thể gián tiếp đọc nội dung mà token đó truy cập được.

### 5.4. Phân biệt user credential và service credential

| Credential | Ai sở hữu quyền? | Rủi ro cần kiểm soát |
| --- | --- | --- |
| User-delegated token | User đã đăng nhập | Scope, expiry, consent và cách truyền token |
| Integration/service token | Backstage service account | User có thể tận dụng quyền rộng của backend |
| Static token trong config | Operator | Lộ secret, scope quá rộng và rotation |

Ưu tiên delegated user credentials khi nghiệp vụ yêu cầu giữ nguyên quyền truy cập của từng user. Nếu cần service credential cho automation, hãy giới hạn repository/organization và chỉ trả về dữ liệu mà user được phép thấy theo policy ứng dụng.

## 6. Path traversal và đọc file ngoài workspace

### 6.1. Không ghép đường dẫn từ input bằng nối chuỗi

Ví dụ không an toàn:

```ts
const filename = ctx.input.filename;
const target = ctx.workspacePath + '/' + filename;
const contents = await fs.readFile(target, 'utf8');
```

Input có thể chứa path segment thoát khỏi workspace. `path.join`, `path.resolve` hoặc nối chuỗi đơn thuần không phải là kiểm soát authorization cho filesystem.

### 6.2. Dùng resolveSafeChildPath

Backstage cung cấp `resolveSafeChildPath` trong `@backstage/backend-plugin-api`. Hàm này resolve path từ base và bảo đảm kết quả nằm trong hoặc trỏ tới base path:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import fs from 'fs-extra';

export const readWorkspaceFile = async (
  workspacePath: string,
  filename: string,
) => {
  if (filename.trim() === '') {
    throw new InputError('Filename is required');
  }

  const safePath = resolveSafeChildPath(workspacePath, filename);
  return fs.readFile(safePath, 'utf8');
};
```

Với custom Scaffolder action, `ctx.workspacePath` là base phù hợp cho file thuộc task workspace. Không thay base bằng root filesystem, thư mục home hoặc thư mục chứa secrets.

### 6.3. Bảo vệ cả read và write

Dùng `resolveSafeChildPath` cho mọi filesystem operation có path chịu ảnh hưởng từ input:

- `readFile`, `createReadStream`.
- `writeFile`, `outputFile`.
- `copy`, `move`, `remove`.
- Tạo thư mục, giải nén archive và xử lý file upload.

Ví dụ ghi file:

```ts
const safePath = resolveSafeChildPath(ctx.workspacePath, ctx.input.filename);
await fs.outputFile(safePath, ctx.input.contents);
```

Hàm này giới hạn path theo base; nó không thay thế kiểm tra loại file, quyền nghiệp vụ hoặc kiểm soát nội dung. Với archive extraction, cần kiểm tra từng entry và symlink để không cho file giải nén thoát khỏi destination.

### 6.4. Kiểm soát symlink và base directory

Path có vẻ nằm trong workspace vẫn có thể trỏ qua symlink tới nơi khác. Hãy:

- Dùng bản Backstage hiện hành có các bản sửa path resolution/symlink handling.
- Không cho untrusted input tạo symlink trong workspace trước khi action đọc file.
- Tạo workspace riêng cho mỗi task và chỉ đọc dữ liệu thuộc task đó.
- Không dùng một thư mục base quá rộng.
- Kiểm tra file type và symlink khi giải nén hoặc copy cây thư mục.

Backstage từng sửa vấn đề path traversal trong `resolveSafeChildPath` và tiếp tục cải thiện symlink handling trong Scaffolder. Không tự triển khai một hàm kiểm tra path bằng `startsWith(basePath)`; so sánh chuỗi không xử lý đầy đủ separator, case sensitivity, encoding và symlink.

## 7. Proxy và backend integration

### 7.1. Proxy target phải là cấu hình tin cậy

Backstage proxy route nên trỏ tới upstream cố định được operator cấu hình. Không tạo endpoint kiểu `/proxy?target=<user-url>` rồi chuyển tiếp request đến target đó.

Ví dụ:

```yaml
proxy:
  endpoints:
    /build-status:
      target: https://ci.acme.example/api/
      credentials: require
      allowedMethods:
        - GET
```

`credentials: require` là mặc định: caller cần Backstage user/service credentials và credential đó không được forward tự động tới target. `allowedMethods: ['GET']` giới hạn endpoint chỉ đọc. Hãy cấu hình upstream host cố định và giới hạn path/header theo nhu cầu.

### 7.2. Hạn chế header được forward

Proxy chỉ forward các request headers an toàn theo mặc định. Nếu cần forward `Authorization`, phải cấu hình `allowedHeaders` rõ ràng. Không mở forward `Cookie`, Authorization hoặc header nhận diện nội bộ tới host ngoài phạm vi.

Tránh:

- `credentials: dangerously-allow-unauthenticated` cho endpoint chứa dữ liệu nội bộ.
- `allowedHeaders: ['*']` hoặc forward toàn bộ header.
- Cho client thay target host bằng header/query/body.
- Cấu hình `backend.auth.dangerouslyDisableDefaultAuthPolicy: true` mà không hiểu ảnh hưởng tới proxy credentials.

`credentials: dangerously-allow-unauthenticated` bỏ yêu cầu Backstage credential ở proxy layer. Nếu ứng dụng bật `backend.auth.dangerouslyDisableDefaultAuthPolicy`, cấu hình `credentials` không còn tác dụng như mong đợi và proxy hành xử như cho phép unauthenticated.

### 7.3. Khi cần dynamic target

Nếu nghiệp vụ bắt buộc chọn một upstream trong số nhiều hệ thống:

1. Nhận một identifier ổn định như `providerId` hoặc `clusterId`, không nhận URL tùy ý.
2. Tra cứu identifier trong cấu hình server-side.
3. Kiểm tra caller có quyền sử dụng upstream đó.
4. Áp dụng URL allowlist, DNS/IP validation và egress policy.
5. Không forward credential giữa các origin.
6. Ghi audit actor, target ID và kết quả.

## 8. Phân quyền và giới hạn dữ liệu trả về

### 8.1. Permission check không tự động bảo vệ UrlReader

Permission Framework bảo vệ các operation mà plugin đã tích hợp permission checks. `UrlReaderService` hoạt động trong service context; việc Catalog user có quyền đăng ký Location không có nghĩa họ có quyền đọc mọi nội dung mà backend integration token có thể truy cập.

Với nguồn dữ liệu nhạy cảm:

- Giới hạn ai được đăng ký/refresh Location.
- Review permission `catalog.location.analyze` cho Catalog location analysis và permission phù hợp cho luồng import.
- Tắt hoặc thay resolver `$text`/`$json`/`$yaml` nếu không thể bảo đảm quyền đọc.
- Dùng delegated user credential nếu cần áp dụng quyền của user tại source control.
- Giới hạn response fields và không trả raw file/token ra frontend.

### 8.2. Giảm quyền của integration token

- Tạo GitHub App hoặc service account chỉ đọc các repository cần thiết.
- Không dùng organization owner token cho Catalog reader.
- Tách credential read-only khỏi credential publish/mutation.
- Tách integration theo environment và nhóm dữ liệu nhạy cảm.
- Rotate token và theo dõi usage bất thường.

### 8.3. Kiểm soát nội dung được đưa vào Catalog/task

Đọc được file không có nghĩa nên đưa toàn bộ nội dung vào entity hoặc task output. Trước khi trả dữ liệu:

- Chỉ chọn field cần thiết.
- Loại bỏ secrets, private keys, tokens và credentials.
- Giới hạn kích thước text/JSON/YAML.
- Không đưa raw upstream error chứa URL nội bộ hoặc header.
- Tránh lưu nội dung nhạy cảm vào Scaffolder task logs hoặc audit event.

## 9. Kiểm thử bảo mật

### 9.1. Ma trận SSRF

| Input/điều kiện | Kết quả mong đợi |
| --- | --- |
| Host nằm trong allowlist và path hợp lệ | Được đọc theo đúng integration |
| Host ngoài allowlist | Bị từ chối trước khi gửi request |
| Scheme không phải HTTPS | Bị từ chối |
| URL có username/password | Bị từ chối |
| Port không được phép | Bị từ chối |
| IP literal hoặc hostname resolve vào private IP | Bị từ chối bởi policy mạng/transport |
| Host allowlist redirect sang host khác | Redirect bị chặn hoặc đích mới phải được xác thực lại |
| Redirect loop hoặc quá nhiều hop | Request bị dừng |
| DNS trả cả public và private IP | Từ chối nếu có địa chỉ không được phép |
| Upstream trả response quá lớn hoặc timeout | Request bị giới hạn và kết thúc an toàn |

### 9.2. Ma trận đọc ngoài phạm vi

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Catalog `$text` đọc file trong repository được phép | Đọc thành công |
| `$text` trỏ tới host không được allow | Catalog processing bị từ chối |
| User đăng ký descriptor trỏ tới private repository bằng service token rộng | Policy ngăn user đọc ngoài phạm vi hoặc token được thu hẹp |
| Scaffolder input chọn owner/repo ngoài allowlist | Backend action từ chối |
| Custom action nhận `../../...` làm filename | `resolveSafeChildPath` từ chối |
| Symlink trong workspace trỏ ra ngoài base | Không được đọc/ghi ngoài workspace |
| User gọi proxy với method không được phép | Proxy trả lỗi và không forward request |
| Proxy request chứa header nhạy cảm không allow | Header không được forward |

### 9.3. Kiểm thử custom action và reader

- Unit test URL parser với URL sai cú pháp, scheme, host, port và path.
- Mock HTTP client để kiểm tra redirect chain và giới hạn response.
- Mock DNS/egress gateway để kiểm tra A/AAAA và địa chỉ private.
- Dùng temporary workspace để test path traversal, absolute path và symlink.
- Kiểm tra input bị sửa trực tiếp qua API, bỏ qua form UI.
- Kiểm tra log không chứa token, Authorization header hoặc file content nhạy cảm.
- Dùng sandbox network/repository; không thử request tới cloud metadata hoặc hệ thống production thật.

## 10. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Catalog không đọc được descriptor | Host/path không nằm trong `backend.reading.allow` | Kiểm tra hostname, path và integration |
| URL ban đầu được allow nhưng fetch thất bại sau redirect | Redirect destination chưa được allow | Thêm đúng đích tin cậy hoặc bỏ redirect |
| User đọc được file private dù không có quyền repository | UrlReader dùng service credential | Giới hạn token, dùng delegated credential hoặc thay resolver |
| `fetch:template` đọc sai source | Template base URL/path không đúng | Dùng source repository tin cậy và relative path |
| Custom action đọc được file ngoài workspace | Dùng path join/nối chuỗi thay vì safe child path | Dùng `resolveSafeChildPath` với base hẹp |
| Path an toàn nhưng vẫn thoát qua symlink | Workspace cho phép input tạo symlink hoặc dependency cũ | Cập nhật Backstage và kiểm tra symlink |
| Proxy gọi được endpoint không cần đăng nhập | `dangerously-allow-unauthenticated` hoặc default auth policy bị tắt | Khôi phục auth policy và dùng `credentials: require` |
| Proxy forward Authorization tới host ngoài | `allowedHeaders` cấu hình quá rộng | Chỉ allow header cần thiết và kiểm tra target |
| URL parser cho phép hostname lạ | Dùng regex hoặc suffix matching không chặt | Dùng parser chuẩn và exact allowlist |
| Request vẫn tới private IP dù host hợp lệ | DNS rebinding hoặc DNS lookup lần hai | Pin IP đã xác thực và chặn egress |

## 11. Quy trình mẫu cho DEVOPS_BACKSTAGE

Giả sử Backstage cần ingest Catalog metadata từ GitHub, đọc OpenAPI definition, chạy Scaffolder template và hiển thị trạng thái CI:

1. Operator cấu hình `backend.reading.allow` chỉ gồm Git host và path cần đọc.
2. Git integration dùng credential read-only và chỉ truy cập organization/repository cần thiết.
3. Catalog Location chỉ được đăng ký từ source repository được kiểm soát; review mọi `$text`, `$json` và `$yaml`.
4. Nếu người dùng không được phép đọc repository private, không dùng service credential rộng để đọc thay họ; dùng delegated credentials hoặc tắt resolver tương ứng.
5. Scaffolder dùng `RepoUrlPicker` với `allowedHosts`, `allowedOwners`, `allowedRepos`, đồng thời backend/custom action validate lại.
6. Bật `scaffolder.requireScmUserCredentials` nếu cần các built-in SCM action dùng token của user theo phạm vi được hỗ trợ.
7. Custom action chỉ đọc/ghi trong `ctx.workspacePath` qua `resolveSafeChildPath`.
8. Proxy chỉ có upstream cố định, `credentials: require`, method GET và header tối thiểu.
9. Network egress chặn metadata/private ranges và chỉ mở các đích tích hợp cần thiết.
10. CI chạy test URL validation, redirect, path traversal, symlink và permission trước khi publish backend.

## 12. Bài tập thực hành

Một Backstage portal tích hợp Catalog với GitHub Enterprise, Scaffolder và hệ thống CI nội bộ. Người dùng có thể đăng ký Catalog Location, chọn repository để tạo service mới và xem build logs.

Hãy thiết kế:

1. `backend.reading.allow` chỉ cho phép host/path của GitHub Enterprise và tài liệu public cần thiết.
2. Quy tắc xử lý `$text`, `$json`, `$yaml` để không đọc repository ngoài quyền user.
3. URL validator chỉ cho phép HTTPS, host, owner, repo và path được tổ chức duyệt.
4. Egress policy chặn loopback, private IP, link-local và cloud metadata.
5. Redirect policy kiểm tra lại mọi hop và không forward credential sang origin khác.
6. Scaffolder template dùng `RepoUrlPicker` với allowed host/owner/repository.
7. Custom action dùng `resolveSafeChildPath` cho filename và target path.
8. Proxy CI chỉ cho phép GET, yêu cầu Backstage credentials và chỉ forward header cần thiết.
9. Test matrix cho SSRF, DNS rebinding, redirect, path traversal, symlink và private repository read.

**Tiêu chí hoàn thành:** không có đường đi nào cho input tùy ý khiến backend truy cập host ngoài allowlist hoặc đọc file ngoài base; redirect/DNS được kiểm tra; URL reader không trở thành quyền đọc thay user ngoài chính sách; Scaffolder và proxy dùng credential tối thiểu; các trường hợp từ chối được kiểm thử.

## Tài liệu tham khảo chính thức

- [Backstage – Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage – Catalog Descriptor Format and Substitutions](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage – FetchUrlReader API](https://backstage.io/api/next/classes/_backstage_backend-defaults.packages_backend-defaults_src_entrypoints_urlReader.FetchUrlReader.html)
- [Backstage – Security Advisory GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9)
- [Backstage – Release v1.47.0: Redirect Validation](https://backstage.io/docs/releases/v1.47.0/)
- [Backstage – Adding Software Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage – resolveSafeChildPath API](https://backstage.io/api/next/functions/_backstage_backend-plugin-api.index.resolveSafeChildPath.html)
- [OWASP – SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
