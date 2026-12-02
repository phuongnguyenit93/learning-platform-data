# Kiểm soát đường dẫn và dữ liệu thực thi trong custom action

## Mục tiêu học tập

Sau bài học, bạn có thể:
1. Mô tả luồng dữ liệu từ template parameters đến custom action handler, workspace, output và log.
2. Xác thực input ở backend bằng schema trước khi thực thi.
3. Giới hạn thao tác file trong workspace bằng resolveSafeChildPath.
4. Ngăn path traversal, Zip Slip, command injection và SSRF.
5. Bảo vệ secrets, output, log và quyền thực thi.
6. Kiểm thử custom action với các trường hợp tấn công và retry.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata ownership, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Custom action có thể tạo repository, ghi file cấu hình, cấp tài nguyên cloud hoặc gọi pipeline. Vì action chạy ở backend và có thể sử dụng credential của tổ chức, kiểm soát đường dẫn và dữ liệu thực thi là một phần của ranh giới bảo mật của portal.

## 1. Custom action nằm ở đâu trong luồng thực thi?

Software Template mô tả form parameters, các bước và input cho từng action. Người dùng nhập dữ liệu ở frontend; Scaffolder backend dựng step input, tìm action theo ID và gọi handler tương ứng.

```mermaid
flowchart TD
    USER[Người dùng điền form] --> PARAM[Template parameters]
    PARAM --> TEMPLATE[Template steps và expressions]
    TEMPLATE --> TASK[Scaffolder task]
    TASK --> ACTION[Custom action handler]
    ACTION --> INPUT[ctx.input]
    ACTION --> WS[ctx.workspacePath và filesystem]
    ACTION --> EXT[API / Git / cloud / process]
    ACTION --> OUT[ctx.output]
    ACTION --> LOG[ctx.logger và task events]
```

Các vùng dữ liệu có mức tin cậy khác nhau:

| Nguồn | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Người dùng | Tên service, namespace, repository, file path | Xem là untrusted input; validate ở backend |
| Template author | Action ID, step input, biểu thức Nunjucks | Chỉ cho người được tin cậy tạo và cập nhật template |
| Template source | File skeleton, script, metadata | Chỉ đọc từ SCM/source đã được kiểm soát |
| Backend configuration | Host allowlist, credential reference, policy | Bảo vệ integrity; chỉ operator được thay đổi |
| Secret | Git token, cloud token, registry credential | Chỉ cấp cho action cần dùng; không log hoặc output |
| External response | API response, archive, file tải về | Xem là dữ liệu không tin cậy; kiểm tra trước khi ghi hoặc xử lý |

Một giá trị có kiểu string hợp lệ vẫn có thể chứa path traversal, command fragment hoặc URL nguy hiểm. Schema xác nhận hình dạng dữ liệu; logic của action phải kiểm tra thêm phạm vi và ý nghĩa nghiệp vụ.

## 2. Threat model của Scaffolder và custom action

Theo Backstage Threat Model, scaffolding jobs mặc định thực thi trực tiếp trên host machine, bao gồm cả custom action. Scaffolder thường có credential đủ quyền tạo repository hoặc thay đổi tài nguyên ở hệ thống bên ngoài. Template input do người dùng cung cấp có thể khiến hành động phá hủy tài nguyên do lỗi hoặc cố ý.

Điều này dẫn tới ba nguyên tắc:

1. Custom action là mã backend có quyền của tiến trình Scaffolder; không xem nó như một sandbox riêng.
2. Template, module và package action phải được review như mã có thể thực thi.
3. Quyền của backend phải được giới hạn và action phải kiểm tra từng resource/action trước khi tạo side effect.

Backstage dùng một closed interpreter cho biểu thức template Nunjucks để không cho template truy cập trực tiếp Node.js process. Điều đó không biến custom action thành mã an toàn tự động: handler vẫn chạy trong backend process và có thể dùng filesystem, network, config hoặc credential được inject.

Nếu cần cách ly mạnh hơn, cân nhắc chạy Scaffolder worker trong container hoặc workload riêng với filesystem mount, network egress và service account giới hạn. Tách deployment giảm phạm vi ảnh hưởng; nó không thay thế việc validate input và kiểm tra quyền trong action.

## 3. Xác thực input ở backend

### 3.1. Form schema không phải hàng rào bảo mật duy nhất

Template parameters thường dùng JSON Schema để dựng form. Các thuộc tính như required, enum, minLength, maxLength và ui:options giúp trải nghiệm nhập liệu tốt hơn. Nhưng dữ liệu cuối cùng vẫn cần được kiểm tra ở action handler.

Lý do:

- Template có thể được gọi qua API hoặc dry-run.
- Template author có thể thay đổi step input.
- Nhiều template có thể gọi cùng một action.
- Giá trị có thể được tạo bởi expression hoặc step output, không nhất thiết do người dùng gõ trực tiếp.
- Một action có thể được gọi từ template khác sau này.

