# Kiểm tra cấu hình hiệu lực và phát hiện khóa sai

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cấu hình hiệu lực của Backstage được tạo ra từ nhiều tệp, biến môi trường và dữ liệu include như thế nào.
- Tính được thứ tự ưu tiên khi có `app-config.yaml`, `app-config.local.yaml`, cấu hình theo môi trường và biến `APP_CONFIG_`.
- Phân biệt lỗi cú pháp YAML, khóa không được khai báo trong schema, sai kiểu dữ liệu, thiếu giá trị bắt buộc và lỗi lúc plugin đọc cấu hình.
- Sử dụng `backstage-cli config:check`, `config:docs`, `config:print` và `config:schema` để kiểm tra cấu hình.
- Định nghĩa schema cho plugin, đặt visibility đúng mức và bảo vệ token tích hợp với Git, CI/CD hoặc dịch vụ nội bộ.

## 1. “Cấu hình đang có trong file” chưa chắc là cấu hình đang chạy

Một Backstage portal thường cần nhiều thông số: URL frontend và backend, database, danh tính, Git provider, nguồn dữ liệu Software Catalog, hành vi Software Templates, nơi lưu tài liệu TechDocs và endpoint của các plugin DevOps. Những thông số này có thể được khai báo ở nhiều tệp và được thay đổi theo môi trường triển khai.

Vì vậy, khi thấy một giá trị trong `app-config.yaml`, chưa thể kết luận đó là giá trị mà tiến trình Backstage đang sử dụng. Một tệp local hoặc production có thể ghi đè nó; biến môi trường có thể có độ ưu tiên cao hơn; một biến chưa được cung cấp có thể khiến phép thay thế không tạo ra giá trị mong muốn.

**Cấu hình hiệu lực** là kết quả sau khi Backstage chọn các nguồn cấu hình, hợp nhất theo thứ tự ưu tiên, xử lý biến môi trường/include và áp dụng schema cùng visibility cho từng ngữ cảnh sử dụng.

Ví dụ, cấu hình cơ sở trỏ tới API của môi trường phát triển, nhưng deployment production cung cấp `APP_CONFIG_deploymentStatus_apiBaseUrl` trỏ tới API production. Khi tiến trình đọc cấu hình, giá trị môi trường có độ ưu tiên cao hơn giá trị trong tệp.

Điều này tạo ra hai câu hỏi khác nhau:

1. **Giá trị nào đang có hiệu lực?** Cần kiểm tra nguồn, thứ tự ưu tiên và phép hợp nhất.
2. **Giá trị đó có hợp lệ không?** Cần đối chiếu schema, kiểu dữ liệu, giá trị bắt buộc và nơi được phép sử dụng.

Chỉ kiểm tra một trong hai câu hỏi sẽ dễ bỏ sót lỗi.

## 2. Các nguồn cấu hình trong Backstage

Backstage sử dụng cấu hình YAML và cho phép kết hợp nhiều nguồn để phục vụ local development, CI và các môi trường triển khai khác nhau.

| Nguồn | Vai trò thường gặp | Lưu ý |
| --- | --- | --- |
| `app-config.yaml` | Cấu hình nền của ứng dụng | Thường được lưu trong repository |
| `app-config.local.yaml` | Ghi đè dành cho máy phát triển | Bộ khởi tạo Backstage thường đưa tệp này vào `.gitignore` |
| `app-config.<environment>.yaml` | Cấu hình theo môi trường như staging hoặc production | Được chọn theo `BACKSTAGE_ENV` hoặc truyền tường minh |
| `app-config.<environment>.local.yaml` | Ghi đè local cho từng môi trường | Có độ ưu tiên cao hơn các tệp môi trường tương ứng |
| `--config <path>` | Chỉ định một hoặc nhiều tệp cấu hình | Khi đã truyền `--config`, phải khai báo tường minh mọi tệp cần nạp |
| Biến `APP_CONFIG_...` | Ghi đè một khóa cấu hình | Có độ ưu tiên cao nhất trong các nguồn nêu trên |
| Include và substitution | Nạp giá trị từ biến môi trường, tệp hoặc cấu hình khác | Được xử lý trong lúc tải cấu hình |

`app-config.yaml` thường chứa các giá trị chung và có thể được commit. `app-config.local.yaml` thuận tiện cho cấu hình riêng trên máy lập trình viên, nhưng việc tệp bị Git bỏ qua **không biến nó thành kho bí mật an toàn cho production**. Bí mật production cần được cấp qua secret manager, môi trường triển khai hoặc cơ chế quản lý bí mật tương ứng.