Vì vậy, custom action phải tự định nghĩa schema.input và kiểm tra quy tắc nghiệp vụ trong handler.

### 3.2. Schema với Zod

Backstage hỗ trợ Zod schema cho input và output của custom action. Ví dụ action tạo một file cấu hình YAML bên trong workspace:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import path from 'node:path';
import { type z } from 'zod/v3';

export const createConfigFileAction = () =>
  createTemplateAction({
    id: 'devops:config:create',
    description: 'Create a configuration file in the task workspace',
    schema: {
      input: {
        relativePath: z =>
          z.string().min(1).max(120)
            .regex(/^config\/[A-Za-z0-9][A-Za-z0-9._/-]*\.ya?ml$/)
            .refine(
              value => value.split('/').every(
                part => part.length > 0 && part !== '.' && part !== '..',
              ),
              'Path segments must be ordinary relative names',
            ),
        contents: z => z.string().max(256_000),
      },
      output: {
        relativePath: z => z.string(),
      },
    },
    async handler(ctx) {
      const targetPath = resolveSafeChildPath(
        ctx.workspacePath,
        ctx.input.relativePath,
      );
      await fs.ensureDir(path.dirname(targetPath));
      await fs.writeFile(targetPath, ctx.input.contents, {
        encoding: 'utf8',
        flag: 'wx',
      });
      ctx.output('relativePath', ctx.input.relativePath);
    },
  });
```

Ví dụ này kết hợp nhiều lớp kiểm soát:

- Action chỉ chấp nhận file nằm dưới thư mục config.
- Path có giới hạn độ dài và phần mở rộng YAML.
- Các segment rỗng, dấu chấm và dấu hai chấm traversal bị từ chối.
- resolveSafeChildPath kiểm tra path con nằm trong workspace.
- writeFile với flag wx từ chối ghi đè file đã tồn tại.
- Output chỉ trả relative path, không trả nội dung file hoặc secret.

Schema là một hợp đồng input có kiểu dữ liệu. Các điều kiện như quyền tạo file, thư mục được phép, tên namespace hoặc quyền publish vẫn cần được kiểm tra trong handler.

### 3.3. Allowlist thay vì blacklist

Ưu tiên định nghĩa giá trị hợp lệ:

- Namespace chỉ thuộc danh sách namespace được quản trị.
- Environment chỉ gồm development, staging hoặc production đã cấu hình.
- Repository host chỉ nằm trong SCM integration được phê duyệt.
- File path chỉ nằm trong thư mục action cần quản lý.
- Resource type chỉ gồm loại mà action thực sự hỗ trợ.

Không dựa vào một danh sách blacklist các chuỗi như ../, ;, && hoặc $(). Những chuỗi nguy hiểm có nhiều cách mã hóa và biểu diễn khác nhau.

### 3.4. Giới hạn kích thước và độ phức tạp

Input string có thể quá lớn, object có thể có quá nhiều phần tử và archive có thể giải nén thành hàng triệu file. Hãy giới hạn độ dài string, số phần tử array, kích thước file, số entry và tổng dung lượng sau giải nén, độ sâu thư mục, timeout và concurrency. Từ chối dữ liệu vượt giới hạn trước khi cấp phát bộ nhớ lớn hoặc tạo process; với dữ liệu streaming, áp dụng giới hạn trong lúc đọc chứ không chỉ kiểm tra sau khi tải xong.

## 4. Bảo vệ filesystem và workspace path

### 4.1. Luôn dùng resolveSafeChildPath

Không nối path bằng string hoặc chỉ dùng path.join:

```ts
// Không an toàn: input có thể chứa ../../ hoặc path tuyệt đối.
const targetPath = ctx.workspacePath + '/' + ctx.input.filename;
```

Dùng helper của Backstage:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';

const targetPath = resolveSafeChildPath(
  ctx.workspacePath,
  ctx.input.filename,
);
```

Helper này được thiết kế để bảo vệ thao tác file khỏi path traversal ra ngoài thư mục gốc. Hãy dùng nó cho mọi path lấy từ input, template parameter, external response hoặc archive entry. Các thao tác read, copy, move, delete, chmod và extract cũng cần giới hạn trong workspace hoặc thư mục được cho phép.

### 4.2. Không tin path đã qua frontend

| Input | Rủi ro |
| --- | --- |
| `../../etc/passwd` | Relative path traversal |
| `/etc/passwd` | Absolute path |
| `C:\Windows\win.ini` | Windows drive path |
| `\\server\share\file` | UNC path |
| `config/../../outside.yml` | Traversal ở segment giữa |
| `%2e%2e/%2e%2e/file` | Encoded traversal nếu decode không đúng cách |
| `config/link/file.yml` | Symlink trong workspace có thể trỏ ra ngoài |
| `config/new-link.yml` | Dangling symlink có thể trỏ tới file ngoài chưa tồn tại |

Không decode input nhiều lần hoặc normalize ở nhiều tầng theo các quy tắc khác nhau. Xác định một dạng canonical, validate và chỉ sau đó mới chuyển thành filesystem path.

### 4.3. Symlink và hard link

Path traversal không chỉ đến từ dấu ../. Một thư mục hoặc file trong workspace có thể là symbolic link trỏ ra ngoài. Nếu action ghi vào đường dẫn con thông qua symlink, thao tác có thể tác động tới file ngoài workspace.

Cần:

- Dùng phiên bản Backstage đã bao gồm bản vá cho resolveSafeChildPath.
- Kiểm tra symlink và dangling symlink trong workspace trước các thao tác nhạy cảm.
- Không tạo symlink từ input người dùng.
- Không cho phép action ghi vào thư mục chứa symlink do nguồn template không tin cậy tạo ra.
- Với thao tác ghi có rủi ro cao, cân nhắc workspace/container dùng một lần và filesystem mount chỉ cho phép vùng cần thiết.
- Test path có symlink chain, dangling symlink và hard link trên nền tảng triển khai thực tế.

Một advisory của Backstage năm 2026 mô tả lỗi symlink-chain và dangling-symlink bypass trong resolveSafeChildPath (CVE-2026-24047, GHSA-2p49-45hj-7mc9). Metadata advisory liệt kê @backstage/cli-common phiên bản đến 0.1.16 bị ảnh hưởng và từ 0.1.17 đã vá; phần mô tả cũng nói tới helper được dùng trong backend-plugin-api. Vì package resolution phụ thuộc Backstage release, hãy kiểm tra advisory và dependency tree thực tế để bảo đảm bản vá được đưa vào dependency đang chạy. Không coi việc gọi helper là đủ nếu lockfile còn phiên bản bị ảnh hưởng.

### 4.4. Archive extraction và Zip Slip

Nếu action tải hoặc giải nén ZIP/TAR, mỗi archive entry là dữ liệu không tin cậy. Một entry có tên ../../outside.txt có thể ghi file ra ngoài thư mục đích nếu thư viện extract không kiểm tra.

Quy trình an toàn:

1. Đặt giới hạn kích thước archive nén và tổng kích thước sau giải nén.
2. Giới hạn số entry và độ sâu thư mục.
3. Từ chối absolute path, drive path, UNC path và segment .. trong entry.
4. Dùng resolveSafeChildPath cho từng entry trước khi ghi.
5. Từ chối symlink, hard link, device file và entry đặc biệt nếu use case không cần.
6. Kiểm tra duplicate path và file ghi đè.
7. Giải nén trong workspace/container tạm với quyền filesystem tối thiểu.
8. Chỉ chuyển file sang vị trí tiếp theo sau khi xác nhận kết quả.

Không giả định thư viện giải nén đã an toàn chỉ vì nó tự động loại bỏ một số path traversal pattern. Hãy kiểm tra phiên bản, cấu hình và hành vi với archive thử nghiệm.

### 4.5. Không để input chọn tùy ý file hệ thống

Custom action không nên nhận sourcePath hoặc destinationPath tùy ý rồi đọc/ghi trên toàn host. Thay vào đó:

- Chọn thư mục gốc cố định từ cấu hình backend.
- Chỉ cho phép các thư mục con có tên nằm trong allowlist.
- Dùng workspace hoặc temporary directory của action khi có thể.
- Mount thư mục chứa credential, socket, SSH key và config host ở chế độ không truy cập được.
- Không trả file hệ thống hoặc nội dung secret qua action output.

ctx.workspacePath là thư mục làm việc của một template run; createTemporaryDirectory có thể tạo thư mục tạm cho dữ liệu trung gian. Temporary directory cũng cần được quản lý vòng đời và giới hạn dung lượng.

## 5. Kiểm soát command và process execution

Một custom action có thể cần chạy CLI như git, kubectl, helm hoặc công cụ nội bộ. Nếu nối input vào command string rồi chạy qua shell, action có nguy cơ command injection.

### 5.1. Không nội suy input vào shell command

Ví dụ không an toàn:

```ts
// Không dùng input người dùng trong shell command string.
exec('kubectl apply -f ' + ctx.input.manifest);
```

Nếu input chứa dấu nháy, shell metacharacter hoặc command substitution, nó có thể thay đổi ý nghĩa lệnh.

Nếu phải chạy process, ưu tiên API nhận executable và argv riêng như execFile hoặc spawn với shell tắt:

```ts
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);
const manifestPath = resolveSafeChildPath(
  ctx.workspacePath,
  ctx.input.manifestPath,
);

await execFileAsync(
  'kubectl',
  ['apply', '-f', manifestPath, '--namespace', ctx.input.namespace],
  {
    cwd: ctx.workspacePath,
    shell: false,
    timeout: 30_000,
    maxBuffer: 1_000_000,
  },
);
```

Ví dụ vẫn cần validate namespace theo allowlist và xác nhận manifest path hợp lệ. execFile tách argv khỏi shell parsing, nhưng không làm cho executable hoặc mọi tham số tự động an toàn.

### 5.2. Quy tắc khi chạy process