### 2.1. Cấu hình theo môi trường với `BACKSTAGE_ENV`

Biến `BACKSTAGE_ENV` nhận một tên môi trường hoặc danh sách tên phân cách bằng dấu phẩy. Ví dụ:

~~~bash
BACKSTAGE_ENV=e2e-test,production
~~~

Với ví dụ trên, thứ tự tệp mặc định được nạp là:

1. `app-config.yaml`
2. `app-config.e2e-test.yaml`
3. `app-config.production.yaml`
4. `app-config.local.yaml`
5. `app-config.e2e-test.local.yaml`
6. `app-config.production.local.yaml`

Các tệp không tồn tại (ngoại trừ tệp cơ sở được yêu cầu theo mặc định) có thể được bỏ qua. Những tệp môi trường thông thường được nạp trước các tệp local, vì vậy local override có độ ưu tiên cao hơn. Trong mỗi nhóm, thứ tự môi trường là thứ tự đã khai báo.

Không nên tạo quá nhiều tệp chồng lấn mà không có quy ước. Nếu cùng một khóa xuất hiện ở nhiều nơi, người vận hành phải có thể giải thích rõ nguồn nào đang thắng.

### 2.2. Chỉ định tệp bằng `--config`

Có thể truyền nhiều cờ `--config`:

~~~bash
yarn start --config app-config.yaml --config app-config.staging.yaml
~~~

Các đường dẫn tương đối được tính từ **working directory của tiến trình**. Đây là nguyên nhân phổ biến khiến lệnh chạy được ở thư mục repository nhưng không tìm thấy tệp khi chạy từ package backend hoặc trong container.

Một điểm rất dễ nhầm: khi truyền một hoặc nhiều cờ `--config`, Backstage không tự nạp bộ tệp mặc định. Nếu cần cả cấu hình cơ sở lẫn cấu hình môi trường, hãy truyền cả hai như ví dụ. Tệp được truyền sau có độ ưu tiên cao hơn tệp được truyền trước.

## 3. Thứ tự ưu tiên và quy tắc hợp nhất

Các nguồn cấu hình không đơn giản là nối YAML lại với nhau. Backstage hợp nhất theo độ ưu tiên:

~~~mermaid
flowchart TD
    A[Bộ tệp mặc định] --> M[Hợp nhất cấu hình]
    B[BACKSTAGE_ENV / local overrides] --> M
    C[Bộ tệp tường minh qua --config thay bộ mặc định] --> M
    D[APP_CONFIG_ environment overrides] --> M
    M --> E[Cấu hình hiệu lực]
    E --> F[Schema và visibility]
    F --> G[Frontend / Backend Config API]
~~~

Với bộ tệp mặc định, `app-config.local.yaml` có độ ưu tiên cao hơn `app-config.yaml`. Với danh sách `--config`, tệp cuối cùng có độ ưu tiên cao nhất. Biến môi trường có tiền tố `APP_CONFIG_` có độ ưu tiên cao nhất so với các tệp.

Quy tắc hợp nhất:

| Loại giá trị | Hành vi |
| --- | --- |
| Object | Hợp nhất đệ quy theo từng khóa con |
| Primitive như string, number, boolean | Giá trị từ nguồn ưu tiên cao hơn thay thế toàn bộ giá trị cũ |
| Array | Thay thế toàn bộ mảng; không tự nối các phần tử từ các tệp |
| `null` | Được xem là chủ đích không có cấu hình tại đường dẫn đó; không quay về lấy giá trị từ nguồn ưu tiên thấp hơn |

Ví dụ cấu hình cơ sở:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.dev.example.com
  timeoutMs: 3000
  headers:
    accept: application/json
    x-portal: backstage
  allowedProjects:
    - catalog
    - scaffolder
~~~

Tệp production ghi đè:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com
  headers:
    x-portal: developer-portal
  allowedProjects:
    - catalog
~~~

Kết quả hợp nhất:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com
  timeoutMs: 3000
  headers:
    accept: application/json
    x-portal: developer-portal
  allowedProjects:
    - catalog
~~~

Object `headers` giữ lại khóa `accept` từ cấu hình nền và thay `x-portal`. Mảng `allowedProjects` bị thay thế toàn bộ, nên `scaffolder` không còn trong kết quả. Khi một mảng đại diện cho danh sách tích hợp hoặc provider, cần đặc biệt chú ý hành vi này.

Nếu một tệp ưu tiên cao hơn khai báo:

~~~yaml
deploymentStatus:
  timeoutMs: null
~~~

thì `timeoutMs` được xem là không có cấu hình; Backstage không lấy lại `3000` từ tệp nền. Vì vậy, `null` không giống với việc bỏ qua khóa trong tệp ghi đè.