- Ưu tiên SDK/API thay vì gọi shell.
- Executable phải cố định hoặc nằm trong allowlist.
- Không cho người dùng nhập executable, script path hoặc command string tùy ý.
- Truyền arguments dưới dạng array.
- Đặt shell false.
- Đặt timeout, maxBuffer và giới hạn concurrency.
- Chỉ truyền biến môi trường cần thiết.
- Không truyền token trong command line vì có thể xuất hiện trong process listing hoặc diagnostic.
- Đặt cwd trong workspace đã xác minh.
- Kiểm tra exit code và chuẩn hóa lỗi trả về.
- Không log stdout/stderr nguyên văn nếu có thể chứa credential hoặc dữ liệu nhạy cảm.

Nếu CLI có hỗ trợ stdin để nhận secret, ưu tiên cách đó hơn command argument. Dù vậy, vẫn phải giới hạn quyền của process và môi trường chạy.

### 5.3. Tránh chạy script từ template không tin cậy

Không cho action tự động chạy script mà người dùng có thể tải lên hoặc tạo trong workspace nếu chưa review. Một script có thể đọc file cấu hình, lấy credential từ environment hoặc mở network connection.

Nếu use case cần build/test mã nguồn do người dùng tạo, hãy chạy trong build worker riêng, container không đặc quyền; không mount Docker socket/host filesystem; dùng service account tối thiểu; hạn chế network egress, thời gian chạy và retention workspace.

## 6. Kiểm soát URL, network và SSRF

Custom action có thể nhận repository URL, webhook URL, artifact URL hoặc endpoint của hệ thống nội bộ. Nếu cho phép URL tùy ý, action có thể bị lợi dụng để gọi localhost, private network hoặc cloud metadata endpoint.

### 6.1. Allowlist host và protocol

Với action gọi API ngoài:

- Chỉ chấp nhận HTTPS trừ khi có ngoại lệ được duyệt.
- Parse URL bằng URL API, không kiểm tra bằng prefix string.
- So sánh hostname với allowlist chính xác.
- Giới hạn port theo dịch vụ.
- Không chấp nhận username/password nhúng trong URL.
- Không tự động theo redirect tới host chưa được kiểm tra.
- Kiểm tra mọi redirect và địa chỉ IP đích.
- Chặn loopback, link-local, private ranges và cloud metadata endpoints nếu use case không cần.

Ví dụ kiểm tra ban đầu:

```ts
const url = new URL(ctx.input.endpoint);

if (
  url.protocol !== 'https:' ||
  !allowedHosts.has(url.hostname) ||
  url.username ||
  url.password
) {
  throw new Error('Endpoint is not allowed');
}
```

Đây mới là bước allowlist cơ bản. Với hệ thống nhạy cảm, cần kiểm soát DNS resolution, redirect và network egress ở tầng hạ tầng để giảm DNS rebinding và SSRF.

### 6.2. Dùng integration và URL Reader đã cấu hình

Nếu action cần đọc SCM hoặc tài liệu, ưu tiên Backstage integrations và UrlReaderService với allowlist provider đã cấu hình thay vì tự fetch URL bất kỳ. Kiểm tra host, repo, branch, path và quyền truy cập trước khi chuyển URL vào HTTP client, git clone hoặc archive extractor.

## 7. Bảo vệ secrets, outputs và logs

### 7.1. Secrets không phải template parameters thông thường

Không yêu cầu người dùng dán token vào form parameter nếu có thể dùng secret management hoặc credential của user.

Backstage hỗ trợ scaffolder.defaultEnvironment.secrets. Secret được resolve từ environment variables và truy cập trong action step qua expression environment.secrets. Chúng chỉ có ở backend action, không hiển thị trong frontend form; Backstage tự động mask secret trong log.

Ví dụ:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DEPLOY_TOKEN: ${DEPLOY_TOKEN}
```

Template chuyển secret cho action cần sử dụng:

```yaml
steps:
  - id: publish
    name: Publish artifact
    action: devops:artifact:publish
    input:
      token: ${{ environment.secrets.GITHUB_TOKEN }}
      artifactName: ${{ parameters.artifactName }}
```

Trong handler, token sẽ xuất hiện trong input đã được khai báo schema. Hãy xử lý nó như secret ngay từ đầu.

### 7.2. Không log secret hoặc raw input

Không viết:

```ts
ctx.logger.info('Action input', ctx.input);
ctx.logger.info('Token', ctx.input.token);
```

Masking giúp giảm rủi ro log lộ giá trị secret đã nhận diện, nhưng không thay thế việc tránh log. Secret có thể bị biến đổi, encode, cắt chuỗi hoặc đưa vào error message khiến cơ chế masking không nhận diện được.

Nên log metadata an toàn:

```ts
ctx.logger.info('Publishing artifact', {
  artifactName: ctx.input.artifactName,
  target: ctx.input.target,
});
```

Không ghi token, password, private key, authorization header, connection string hoặc payload nhạy cảm.

### 7.3. Outputs là dữ liệu có thể được truyền tiếp

ctx.output đưa dữ liệu của action vào step output để template hoặc step sau sử dụng. Vì vậy, không output:

- Access token hoặc refresh token.
- Private key hoặc password.
- Nội dung file cấu hình có secret.
- HTTP response chứa credential.
- Error stack hoặc command line có secret.

Chỉ output dữ liệu cần thiết, ví dụ repository URL, entity reference, resource ID hoặc relative path. Định nghĩa schema.output và giới hạn output size.

### 7.4. Task recovery và secret retention

Khi bật task recovery, Scaffolder giữ secrets cho đến khi task ở trạng thái terminal (completed/failed) để có thể tiếp tục xử lý sau restart. Step outputs cũng được khôi phục cho step tiếp theo. Vì vậy:

- Không output secret để tránh đưa secret vào luồng dữ liệu step.
- Giới hạn người được đọc task và task logs.
- Xác định thời gian retention của task/event và workspace.
- Không bật workspace serialization nếu chưa cần.
- Dùng credential ngắn hạn và quyền hẹp.
- Đảm bảo task thất bại cuối cùng được cleanup và secret hết vòng đời.

Workspace serialization là tính năng cấu hình riêng; task recovery không tự động lưu filesystem workspace nếu chưa cài workspace provider.

## 8. Authorization cho template và action

### 8.1. Giới hạn ai được tạo hoặc sửa Template

Backstage Threat Model khuyến nghị kiểm soát quyền tạo/cập nhật template cho nhóm đáng tin cậy. Template chứa các action chạy trên backend host; một thay đổi nhỏ trong step input có thể làm action tạo hoặc xóa tài nguyên.

Với DEVOPS_BACKSTAGE:

- Chỉ ingest Template từ repository hoặc entity provider được tin cậy.
- Hạn chế quyền đăng ký, sửa và xóa Template.
- Không cho phép người dùng tùy ý đăng ký Template entity từ nguồn không kiểm soát.
- Review mọi thay đổi action, input, credential mapping và publish target.
- Gắn owner rõ ràng cho từng template.

### 8.2. Dùng Scaffolder Permission Framework

Scaffolder cung cấp permission để kiểm soát task creation, task read/cancel, template parameter/step read và action execution. Có thể dùng actionExecutePermission để hạn chế action theo ID hoặc theo input condition.

Trong cấu hình mặc định, tất cả internal users được phép execute template. Nếu chính sách của tổ chức yêu cầu giới hạn người dùng, operator cần bật và cấu hình Permission Framework ở backend; không giả định action nhạy cảm tự bị chặn chỉ vì template không hiển thị trên frontend.

Ví dụ về chính sách:

- Developer có thể chạy action tạo repository trong namespace được cấp quyền.
- Chỉ Platform Engineering được chạy action tạo production resource.
- Action xóa hoặc cập nhật resource hiện hữu cần nhóm quyền riêng.
- Một số parameter/step được đánh dấu tag secret và chỉ người có quyền mới đọc được.
- Task read/cancel được giới hạn theo creator hoặc nhóm vận hành.

Một số permission/action condition được tài liệu Backstage hiện hành export từ alpha entry point. Kiểm tra API stage và version của Backstage trước khi sử dụng trong production.

Không chỉ ẩn button hoặc template card ở frontend. Permission phải được cấu hình trong backend policy. Lọc giao diện chỉ ảnh hưởng khả năng khám phá template, không phải authorization.

### 8.3. requireScmUserCredentials không bảo vệ mọi custom action

Backstage có cấu hình scaffolder.requireScmUserCredentials cho một số built-in GitHub, GitLab, Bitbucket và Azure DevOps actions. Cấu hình này yêu cầu các action được hỗ trợ dùng credential do user cung cấp.

Tài liệu Backstage nêu rõ custom action và SCM reader không nhận user token không bị ảnh hưởng bởi tùy chọn đó. Vì vậy, custom action phải tự thiết kế credential model và authorization phù hợp; không giả định bật requireScmUserCredentials đã bảo vệ tất cả custom action.

### 8.4. Phân biệt identity và quyền ở hệ thống đích

Backstage permission xác định người dùng được gọi action nào. Nó không tự động giới hạn OAuth token hoặc service account mà action dùng tại Git, cloud hoặc Kubernetes.

Ví dụ, user có quyền chạy action deploy development nhưng backend token có quyền quản trị toàn bộ production. Nếu action không kiểm tra environment và resource scope, token backend có thể biến một thao tác được phép thành hành động vượt quyền.

Hãy kiểm tra cả hai lớp:

1. Backstage policy: ai được chạy action, với input/resource nào?
2. Provider IAM/OAuth: credential của action được phép thao tác trên project, repository, namespace và environment nào?

## 9. Side effect, retry và idempotency

Custom action có thể tạo repository, cấp cloud resource, mở pull request hoặc trigger deployment. Những thao tác này có side effect bên ngoài workspace.

Task có thể được retry thủ công hoặc recovery sau khi worker restart. Một action có thể chạy lại nếu side effect đã thành công nhưng task chưa kịp ghi nhận step hoàn tất.

Do đó:

- Thiết kế action idempotent.
- Dùng idempotency key hoặc resource name ổn định.
- Kiểm tra resource đã tồn tại trước khi tạo.
- Dùng ctx.checkpoint cho thao tác cần tránh chạy lại khi task recovery.
- Lưu resource ID cần thiết để cleanup hoặc resume.
- Xác định hành vi khi step sau thất bại.
- Có action bù trừ/cleanup nếu template tạo nhiều tài nguyên.
- Không coi retry là một lần chạy mới chắc chắn chưa tạo side effect.

Ví dụ khái quát dùng checkpoint:

```ts
const result = await ctx.checkpoint?.({
  key: 'create.release-resource.v1',

  fn: async () => {
    return await createReleaseResource({
      name: ctx.input.resourceName,
      environment: ctx.input.environment,
    });
  },
});