## 4. Biến môi trường: ghi đè khóa và thay thế giá trị

Backstage hỗ trợ hai cách phổ biến để đưa biến môi trường vào cấu hình. Chúng có cú pháp và mục đích khác nhau.

### 4.1. Ghi đè bằng tiền tố `APP_CONFIG_`

Phần tên sau `APP_CONFIG_` được dùng làm đường dẫn cấu hình; dấu gạch dưới `_` được chuyển thành dấu chấm `.`. Ví dụ:

~~~bash
APP_CONFIG_app_baseUrl=https://portal.staging.example.com
~~~

biểu diễn khóa `app.baseUrl`.

Giá trị của biến được thử phân tích theo JSON để giữ kiểu dữ liệu. Nếu không phân tích được thì giá trị được hiểu là chuỗi. Do đó `false` có thể được đọc như boolean `false`; nếu ứng dụng thật sự cần chuỗi `"false"`, giá trị môi trường phải chứa chuỗi JSON có dấu nháy kép. Tên khóa được xử lý phân biệt chữ hoa/chữ thường; phải khớp đúng casing trong schema và code.

Không nên dùng hàng trăm biến `APP_CONFIG_` làm nguồn cấu hình chính. Tệp cấu hình dễ review và thể hiện cấu trúc tốt hơn; biến ghi đè phù hợp với một số giá trị phụ thuộc môi trường hoặc thay đổi nhỏ trong deployment.

### 4.2. Thay thế `${VARIABLE}` bên trong YAML

Khi muốn giữ cấu trúc YAML nhưng lấy một giá trị từ môi trường, có thể viết:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST}
~~~

Nếu `PORTAL_HOST` không tồn tại, toàn bộ giá trị chứa phép thay thế có thể trở thành `undefined`. Có thể đặt giá trị mặc định:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST:-localhost:3000}
~~~

Nếu biến không được đặt hoặc có giá trị rỗng, ví dụ dùng `localhost:3000`. Cú pháp `$${...}` được dùng khi muốn giữ nguyên chuỗi `${...}` mà không thực hiện substitution.

### 4.3. Nạp dữ liệu qua `$env`, `$file` và `$include`

Một giá trị có thể được lấy trực tiếp từ biến môi trường:

~~~yaml
deploymentStatus:
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

Hoặc lấy nội dung của một tệp:

~~~yaml
backend:
  signingKey:
    $file: ./secrets/signing-key.pem
~~~

Đường dẫn `$file` được tính tương đối với tệp cấu hình nguồn. Cách này hữu ích khi môi trường triển khai mount secret thành file.

`$include` cho phép nạp nội dung từ tệp JSON, YAML hoặc YML:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app.yaml
~~~

Có thể thêm fragment để chọn một nhánh trong tệp được include, ví dụ `$include: ./secrets.json#deployment.key`. Những include và substitution này được xử lý khi tải cấu hình lúc khởi động; thay đổi biến môi trường hoặc file sau đó không tự cập nhật đối tượng cấu hình đã được nạp. Khi thay đổi nguồn cấu hình, cần thực hiện quy trình restart/redeploy phù hợp.

### 4.4. Phân biệt ba cú pháp

| Cú pháp | Mục đích | Ví dụ |
| --- | --- | --- |
| `APP_CONFIG_app_baseUrl` | Ghi đè trực tiếp khóa `app.baseUrl` | Giá trị từ môi trường có độ ưu tiên cao nhất |
| `${PORTAL_HOST}` | Thay thế một phần giá trị trong YAML | Ghép host vào URL |
| `$env: DEPLOYMENT_API_TOKEN` | Nạp toàn bộ giá trị từ một biến môi trường | Đưa credential vào backend config |

Chọn cú pháp dựa trên cách vận hành của ứng dụng. Không dùng substitution để vô tình đưa credential vào cấu hình frontend.

## 5. Schema cấu hình: hợp đồng giữa plugin và người tích hợp

Backstage dùng schema dựa trên JSON Schema Draft-07, có bổ sung các thuộc tính riêng như `visibility` và `deepVisibility`. Mỗi plugin hoặc package có thể đóng góp một phần schema; khi kiểm tra, các phần schema được thu thập và hợp nhất thành schema của ứng dụng.

Schema cho biết:

- Khóa nào được phép khai báo.
- Giá trị có kiểu gì: string, number, boolean, array hoặc object.
- Khóa nào bắt buộc, khóa nào tùy chọn.
- Giá trị có được cung cấp cho frontend hay chỉ được giữ ở backend.
- Một số ràng buộc cấu trúc mà công cụ kiểm tra có thể xác minh.