ctx.output('resourceId', result?.id);
```

Checkpoint cần key duy nhất trong phạm vi task. Nếu thay đổi cấu trúc dữ liệu được lưu, hãy version key để tránh đọc lại kết quả checkpoint có shape cũ.

## 10. Kiểm thử security cho custom action

### 10.1. Unit test với mock action context

Backstage cung cấp createMockActionContext từ @backstage/plugin-scaffolder-node-test-utils. Có thể tạo workspace tạm bằng createMockDirectory từ @backstage/backend-test-utils.

Ví dụ:

```ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import fs from 'fs-extra';
import path from 'node:path';
import { createConfigFileAction } from './createConfigFileAction';

describe('devops:config:create', () => {
  const workspace = createMockDirectory();
  const action = createConfigFileAction();

  it('writes a file inside the workspace', async () => {
    const context = createMockActionContext({
      workspacePath: workspace.resolve('workspace'),
      input: {
        relativePath: 'config/service.yaml',
        contents: 'name: payments',
      },
    });

    await action.handler(context);

    const filePath = path.join(
      workspace.resolve('workspace'),
      'config/service.yaml',
    );

    await expect(fs.readFile(filePath, 'utf8')).resolves.toBe(
      'name: payments',
    );

    expect(context.output).toHaveBeenCalledWith(
      'relativePath',
      'config/service.yaml',
    );
  });
});
```

### 10.2. Kiểm thử path traversal

Các test cần xác nhận input traversal bị từ chối và không có file nào được tạo bên ngoài workspace:

```ts
it.each([
  '../outside.yaml',
  'config/../../outside.yaml',
  '/etc/passwd',
  'C:\\Windows\\win.ini',
  '\\\\server\\share\\file.yaml',
])('rejects unsafe path %s', async relativePath => {
  const context = createMockActionContext({
    workspacePath: workspace.resolve('workspace'),
    input: {
      relativePath,
      contents: 'unexpected',
    },
  });

  await expect(action.handler(context)).rejects.toThrow();
});
```

Tùy nền tảng, một số path Windows có thể không được xem là absolute trên Unix. Hãy chạy test trên OS/container production hoặc kiểm tra chéo cả dạng separator slash và backslash.

### 10.3. Bộ test bảo mật cần có

| Nhóm | Test case |
| --- | --- |
| Input | Thiếu field, sai kiểu, chuỗi quá dài, array quá lớn |
| Path | ../, absolute path, drive path, UNC, encoded traversal |
| Symlink | Symlink chain, dangling symlink, symlink trong parent directory |
| Archive | Zip Slip, absolute entry, symlink entry, archive bomb |
| File | Ghi đè file, file đặc biệt, permission denied, disk full |
| Process | Shell metacharacter, command substitution, timeout, output quá lớn |
| URL | HTTP thay vì HTTPS, host ngoài allowlist, redirect, private IP |
| Secret | Token không xuất hiện trong log, output, exception hoặc task result |
| Permission | User không được phép gọi action, production input bị từ chối |
| Retry | Action chạy lại không tạo resource trùng |
| Failure | Provider timeout, partial success, cleanup thất bại |

Không chỉ test đường đi thành công. Hãy test mọi ranh giới nơi dữ liệu rời khỏi Scaffolder hoặc gây side effect.

## 11. Audit và quan sát

Scaffolder backend phát audit event cho các hoạt động như:

- Truy xuất template parameter schema.
- Truy xuất danh sách installed actions.
- Tạo, đọc, hủy và retry task.
- Đọc task event/log stream.
- Dry-run.
- Bắt đầu và hoàn thành thực thi task.

Với custom action có side effect, nên ghi audit metadata bổ sung theo hệ thống của tổ chức:

- Actor/user identity.
- Template name và task ID.
- Action ID và version.
- Resource target và environment.
- Operation type.
- Outcome, duration và correlation ID.
- Resource ID được tạo hoặc thay đổi.

Không đưa secret, token hoặc nội dung nhạy cảm vào audit event. Audit log cần được lưu ở hệ thống có quyền đọc giới hạn và retention phù hợp.

Theo dõi các dấu hiệu bất thường:

- Tăng đột biến số task hoặc action execution.
- Một user gọi action nhạy cảm với tần suất cao.
- Nhiều lần path validation hoặc permission failure.
- Action chạy lâu, timeout hoặc tạo output quá lớn.
- Tài nguyên production được tạo/xóa ngoài lịch triển khai.
- Template hoặc action thay đổi ngoài quy trình review.

## 12. Lỗi thường gặp và cách xử lý

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Nối workspacePath với input bằng string | Path traversal | Dùng resolveSafeChildPath và schema allowlist |
| Chỉ validate path ở frontend | Gọi API trực tiếp vượt validation | Validate trong action schema và handler |
| Tin rằng helper path an toàn ở mọi version | Symlink bypass trên dependency cũ | Kiểm tra advisory và resolved dependency version |
| Giải nén archive mà không kiểm tra entry | Zip Slip, symlink traversal | Validate từng entry và giới hạn archive |
| Dùng exec với command string | Command injection | Dùng execFile/spawn với argv cố định, shell false |
| Nhận URL tùy ý | SSRF và truy cập metadata/private network | Allowlist host, kiểm tra redirect/IP và egress |
| Log toàn bộ ctx.input | Lộ token hoặc dữ liệu nhạy cảm | Log metadata an toàn, redact |
| Đưa secret vào ctx.output | Lộ secret qua step hoặc task output | Chỉ output resource ID/URL không nhạy cảm |
| Chỉ ẩn action ở frontend | Endpoint vẫn có thể được gọi | Cấu hình actionExecutePermission ở backend |
| Dùng một service token có quyền admin | Privilege escalation qua input | Scope credential và kiểm tra resource/action |
| Không thiết kế idempotency | Retry tạo tài nguyên trùng | Checkpoint hoặc idempotency key |
| Cài template từ nguồn bất kỳ | Template thay đổi hành vi backend | Chỉ ingest từ SCM được tin cậy và review owner |
| Dùng workspace làm nơi lưu dữ liệu lâu dài | Rò rỉ hoặc tồn đọng file | Cleanup và retention policy |
| Tin requireScmUserCredentials bảo vệ custom action | Custom action không chịu ảnh hưởng mặc định | Tự thiết kế credential model và kiểm tra quyền |

## 13. Quy trình review trước khi đưa custom action vào production

1. Xác định action cần tạo, đọc, cập nhật hoặc xóa tài nguyên nào.
2. Ghi rõ nguồn dữ liệu: user input, template source, config, secret hoặc external API.
3. Định nghĩa input/output schema và giới hạn kích thước.
4. Xác định path root, thư mục được phép và file extension allowlist.
5. Dùng resolveSafeChildPath cho tất cả file path từ dữ liệu bên ngoài.
6. Kiểm tra dependency version và advisory liên quan đến path resolution.
7. Kiểm tra symlink, archive extraction và filesystem permissions.
8. Review process execution, executable allowlist, argv, timeout và environment.
9. Review URL allowlist, redirect, DNS/IP và network egress.
10. Xác định credential, IAM scope, secret lifecycle và cách rotate.
11. Cấu hình Scaffolder permissions cho template, action và task.
12. Chỉ cho phép Template từ nguồn SCM và maintainer được tin cậy.
13. Kiểm thử traversal, injection, SSRF, secret leakage và retry.
14. Bật audit event, dashboard và alert cho action có side effect.
15. Chạy staging/canary với credential test có quyền tối thiểu.
16. Có phương án rollback, cleanup và thu hồi credential.

### Checklist trước production

- [ ] Input được validate ở backend bằng schema.
- [ ] Có allowlist cho path, host, namespace, environment và operation.
- [ ] Mọi filesystem path đều được giới hạn trong workspace hoặc root được duyệt.
- [ ] resolveSafeChildPath và dependency liên quan đã được cập nhật bản vá.
- [ ] Symlink, archive entry và file overwrite được kiểm soát.
- [ ] Không nhận command string hoặc executable tùy ý từ user.
- [ ] Process chạy với timeout, maxBuffer, shell false và environment tối thiểu.
- [ ] URL và redirect được kiểm soát; network egress bị giới hạn.
- [ ] Secret không xuất hiện trong log, output hoặc error message.
- [ ] Action permission và template ownership đã được cấu hình.
- [ ] Credential có scope tối thiểu và không dùng token admin chung.
- [ ] Action idempotent hoặc có checkpoint phù hợp.
- [ ] Unit/integration security tests bao gồm trường hợp lỗi.
- [ ] Có audit, monitoring, cleanup và rollback.

## 14. Bài thực hành: custom action tạo file cấu hình an toàn

**Bối cảnh:** DEVOPS_BACKSTAGE cung cấp template tạo service mới. Custom action devops:config:create ghi file service.yaml vào workspace trước khi publish repository. Người dùng được nhập tên service và nội dung mô tả; action có quyền ghi file và sau đó template có thể publish lên SCM.

**Nhiệm vụ:**

1. Tạo scaffolder backend module để đăng ký custom action.
2. Định nghĩa schema input cho relativePath và contents.
3. Chỉ cho phép file YAML dưới thư mục config.
4. Giới hạn độ dài path và contents.
5. Dùng resolveSafeChildPath với ctx.workspacePath.
6. Từ chối path traversal, absolute path và path chứa segment không hợp lệ.
7. Ghi file bằng cơ chế từ chối overwrite ngoài ý muốn.
8. Output chỉ relative path, không output nội dung file.
9. Không log toàn bộ ctx.input.
10. Viết unit test với createMockActionContext và createMockDirectory.
11. Test ../, absolute path, Windows path và symlink.
12. Thêm permission policy để chỉ nhóm Platform Engineering có thể chạy action publish production.
13. Kiểm tra action không thể gọi host path hoặc endpoint ngoài allowlist.
14. Bật audit và xác nhận task có actor, action ID, resource và outcome.
15. Viết phương án rollback nếu file generation hoặc publish thất bại.

Mẫu ghi chép:

```markdown
# Custom Action Security Review

## Action identity
- Action ID:
- Package/module:
- Owner:
- Template source:
- Backstage release:

## Data flow
- User inputs:
- Template inputs:
- Backend configuration:
- Secrets:
- External responses:
- Outputs:

## Filesystem
- Workspace root:
- Allowed directories:
- Allowed extensions:
- resolveSafeChildPath:
- Symlink/archive handling:
- Overwrite policy:

## Execution
- External executable/API:
- Allowed arguments:
- Timeout and size limits:
- URL/host allowlist:
- Network egress:
- Credential scope:

## Authorization
- Template owner:
- Action permission:
- Task permission:
- Production approval:
- Provider IAM policy:

## Validation
- Invalid input tests:
- Traversal tests:
- Symlink tests:
- Injection tests:
- SSRF tests:
- Secret leakage tests:
- Retry/idempotency tests:

## Operations
- Audit event:
- Metrics/alerts:
- Cleanup:
- Rollback:
- Credential rotation:
```

### Tiêu chí tự đánh giá

- Mô tả đúng luồng dữ liệu đến custom action handler.
- Xem user input và template source là dữ liệu không tin cậy.
- Validate input bằng backend schema.
- Dùng resolveSafeChildPath và kiểm soát symlink/archive.
- Hiểu rủi ro CVE-2026-24047 và dependency patching.
- Tránh command injection và SSRF.
- Bảo vệ secret, log và action output.
- Dùng permission framework và template source governance.
- Thiết kế action idempotent khi retry/recovery.
- Có test âm tính, audit, monitoring và rollback.

## 15. Kết nối với các năng lực DEVOPS_BACKSTAGE

Kiểm soát custom action bảo vệ các luồng tự phục vụ của developer portal:

- **Software Templates:** input và action được validate, giới hạn quyền tạo repository và tài nguyên.
- **Software Catalog:** chỉ ingest Template từ nguồn tin cậy, tránh người dùng tự đưa template thực thi vào Catalog.
- **Software Catalog ownership:** action sử dụng owner/resource đã được xác thực thay vì tin owner string do form gửi.
- **TechDocs:** file tài liệu sinh ra được giới hạn trong workspace và không ghi đè file ngoài ý muốn.
- **CI/CD:** process, pipeline và deployment action dùng credential có scope hẹp, timeout và audit.
- **Cloud integrations:** URL, namespace, project và environment được allowlist; tránh SSRF và privilege escalation.
- **Identity và Permission:** policy xác định ai được chạy action nào, trên resource nào.
- **Platform governance:** template/action có owner, review, versioning, audit và quy trình thu hồi.

Custom action là điểm giao giữa dữ liệu do người dùng cung cấp và quyền backend của tổ chức. Khi path, input, process, URL, secret và permission đều có giới hạn rõ ràng, DEVOPS_BACKSTAGE có thể cung cấp trải nghiệm tự phục vụ mà vẫn kiểm soát được tác động của mỗi lần thực thi.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage và các advisory liên quan:

- [Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): createTemplateAction, schema input/output, handler context và resolveSafeChildPath.
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/): Scaffolder chạy trên backend host, template trust và operator responsibilities.
- [Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): actionExecutePermission, task permission và parameter/step authorization.
- [Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): defaultEnvironment secrets, secret masking, task recovery và requireScmUserCredentials.
- [Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): createMockActionContext, createMockDirectory và kiểm thử custom action.
- [Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/): audit event cho template, action và task.
- [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): parameters, steps, action inputs và template expressions.
- [GHSA-2p49-45hj-7mc9 / CVE-2026-24047](https://github.com/backstage/backstage/security/advisories/GHSA-2p49-45hj-7mc9): resolveSafeChildPath symlink-chain và dangling-symlink bypass.