Nếu một plugin không công bố schema hoặc schema không được đóng gói đúng, công cụ có thể không biết khóa cấu hình của plugin đó. Khi bật strict, khóa hợp lệ về mặt ý định vẫn có thể bị báo là khóa không được khai báo. Vì vậy, người phát triển plugin phải cung cấp schema như một phần của package.

### 5.1. Khai báo schema cho plugin

Ví dụ plugin tích hợp trạng thái triển khai có cấu hình endpoint, timeout và token:

Tệp `config.d.ts`:

~~~ts
export interface Config {
  deploymentStatus?: {
    apiBaseUrl: string;
    timeoutMs?: number;

    /**
     * Token dùng bởi backend khi gọi API triển khai.
     * @visibility secret
     */
    token: string;
  };
}
~~~

Khai báo schema trong `package.json`:

~~~json
{
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
~~~

Schema TypeScript phải export một `Config` type. Nếu schema nằm trong tệp `.d.ts`, hãy đưa tệp đó vào danh sách `files` để nó có mặt trong package được phát hành. Backstage cũng hỗ trợ schema JSON; với JSON schema, có thể khai báo meta-schema `https://backstage.io/schema/config-v1`.

### 5.2. Visibility và bảo vệ cấu hình nhạy cảm

Các giá trị visibility:

| Giá trị | Ý nghĩa |
| --- | --- |
| `frontend` | Có thể được cung cấp cho cả frontend và backend |
| `backend` | Chỉ backend nhìn thấy; đây là mặc định |
| `secret` | Chỉ backend nhìn thấy và được xử lý thận trọng hơn trong một số ngữ cảnh như log |

Trong schema TypeScript, có thể đặt annotation `@visibility` trên thuộc tính:

~~~ts
export interface Config {
  deploymentStatus: {
    apiBaseUrl: string;

    /**
     * Không gửi token tới trình duyệt.
     * @visibility secret
     */
    token: string;
  };
}
~~~

`@visibility` áp dụng cho chính thuộc tính được đánh dấu. Với một object lồng nhau chứa nhiều trường nhạy cảm, `@deepVisibility secret` áp dụng xuống các thuộc tính con, phù hợp hơn việc chỉ đánh dấu object cha bằng `@visibility`.

Ví dụ:

~~~ts
export interface Config {
  deploymentStatus: {
    /**
     * Các thông tin xác thực của dịch vụ triển khai.
     * @deepVisibility secret
     */
    credentials: {
      clientId: string;
      clientSecret: string;
    };
  };
}
~~~

Không đánh dấu một object là frontend-visible rồi giả định các trường con cũng tự động được công khai. Cần đọc đúng quy tắc visibility của schema: `visibility` chỉ áp dụng cho thuộc tính được đặt annotation; `deepVisibility` mới áp dụng theo chiều sâu.

**Không đưa token Git, client secret, private key hoặc mật khẩu vào cấu hình frontend.** Đánh dấu schema là `secret` giúp Backstage xử lý trường đó phù hợp hơn, nhưng không thay thế secret manager, kiểm soát quyền truy cập, xoay vòng credential hay quản trị môi trường.

## 6. Phát hiện khóa sai và kiểu dữ liệu sai

Giả sử schema của plugin khai báo:

~~~ts
export interface Config {
  deploymentStatus?: {
    apiBaseUrl: string;
    timeoutMs?: number;
    token: string;
  };
}
~~~

Nhưng tệp YAML lại viết:

~~~yaml
deploymentStatus:
  apiBaseURL: https://ci.example.com
  timeoutMs: "5000"
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

Có hai vấn đề:

1. `apiBaseURL` sai casing so với `apiBaseUrl`. Đây là khóa không được khai báo trong schema.
2. `timeoutMs` được viết thành chuỗi `"5000"` trong khi schema yêu cầu number.

Kiểm tra cấu hình:

~~~bash
yarn backstage-cli config:check --strict
~~~

`config:check` kiểm tra cấu hình được tải và đối chiếu với schema. Tùy chọn `--strict` yêu cầu cấu trúc không có lỗi và không chứa khóa ngoài schema. Vì thế, nó giúp phát hiện typo ở cả khóa cấp cao lẫn khóa lồng nhau. Kiểm tra schema cũng phát hiện các trường hợp sai kiểu hoặc thiếu trường bắt buộc theo khai báo.

Sau khi sửa:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com
  timeoutMs: 5000
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

Chạy lại `config:check` với đúng các tệp mà môi trường thực tế sử dụng. Nếu chỉ kiểm tra `app-config.yaml` trong khi production còn nạp `app-config.production.yaml`, kết quả kiểm tra chưa phản ánh đầy đủ cấu hình production.

### 6.1. Vai trò của `--lax`

Trong CI, có thể chưa cấp secret production cho job kiểm tra. `--lax` cho phép các biến môi trường chưa được phân giải vẫn tồn tại trong quá trình kiểm tra:

~~~bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

`--lax` xử lý trường hợp biến môi trường chưa sẵn sàng; `--strict` vẫn yêu cầu cấu trúc khớp schema và không có khóa lạ. Hai tùy chọn giải quyết hai vấn đề khác nhau. Không dùng `--lax` như lý do bỏ qua kiểm tra khóa hoặc kiểu dữ liệu.

### 6.2. Vì sao một khóa hợp lệ vẫn bị báo là khóa lạ?

Kiểm tra theo thứ tự:

1. Package plugin có thực sự được cài trong ứng dụng đang kiểm tra không?
2. `package.json` của package đã khai báo `configSchema` chưa?
3. Đường dẫn `config.d.ts` hoặc schema JSON có chính xác không?
4. Nếu là `.d.ts`, tệp có export đúng một `Config` type và được đưa vào trường `files` không?
5. Tên khóa trong YAML có đúng casing và đúng cấp lồng nhau không?
6. Lệnh kiểm tra có chạy tại đúng repository/package và nạp đủ các tệp cấu hình không?

Một lỗi schema có thể làm cho khóa plugin bị coi là không hợp lệ dù người viết YAML không gõ sai. Hãy kiểm tra schema được đóng gói và thu thập trước khi sửa cấu hình một cách mù quáng.

## 7. Các công cụ CLI để quan sát cấu hình

Backstage CLI có các lệnh bổ sung cho những mục tiêu khác nhau:

| Lệnh | Mục đích |
| --- | --- |
| `yarn backstage-cli config:docs` | Mở tài liệu tham chiếu schema cấu hình của ứng dụng |
| `yarn backstage-cli config:check --strict` | Kiểm tra cấu hình, bao gồm khóa không có trong schema |
| `yarn backstage-cli config:print` | In cấu hình tĩnh đã được tải |
| `yarn backstage-cli config:print --frontend` | Chỉ in phần cấu hình được phép cung cấp cho frontend |
| `yarn backstage-cli config:schema --format=json` | Xuất schema tổng hợp dưới dạng JSON |

Ví dụ kiểm tra cấu hình production:

~~~bash
yarn backstage-cli config:check --strict --config app-config.yaml --config app-config.production.yaml
~~~

Quan sát cấu hình frontend:

~~~bash
yarn backstage-cli config:print --frontend --config app-config.yaml --config app-config.production.yaml
~~~

Lệnh `config:print --frontend` hữu ích để xác nhận những giá trị nào thực sự được đưa tới trình duyệt. Đừng bật `--with-secrets` trong log CI hoặc phiên terminal được chia sẻ; việc in cấu hình có thể làm lộ dữ liệu nhạy cảm.

`config:docs` giúp tra cứu khóa mà các package hiện cài đặt công bố. `config:schema` hữu ích khi muốn kiểm tra schema tổng hợp hoặc tích hợp vào công cụ khác. Đây là các góc nhìn khác nhau: tài liệu giúp con người tra cứu, schema cho thấy hợp đồng máy có thể xác thực, còn `config:print` cho thấy kết quả cấu hình đã nạp.

## 8. Đọc cấu hình trong code và phân biệt lỗi runtime

Sau khi schema và tệp cấu hình hợp lệ, plugin vẫn phải đọc đúng đường dẫn và kiểu dữ liệu. Config API của Backstage cung cấp các hàm getter có kiểm tra kiểu:

~~~ts
const apiBaseUrl = config.getString('deploymentStatus.apiBaseUrl');
const timeoutMs =
  config.getOptionalNumber('deploymentStatus.timeoutMs') ?? 5000;
const token = config.getString('deploymentStatus.token');
~~~

`getString` yêu cầu giá trị thực sự là string; `getNumber` yêu cầu number. Config API không tự ép chuỗi `"5000"` thành số `5000`. Nếu kiểu dữ liệu không khớp, API báo lỗi cùng đường dẫn cấu hình để lập trình viên tìm nguyên nhân.

Một số nhóm lỗi cần phân biệt:

| Dấu hiệu | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| YAML không tải được | Thụt lề, dấu nháy hoặc cú pháp YAML sai | Kiểm tra tệp và dòng lỗi |
| Không tìm thấy khóa | Tên hoặc cấp lồng nhau sai, nguồn chưa được nạp | So sánh đường dẫn trong code với schema và cấu hình hiệu lực |
| Không nhận giá trị mới | Tệp ưu tiên cao hơn hoặc biến môi trường ghi đè | Xem thứ tự nạp và môi trường của tiến trình |
| Sai kiểu dữ liệu | YAML chứa string thay vì number/boolean hoặc ngược lại | Đối chiếu schema và getter |
| Thiếu giá trị bắt buộc | Không khai báo, include lỗi hoặc biến môi trường vắng mặt | Kiểm tra schema required, include và môi trường chạy |
| Khóa bị báo unknown | Typo hoặc schema của plugin không được thu thập | Kiểm tra strict mode và `configSchema` của package |
| Frontend không thấy khóa | Visibility mặc định backend hoặc thiếu annotation frontend | Dùng `config:print --frontend`, kiểm tra schema |
| Plugin không gọi được API ngoài | URL, credential, DNS, TLS hoặc quyền ở hệ thống đích | Kiểm tra cấu hình backend và lỗi kết nối, không chỉ schema |

Không nên ghi giá trị token hoặc private key vào log để tìm lỗi. Hãy ghi đường dẫn cấu hình, nguồn cấp và thông tin đã được che phù hợp.

## 9. Quy trình kiểm tra cấu hình hiệu lực

Khi một giá trị không đúng như mong đợi, có thể điều tra theo thứ tự:

### Bước 1 — Xác định tiến trình thực sự đang chạy

Ghi nhận lệnh khởi động, package/working directory, container hoặc deployment, các cờ `--config` và giá trị `BACKSTAGE_ENV`. Không suy luận cấu hình runtime chỉ từ terminal local của lập trình viên.

### Bước 2 — Liệt kê tất cả nguồn cấu hình

Xác định `app-config.yaml`, các tệp environment, tệp `.local.yaml`, các cờ `--config`, biến `APP_CONFIG_` và những include được tham chiếu. Đường dẫn tương đối cần được tính từ đúng working directory.

### Bước 3 — Tính thứ tự ưu tiên

Áp dụng quy tắc: environment overrides có ưu tiên cao nhất; trong các tệp, thứ tự nạp quyết định độ ưu tiên; object hợp nhất sâu, array thay thế toàn bộ, `null` biểu thị không có giá trị tại đường dẫn đó.

### Bước 4 — Kiểm tra schema và khóa

Chạy `config:docs` để tra cứu, sau đó `config:check --strict` với đầy đủ các tệp. Nếu CI không có secret, cân nhắc `--lax` để cho phép biến chưa phân giải trong khi vẫn giữ strict validation.

### Bước 5 — Kiểm tra phần frontend có thể nhìn thấy

Chạy `config:print --frontend` với cùng danh sách tệp. Nếu một giá trị cần dùng ở frontend nhưng không xuất hiện, kiểm tra visibility của thuộc tính và schema đóng gói. Không thay visibility thành frontend cho credential.

### Bước 6 — Đối chiếu getter trong plugin

Tìm đúng đường dẫn mà plugin đọc, kiểu getter được gọi và hành vi khi giá trị tùy chọn bị thiếu. Kiểm tra xem plugin có đang đọc `deploymentStatus.apiBaseUrl` hay nhầm sang `deploymentStatus.baseUrl`.

### Bước 7 — Kiểm tra trong môi trường chạy

So sánh môi trường local, CI và production; kiểm tra biến có tồn tại trong tiến trình/container hay chỉ tồn tại trên máy người triển khai. Thay đổi config được nạp lúc startup cần được áp dụng qua lần khởi động hoặc triển khai thích hợp.

## 10. Áp dụng cho các thành phần của developer portal

Trong `DEVOPS_BACKSTAGE`, cấu hình là cầu nối giữa các plugin và hệ thống mà portal tích hợp. Tuy nhiên, cần phân biệt **cấu hình plugin** với **dữ liệu nghiệp vụ hoặc metadata phần mềm**.

| Thành phần | Ví dụ nội dung cấu hình | Dữ liệu không nên nhầm là config |
| --- | --- | --- |
| Software Catalog | Nguồn/provider, quy tắc ingest và tùy chọn xử lý catalog theo schema plugin | `spec.owner`, tên Component, quan hệ System trong metadata entity |
| Software Templates / Scaffolder | Cấu hình backend, action và tích hợp SCM được plugin hỗ trợ | Nội dung template, tham số người dùng nhập và kết quả tạo repository |
| TechDocs | Cấu hình generator, publisher, storage hoặc tích hợp theo package đang dùng | Nội dung Markdown/TechDocs và metadata của tài liệu |
| Plugin CI/CD hoặc triển khai | API base URL, timeout, credential reference, tùy chọn kết nối | Trạng thái build/deployment được truy vấn từ hệ thống CI/CD |
| Đăng nhập và danh tính | Cấu hình provider, callback URL, client ID và secret ở backend | Danh sách người dùng/nhóm và quyền nghiệp vụ thực tế |

Ví dụ, `spec.owner` của một entity Catalog thường đến từ metadata trong repository hoặc nguồn provider. Không nên cố dùng một biến cấu hình toàn cục để thay thế ownership của mọi dịch vụ. Tương tự, template YAML là định nghĩa quy trình tạo phần mềm, còn cấu hình Scaffolder quyết định plugin backend được tích hợp và vận hành ra sao.

## 11. Ví dụ tổng hợp: plugin trạng thái triển khai

Giả sử nhóm nền tảng phát triển plugin `deploymentStatus` để đọc trạng thái pipeline. Backend cần một URL và token; frontend chỉ cần biết trang nào được phép hiển thị hoặc URL công khai nào có thể điều hướng tới.

### 11.1. Tệp cấu hình

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com/api
  timeoutMs: 5000
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

### 11.2. Hợp đồng schema

~~~ts
export interface Config {
  deploymentStatus?: {
    apiBaseUrl: string;
    timeoutMs?: number;
    /**
     * Backend credential.
     * @visibility secret
     */
    token: string;
  };
}
~~~

### 11.3. Kiểm tra trong CI

~~~bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

### 11.4. Xác nhận cấu hình frontend

~~~bash
yarn backstage-cli config:print --frontend --config app-config.yaml --config app-config.production.yaml
~~~

Kết quả mong muốn là `apiBaseUrl` và `timeoutMs` vẫn nằm trong cấu hình backend nếu schema không đánh dấu chúng là frontend-visible; `token` được đánh dấu secret và không được đưa ra trình duyệt. Nếu frontend cần một thông tin công khai, hãy khai báo một trường riêng với ý nghĩa rõ ràng và `@visibility frontend`, thay vì đổi visibility của toàn bộ object chứa credential.

Ví dụ này cũng cho thấy ba lớp kiểm soát độc lập:

1. YAML cung cấp giá trị.
2. Schema xác định khóa, kiểu và visibility.
3. Backend code đọc cấu hình và dùng credential để gọi hệ thống đích.

Nếu bất kỳ lớp nào không nhất quán, plugin có thể không khởi động, đọc sai giá trị hoặc vô tình công khai thông tin.

## 12. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ đọc `app-config.yaml` để kết luận giá trị runtime | Bỏ qua local, environment hoặc environment override | Kiểm tra toàn bộ nguồn và thứ tự nạp |
| Cho rằng nhiều mảng trong các file sẽ được nối lại | Mất provider hoặc project từ cấu hình nền | Nhớ rằng array bị thay thế toàn bộ |
| Truyền `--config` nhưng quên file cơ sở | Thiếu những khóa trước đó vốn có trong mặc định | Truyền tường minh tất cả file cần nạp |
| Không bật `--strict` | Một số khóa gõ sai có thể không bị báo là unknown | Dùng strict trong kiểm tra CI |
| Sửa YAML khi schema plugin chưa được đóng gói | Khóa đúng vẫn bị coi là không biết | Khai báo `configSchema`, đóng gói schema và kiểm tra lại |
| Dùng chuỗi cho trường number/boolean | Getter runtime thất bại vì sai kiểu | Đối chiếu schema và giá trị YAML/JSON |
| Đưa token vào cấu hình frontend | Credential có thể bị gửi tới trình duyệt | Giữ secret ở backend, đánh dấu visibility và dùng secret manager |
| In toàn bộ cấu hình trong log CI | Có thể lộ credential | Chỉ in phần cần thiết, không bật `--with-secrets` |
| Mong biến môi trường thay đổi được đọc ngay lập tức | Tiến trình vẫn giữ cấu hình đã nạp lúc startup | Restart/redeploy theo quy trình |
| Dùng config để lưu metadata owner hoặc trạng thái động | Dữ liệu sai mô hình và khó quản trị theo từng entity | Lưu trong catalog metadata hoặc nguồn nghiệp vụ thích hợp |

## 13. Bài tập thực hành

### Bài tập A — Tính giá trị hiệu lực

Cho các nguồn:

`app-config.yaml`

~~~yaml
portal:
  title: Developer Portal
  baseUrl: http://localhost:3000
  features:
    - catalog
    - techdocs
  integration:
    timeoutMs: 3000
    region: dev
~~~

`app-config.production.yaml`

~~~yaml
portal:
  baseUrl: https://portal.example.com
  features:
    - catalog
  integration:
    region: production
~~~

`app-config.production.local.yaml`

~~~yaml
portal:
  integration:
    timeoutMs: 8000
~~~

Và biến môi trường:

~~~bash
APP_CONFIG_portal_title="Production Portal"
~~~

Yêu cầu:

1. Tính giá trị cuối cùng của `portal.title`, `portal.baseUrl`, `portal.features`, `portal.integration.timeoutMs` và `portal.integration.region`.
2. Giải thích vì sao `techdocs` không còn trong mảng `features`.
3. Nếu tệp local đặt `portal.integration.region: null`, giá trị nào được đọc?

**Gợi ý tự kiểm tra:** `title` lấy từ biến môi trường; `baseUrl` và `features` lấy từ tệp production; `timeoutMs` lấy từ tệp production local; `region` vẫn là `production`. Mảng bị thay thế, object hợp nhất sâu. Nếu region là `null`, không quay lại lấy `dev` hay `production`.

### Bài tập B — Tìm và sửa khóa sai

Schema plugin:

~~~ts
export interface Config {
  buildMonitor?: {
    apiBaseUrl: string;
    requestTimeoutMs?: number;
    /**
     * @visibility secret
     */
    accessToken: string;
  };
}
~~~

Tệp YAML:

~~~yaml
buildMonitor:
  apiBaseURL: https://ci.example.com
  requestTimeoutMs: "10000"
  accessToken:
    $env: BUILD_MONITOR_TOKEN
~~~

Yêu cầu:

1. Xác định từng lỗi trong cấu hình.
2. Viết lại YAML hợp lệ.
3. Chọn lệnh CLI để kiểm tra schema và khóa lạ.
4. Giải thích tại sao `accessToken` không được xuất hiện trong cấu hình frontend.
5. Nêu điều cần kiểm tra nếu strict báo `buildMonitor` không được biết dù YAML đã đúng.

**Gợi ý tự kiểm tra:** Sửa `apiBaseURL` thành `apiBaseUrl`, bỏ dấu nháy quanh `10000` để thành number. Dùng `config:check --strict`; nếu section không được nhận diện, kiểm tra `configSchema` và việc đóng gói `config.d.ts`.

### Bài tập C — Thiết kế kiểm tra cho portal

Chọn một tích hợp đang hoặc sẽ được dùng trong developer portal, ví dụ Git provider, CI/CD, Catalog provider hoặc TechDocs publisher. Xác định:

- Tên và đường dẫn các khóa cấu hình.
- Kiểu dữ liệu và trường bắt buộc.
- Khóa nào chỉ backend được đọc, khóa nào thực sự cần frontend.
- Nguồn cung cấp từng giá trị ở local, CI và production.
- Cách kiểm tra bằng `config:docs`, `config:check --strict` và `config:print --frontend`.
- Cách tránh token hoặc private key xuất hiện trong log và bundle trình duyệt.

Một thiết kế tốt phải cho phép người vận hành xác định nguồn của mỗi giá trị, phát hiện typo trước khi deploy và giữ bí mật ở đúng ranh giới.

## 14. Ghi nhớ

Muốn biết Backstage đang dùng giá trị nào, hãy xác định **đúng tiến trình, đầy đủ nguồn cấu hình và thứ tự ưu tiên**. Muốn biết cấu hình có đúng không, hãy kiểm tra **schema, kiểu dữ liệu, khóa lạ và visibility**. `config:check --strict` là bước quan trọng để phát hiện khóa sai; `config:docs`, `config:schema` và `config:print --frontend` giúp giải thích hợp đồng và kết quả cấu hình.

Trong một developer portal có Catalog, Templates, TechDocs và các plugin DevOps, cấu hình cần được quản lý như một hợp đồng giữa ứng dụng, plugin và môi trường triển khai. Hãy giữ metadata phần mềm ở Catalog, nội dung template/tài liệu ở đúng nguồn của chúng, còn credential ở backend và hệ thống quản lý bí mật. Điều này giúp portal dễ vận hành, dễ nâng cấp và an toàn hơn.

## Tài liệu chính thức để đối chiếu

- [Static Configuration in Backstage](https://backstage.io/docs/conf/)
- [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/)
- [Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/)
- [Reading Backstage Configuration](https://backstage.io/docs/conf/reading/)
- [Backstage CLI Config Module](https://backstage.io/docs/tooling/cli/module-config/)
- [Setting up CI](https://backstage.io/docs/getting-started/ci/)
