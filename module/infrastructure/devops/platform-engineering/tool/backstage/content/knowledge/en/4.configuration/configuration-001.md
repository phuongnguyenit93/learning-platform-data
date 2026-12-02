# Tổ chức app-config.yaml và cấu hình theo môi trường trong Backstage

## 1. Mục tiêu và bối cảnh

Một portal Backstage thường chạy ở nhiều môi trường: máy lập trình viên, môi trường kiểm thử, staging và production. Mỗi môi trường có thể dùng URL, database, danh tính, thông tin tích hợp Git và endpoint dịch vụ khác nhau. Nếu đặt tất cả vào một file duy nhất hoặc ghi credential trực tiếp vào mã nguồn, việc triển khai và bảo vệ portal sẽ khó kiểm soát.

Backstage cung cấp hệ thống cấu hình tĩnh dựa trên YAML. Bài học này thuộc chương **Cấu hình** của module `DEVOPS_BACKSTAGE`, hướng dẫn tổ chức `app-config.yaml`, xếp lớp cấu hình theo môi trường, nạp biến môi trường và bí mật, cũng như kiểm tra cấu hình trước khi chạy portal.

Sau bài học, bạn có thể:

1. Phân chia cấu hình dùng chung, cấu hình cục bộ và cấu hình riêng cho từng môi trường.
2. Giải thích thứ tự nạp và quy tắc ghi đè giữa các file và biến môi trường.
3. Dùng `BACKSTAGE_ENV`, `APP_CONFIG_`, `${VAR}`, `$env`, `$file` và `$include` đúng mục đích.
4. Quản lý credential của Git provider, database và auth provider mà không đưa bí mật vào Git hoặc frontend.
5. Sinh tài liệu cấu hình của app, kiểm tra schema và xác nhận những giá trị frontend có thể nhìn thấy.

**Nguyên tắc thiết kế:** cấu hình trong file mô tả cấu trúc mong muốn; môi trường triển khai cung cấp các giá trị thay đổi theo nơi chạy và các bí mật. Cấu hình phải được kiểm tra cùng phiên bản plugin/package đã cài trong ứng dụng.

## 2. Các lớp cấu hình trong một Backstage app

### 2.1. Vai trò của từng file

Backstage mặc định tìm các file cấu hình ở thư mục gốc ứng dụng:

| File | Mục đích | Có nên commit? |
| --- | --- | --- |
| `app-config.yaml` | Cấu hình nền dùng chung, có thể chia sẻ giữa các môi trường | Có, nếu không chứa bí mật |
| `app-config.local.yaml` | Override dành riêng cho máy phát triển | Không; project scaffold thường đưa file này vào `.gitignore` |
| `app-config.<environment>.yaml` | Giá trị khác nhau theo môi trường, ví dụ `app-config.production.yaml` | Thường có thể commit nếu không chứa bí mật |
| `app-config.<environment>.local.yaml` | Override cục bộ cho một môi trường cụ thể | Không commit |
| File bí mật được nạp ngoài | Credential, private key hoặc cấu hình nhạy cảm được cấp qua secret manager | Không commit nội dung bí mật |

Ví dụ tổ chức thư mục:

```text
backstage-portal/
├── app-config.yaml
├── app-config.development.yaml
├── app-config.staging.yaml
├── app-config.production.yaml
├── app-config.local.yaml                 # local-only, ignored
├── app-config.production.local.yaml      # local-only; add to .gitignore
├── .gitignore
├── package.json
├── packages/
│   ├── app/
│   └── backend/
└── yarn.lock
```

`app-config.yaml` nên chứa các giá trị ổn định, cấu trúc tích hợp và URL có thể chia sẻ. File môi trường chỉ ghi phần khác biệt. Chẳng hạn, cả staging và production cùng dùng một cấu trúc cấu hình GitHub App, nhưng client ID, secret hoặc endpoint có thể được cấp khác nhau.

### 2.2. Một cấu hình nền tối thiểu

Ví dụ rút gọn dưới đây minh họa những phần thường gặp của một portal:

```yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen: 0.0.0.0:7007

organization:
  name: Example Engineering
```

Ý nghĩa:

- `app.title` là tên hiển thị của portal.
- `app.baseUrl` là URL mà trình duyệt dùng để truy cập frontend.
- `backend.baseUrl` là URL public mà frontend và các tích hợp dùng để gọi backend.
- `backend.listen` điều khiển địa chỉ/cổng mà tiến trình backend bind để lắng nghe. Trong triển khai có reverse proxy hoặc container, địa chỉ bind nội bộ có thể khác URL public.
- `organization.name` là tên tổ chức được dùng trong giao diện và ngữ cảnh portal.

`app.baseUrl` và `backend.baseUrl` phải phản ánh địa chỉ mà người dùng hoặc dịch vụ thực sự truy cập được. Nếu cấu hình URL public sai, callback đăng nhập, liên kết, proxy hoặc request từ frontend có thể lỗi dù tiến trình backend vẫn chạy.

Đây là ví dụ cấu trúc, không phải một file hoàn chỉnh cho mọi phiên bản. Các khóa hợp lệ còn phụ thuộc package và plugin đã cài. Hãy dùng schema của ứng dụng để xác nhận trước khi đưa cấu hình vào triển khai.

## 3. Nạp cấu hình theo môi trường bằng BACKSTAGE_ENV

### 3.1. Đặt tên môi trường

Backstage hỗ trợ biến `BACKSTAGE_ENV` để chọn một hoặc nhiều file cấu hình theo môi trường. Ví dụ:

```bash
BACKSTAGE_ENV=staging yarn start
```

Với một giá trị `staging`, hệ thống tìm `app-config.yaml`, `app-config.staging.yaml` và các file local tương ứng nếu tồn tại.

Có thể xếp nhiều môi trường theo thứ tự, phân tách bằng dấu phẩy:

```bash
BACKSTAGE_ENV=e2e-test,production yarn start
```

Khi `BACKSTAGE_ENV=e2e-test,production`, thứ tự mặc định là:

1. `app-config.yaml`
2. `app-config.e2e-test.yaml`
3. `app-config.production.yaml`
4. `app-config.local.yaml`
5. `app-config.e2e-test.local.yaml`
6. `app-config.production.local.yaml`

Nhóm file không có hậu tố `.local` được nạp trước nhóm file local. Trong từng nhóm, các môi trường được xử lý từ trái sang phải. Do đó, `production` ghi đè phần trùng với `e2e-test`; các file local lại có độ ưu tiên cao hơn file tương ứng không phải local.

### 3.2. Thiết lập trên từng shell

Linux hoặc macOS:

```bash
export BACKSTAGE_ENV=staging
yarn start
```

PowerShell:

```powershell
$env:BACKSTAGE_ENV = "staging"
yarn start
```

Windows qua WSL: thiết lập biến trong shell Linux của distro, giống ví dụ Bash. Biến môi trường đặt trong PowerShell của Windows không tự động trở thành biến trong một terminal WSL đã mở độc lập.

Sau khi đổi môi trường, nên khởi động lại tiến trình Backstage để hệ thống nạp lại cấu hình. Các giá trị được nạp từ file, biến môi trường và include được đọc khi khởi động; thay đổi chúng trong lúc tiến trình đang chạy không tự động cập nhật config đã nạp.

### 3.3. BACKSTAGE_ENV không phải NODE_ENV

`BACKSTAGE_ENV` chọn tên file cấu hình Backstage. `NODE_ENV` là biến môi trường của hệ sinh thái Node.js và có ý nghĩa riêng với thư viện/công cụ. Đặt `NODE_ENV=production` không tự động có nghĩa Backstage sẽ nạp `app-config.production.yaml`.

Nếu muốn chọn lớp cấu hình production, đặt rõ `BACKSTAGE_ENV=production` hoặc truyền đúng danh sách file qua `--config`. Có thể đồng thời đặt `NODE_ENV` theo yêu cầu của runtime, nhưng không dùng hai biến thay thế cho nhau.

## 4. Quy tắc hợp nhất và thứ tự ưu tiên

### 4.1. Cấu hình được hợp nhất như thế nào?

Backstage kết hợp các nguồn cấu hình theo độ ưu tiên:

1. Biến môi trường dạng `APP_CONFIG_` có ưu tiên cao nhất.
2. Các file được nạp theo thứ tự; file có ưu tiên cao hơn sẽ ghi đè giá trị trùng.
3. Khi dùng các file mặc định, `app-config.local.yaml` có ưu tiên cao hơn `app-config.yaml`.
4. Khi dùng `BACKSTAGE_ENV`, các file môi trường được xếp theo thứ tự đã nêu ở phần trước, rồi đến các file local.

Quy tắc merge quan trọng:

- **Object** được merge sâu (deep merge). Nếu file sau bổ sung một thuộc tính con, thuộc tính con chưa khai báo trong file trước vẫn được giữ.
- **Primitive** như string, number, boolean được thay thế toàn bộ tại key đó.
- **Array** được thay thế toàn bộ; Backstage không tự nối các phần tử của hai mảng.
- Giá trị `null` được xem như khai báo vắng mặt rõ ràng tại đường dẫn đó; không hiểu nó như lệnh xóa để tự khôi phục giá trị ở file có độ ưu tiên thấp hơn.

Giả sử một package/plugin trong ứng dụng định nghĩa namespace `examplePlugin` với cấu trúc sau. Hai file dưới đây chỉ minh họa quy tắc merge, không phải cấu hình Catalog provider có thể dùng nguyên trạng:

```yaml
# app-config.yaml
examplePlugin:
  rules:
    - allow: [Component, API, Location]
  providers:
    github:
      organization: example-org
      schedule:
        frequency:
          minutes: 30
```

```yaml
# app-config.production.yaml
examplePlugin:
  rules:
    - allow: [Component, API]
  providers:
    github:
      schedule:
        frequency:
          minutes: 10
```

Kết quả merge:

- `examplePlugin.rules` chỉ còn mảng được khai báo trong file production: `Component` và `API`. Phần tử `Location` bị thay thế.
- `examplePlugin.providers.github.organization` vẫn là `example-org` vì object được merge sâu và production không khai báo lại trường này.
- `examplePlugin.providers.github.schedule.frequency.minutes` thành `10`.

Đây là nguyên nhân phổ biến khiến một cấu hình tưởng như chỉ thêm một giá trị lại vô tình làm mất toàn bộ danh sách ở file nền. Khi override mảng, cần khai báo đầy đủ danh sách mong muốn của môi trường đích.

### 4.2. Sử dụng --config

Có thể truyền các file tường minh cho lệnh khởi động:

```bash
yarn start \
  --config ../../app-config.yaml \
  --config ../../app-config.staging.yaml
```

Đường dẫn được tính tương đối từ **working directory của tiến trình thực thi**, không nhất thiết là thư mục gốc repository. Ví dụ trên phù hợp khi tiến trình chạy từ một thư mục con sâu hai cấp; điều chỉnh đường dẫn theo vị trí chạy thực tế.

**Chú ý:** khi truyền bất kỳ cờ `--config` nào, các file mặc định `app-config.yaml` và `app-config.local.yaml` không tự được nạp. Nếu cần cấu hình nền, phải truyền nó một cách tường minh. File đứng sau trong chuỗi `--config` có độ ưu tiên cao hơn file đứng trước.

`--config` hữu ích khi triển khai với một tập file do script hoặc container chỉ định. Với cấu hình môi trường chuẩn, `BACKSTAGE_ENV` thường dễ đọc và ít lặp hơn.

## 5. Cung cấp giá trị động và bí mật

### 5.1. Environment variable substitution

Trong file YAML, cú pháp `${VARIABLE_NAME}` thay giá trị bằng biến môi trường:

```yaml
app:
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
```

Nếu biến bắt buộc không tồn tại, giá trị cấu hình chứa placeholder có thể trở thành `undefined` và làm ứng dụng không khởi động hoặc không vượt qua kiểm tra schema. Vì vậy, pipeline cần cấp đủ biến bắt buộc trước khi start.

Có thể khai báo fallback khi biến chưa được đặt hoặc đang rỗng:

```yaml
app:
  baseUrl: ${APP_BASE_URL:-http://localhost:3000}
```

Giá trị mặc định chỉ nên dùng cho thông tin phù hợp với môi trường mặc định, chẳng hạn URL local. Không đặt fallback dễ đoán cho mật khẩu, token, private key hoặc session secret. Có thể escape cú pháp bằng `$${VARIABLE_NAME}` nếu muốn giữ nguyên chuỗi `${VARIABLE_NAME}`.

### 5.2. Include giá trị từ biến môi trường

`$env` đọc một string từ biến môi trường tại thời điểm khởi động:

```yaml
backend:
  mySecretKey:
    $env: BACKEND_SECRET_KEY
```

Phương thức này hữu ích khi muốn một key cấu hình nhận trực tiếp giá trị từ môi trường. Trong nhiều trường hợp, cú pháp `${VARIABLE_NAME}` thuận tiện hơn vì có thể dùng trong chuỗi URL hoặc đường dẫn.

### 5.3. Đọc nội dung từ file

`$file` đọc toàn bộ nội dung của một file văn bản:

```yaml
backend:
  signing:
    privateKey:
      $file: ./secrets/backend-private-key.pem
```

Đường dẫn tương đối được tính từ **file cấu hình chứa include**. Trong triển khai production, mount file từ secret manager hoặc hệ thống quản lý secret vào vị trí chỉ tiến trình cần thiết có quyền đọc. Đảm bảo file không được đưa vào image hoặc commit nhầm vào Git.

### 5.4. Include một file YAML/JSON khác

`$include` cho phép tách một phần cấu hình sang file khác:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: secrets.${BACKSTAGE_ENV}.yaml
```

Ví dụ, file `secrets.production.yaml` được mount từ kho bí mật có thể chứa `appId`, `clientId`, `clientSecret`, `webhookSecret` và `privateKey`. Không commit nội dung thật của file này.

`$include` cũng hỗ trợ file JSON, YAML và chọn một nhánh bằng fragment như `./secrets.json#github.app`. Việc tách file giúp tổ chức cấu hình theo chức năng hoặc nguồn cấp, nhưng file chứa secret vẫn phải được bảo vệ như secret.

### 5.5. Chọn cơ chế phù hợp

| Cơ chế | Dùng cho | Lưu ý |
| --- | --- | --- |
| `${VAR}` | Nội suy biến vào chuỗi YAML, ví dụ URL | Biến bắt buộc phải có; có thể dùng fallback `:-` |
| `$env` | Nạp một string từ biến môi trường vào key | Đọc khi khởi động |
| `$file` | Nạp nội dung file văn bản, ví dụ private key | Đường dẫn tương đối với file cấu hình nguồn |
| `$include` | Nạp cấu trúc YAML/JSON hoặc một nhánh cấu hình | File nguồn phải được cấp và bảo vệ đúng cách |
| `APP_CONFIG_` | Override một key config trực tiếp từ môi trường | Nên dùng tiết chế; value được parse như JSON trước |
| Secret manager / platform secret | Cấp credential cho workload khi triển khai | Ưu tiên cho secret production và quản lý vòng đời/rotation |

Các include được nạp khi ứng dụng khởi động. Khi secret được xoay vòng hoặc file mount thay đổi, cần thực hiện quy trình restart/redeploy thích hợp để Backstage đọc lại giá trị.

## 6. Override trực tiếp bằng APP_CONFIG_

### 6.1. Cấu trúc tên biến

Biến có tiền tố `APP_CONFIG_` ánh xạ trực tiếp đến đường dẫn config. Phần sau tiền tố được chia thành các cấp key bằng dấu gạch dưới; cách viết hoa/thường được giữ nguyên.

Ví dụ:

```bash
export APP_CONFIG_app_baseUrl='"https://staging.example.com"'
export APP_CONFIG_app_title='"Developer Portal Staging"'
```

Hai biến trên tương ứng với `app.baseUrl` và `app.title`. Backstage parse giá trị như JSON để giữ kiểu dữ liệu; nếu chuỗi không phải JSON hợp lệ, giá trị được dùng như string. Vì vậy:

- `APP_CONFIG_backend_listen_port=7007` trở thành number.
- `APP_CONFIG_feature_enabled=true` trở thành boolean.
- Muốn truyền string có nội dung `false`, cần quote theo JSON: `APP_CONFIG_example='"false"'`.

Trong PowerShell, cách gán string JSON:

```powershell
$env:APP_CONFIG_app_baseUrl = '"https://staging.example.com"'
$env:APP_CONFIG_app_title = '"Developer Portal Staging"'
```

`APP_CONFIG_` có ưu tiên cao nhất trong quá trình hợp nhất. Điều này rất hữu ích cho một số override nhỏ hoặc tái sử dụng cùng artifact giữa staging và production. Không nên dùng hàng chục biến loại này để thay thế hoàn toàn cấu trúc file YAML vì khó review và khó tái lập môi trường.

Các biến `APP_CONFIG_` cũng có thể ghi đè giá trị cấu hình dùng cho frontend. Chỉ những key mà schema cho phép hiển thị frontend mới được đưa đến trình duyệt; không dựa vào việc đặt biến trong môi trường backend để biến một credential thành bí mật nếu schema đã đánh dấu nó là frontend.

## 7. Bảo vệ cấu hình frontend và backend

### 7.1. Cấu hình có thể được chia sẻ với frontend

Backstage dùng một hệ thống cấu hình chung cho frontend và backend. Mặc định, config chỉ được phép dùng ở backend trừ khi schema đánh dấu rõ khả năng hiển thị frontend. Do đó, **không giả định mọi key trong YAML đều là bí mật backend**; cần kiểm tra schema của plugin và kết quả cấu hình frontend.

Schema có thể đánh dấu visibility:

| Visibility | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `frontend` | Frontend và backend | Giá trị được phép gửi đến trình duyệt |
| `backend` | Chỉ backend | Giá trị chỉ dành cho backend; đây là mặc định |
| `secret` | Chỉ backend | Được xử lý thận trọng hơn trong một số ngữ cảnh, ví dụ có thể loại khỏi log |

Trong TypeScript schema, ví dụ:

```typescript
export interface Config {
  app: {
    /** @visibility frontend */
    baseUrl: string;
  };
  backend: {
    /**
     * @deepVisibility secret
     */
    githubCredentials: {
      clientSecret: string;
      privateKey: string;
    };
  };
}
```

`visibility` áp dụng lên field được đánh dấu; `deepVisibility` áp dụng cho field và các cấp con. Với object chứa nhiều credential, dùng `@deepVisibility secret` để tránh một trường con bị lộ do schema khai báo không đầy đủ. Plugin/package có thể đóng góp schema riêng, các schema này được hợp nhất khi kiểm tra.

### 7.2. Những quy tắc bảo vệ secret

- Không ghi GitHub token, client secret, database password, webhook secret, private key hoặc session secret vào `app-config.yaml` được commit.
- Dùng biến môi trường được cấp bởi hệ thống triển khai, secret manager, hoặc file secret được mount với quyền đọc giới hạn.
- Không đánh dấu credential là `frontend`. Giá trị frontend gửi tới trình duyệt không còn là bí mật.
- Chỉ cấp cho tiến trình Backstage các credential cần thiết và giới hạn quyền trên Git provider, database, cloud và cluster.
- Xoay vòng credential theo quy trình; sau khi thay secret cần restart/redeploy nếu cấu hình được nạp lúc khởi động.
- Không in toàn bộ config đã resolve vào log chia sẻ hoặc artifact CI. Dùng `config:print --frontend` để xem cấu hình frontend, không dump secret backend.

`app-config.local.yaml` tiện cho thử nghiệm vì project scaffold mặc định bỏ qua file này trong Git, nhưng đó không phải kho bí mật production. Máy developer vẫn cần mã hóa đĩa, bảo vệ quyền truy cập và tránh đồng bộ file local lên nơi không được phép.

## 8. Tổ chức cấu hình tích hợp cho DEVOPS_BACKSTAGE

Portal trong module `DEVOPS_BACKSTAGE` có thể kết nối Git provider, auth provider, Catalog, TechDocs, Scaffolder và công cụ DevOps. Nên nhóm cấu hình theo namespace do plugin định nghĩa, đồng thời giữ các biến môi trường nhạy cảm bên ngoài file commit.

Ví dụ minh họa cấu trúc GitHub App:

```yaml
# app-config.yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          clientId: ${GITHUB_CLIENT_ID}
          clientSecret: ${GITHUB_CLIENT_SECRET}
          webhookSecret: ${GITHUB_WEBHOOK_SECRET}
          privateKey: ${GITHUB_PRIVATE_KEY}
```

Trong ví dụ, `appId` là số minh họa và cần thay bằng GitHub App ID thực của tổ chức. Nền tảng triển khai cấp các biến `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_WEBHOOK_SECRET` và `GITHUB_PRIVATE_KEY` từ nguồn cấu hình phù hợp. Các giá trị phải phù hợp với schema của phiên bản plugin tích hợp GitHub được cài. Không chép credential thực vào ví dụ, file commit hoặc tài liệu học.

Ví dụ file `app-config.staging.yaml` có thể chỉ chứa những giá trị riêng của môi trường:

```yaml
app:
  baseUrl: https://backstage.staging.example.com

backend:
  baseUrl: https://backstage-api.staging.example.com
```

File `app-config.production.yaml` thay bằng URL production và các thiết lập môi trường tương ứng. Những phần chung như cấu trúc tích hợp, tên tổ chức hoặc quy tắc Catalog có thể giữ ở file nền nếu không phụ thuộc môi trường.

Đối với database, auth, TechDocs storage và các plugin Kubernetes/CI/CD, cần kiểm tra schema tương ứng từ ứng dụng đang triển khai. Tên key và cấu trúc có thể khác theo phiên bản plugin; không sao chép cấu hình từ một hướng dẫn cũ mà bỏ qua `config:docs` và `config:check`.

## 9. Sinh tài liệu và kiểm tra cấu hình

### 9.1. Khám phá các key được hỗ trợ

Trong thư mục gốc của Backstage app:

```bash
yarn backstage-cli config:docs
```

Lệnh này sinh tài liệu tham chiếu cấu hình cho ứng dụng cụ thể, bao gồm các key được package/plugin đã cài hỗ trợ và thông tin về việc chúng có cần hiển thị ở frontend hay không. Đây là nguồn tra cứu quan trọng khi thêm plugin hoặc thay đổi phiên bản.

### 9.2. Kiểm tra schema và cấu trúc

Kiểm tra cấu hình production cùng cấu hình nền:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

- `--strict` yêu cầu cấu trúc key phù hợp với schema được hợp nhất từ các package/plugin.
- `--lax` cho phép các biến môi trường chưa được resolve, hữu ích trong CI khi không cấp secret production vào job kiểm tra.
- Truyền tất cả file cấu hình cần kiểm tra qua `--config`. Khi đã có cờ này, đừng giả định Backstage sẽ tự nạp thêm file mặc định.

`config:check` kiểm tra schema và tính hợp lệ cấu hình theo các lựa chọn đã truyền; nó không chứng minh Git credential có quyền truy cập, database đang hoạt động, URL có thể truy cập từ trình duyệt hay plugin kết nối thành công với cluster.

### 9.3. Kiểm tra dữ liệu gửi đến frontend

Để xem cấu hình frontend sau khi hợp nhất:

```bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Lệnh này giúp phát hiện trường nào đang được công khai cho trình duyệt. Trước khi chia sẻ output, vẫn cần rà soát dữ liệu và bảo đảm schema đánh dấu visibility đúng. Không dùng lệnh in toàn bộ cấu hình đã resolve vào log công khai.

### 9.4. Đưa kiểm tra vào CI

Một pipeline cơ bản nên kiểm tra cấu hình cùng với lint, test và build. Ví dụ bước kiểm tra:

```yaml
steps:
  - name: Validate Backstage configuration
    run: |
      yarn backstage-cli config:check --lax --strict \
        --config app-config.yaml \
        --config app-config.production.yaml
```

Job CI chỉ cần cấu hình không nhạy cảm và schema. Các giá trị bí mật production có thể chưa được cấp khi chạy `--lax`. Việc xác thực kết nối với Git, database hoặc cloud nên là bước kiểm thử tích hợp riêng trong môi trường được kiểm soát.

## 10. Quy trình triển khai cấu hình có thể lặp lại

Khi chuẩn bị một môi trường mới, platform team có thể thực hiện:

1. **Liệt kê yêu cầu:** xác định URL frontend/backend, database, auth provider, Git integration, TechDocs storage và các plugin cần cấu hình.
2. **Định nghĩa file nền:** đặt cấu trúc chung, giá trị mặc định an toàn và các phần cấu hình không nhạy cảm trong `app-config.yaml`.
3. **Tách phần khác biệt:** tạo `app-config.development.yaml`, `app-config.staging.yaml` hoặc `app-config.production.yaml` khi giá trị thay đổi theo môi trường.
4. **Cấp secret:** đưa credential vào secret manager hoặc môi trường runtime; ánh xạ bằng `${VAR}`, `$env`, `$file` hoặc `$include`.
5. **Chọn lớp môi trường:** đặt `BACKSTAGE_ENV` hoặc truyền danh sách `--config` tường minh.
6. **Kiểm tra schema:** chạy `config:docs` khi cần tra cứu và `config:check --strict` trước khi khởi động.
7. **Kiểm tra frontend visibility:** chạy `config:print --frontend` và xác nhận không có credential.
8. **Khởi động và kiểm thử tích hợp:** xác nhận URL, auth, Catalog, TechDocs, Scaffolder và plugin truy cập được hệ thống đích.
9. **Lưu dấu thay đổi:** review diff của các file cấu hình đã commit, ghi nhận biến/secret bắt buộc theo tên (không ghi giá trị), và cập nhật tài liệu vận hành.

Sơ đồ luồng:

```mermaid
flowchart TD
    A["app-config.yaml<br/>cấu hình nền"] --> M["Config loader"]
    B["app-config.<env>.yaml<br/>theo môi trường"] --> M
    C["app-config.local.yaml<br/>override local"] --> M
    D["Environment / Secret Manager"] --> M
    E["APP_CONFIG_* overrides"] --> M
    M --> F["Merge theo độ ưu tiên"]
    F --> G["Validate schema: config:check"]
    G --> H["Resolved configuration"]
    H --> I["Backend plugins"]
    H --> J["Frontend-visible config theo schema"]
```

Trong sơ đồ, các nguồn được nạp theo cơ chế lựa chọn file và quy tắc ưu tiên của Backstage. Secret manager thường cấp giá trị cho biến môi trường hoặc file mount; bản thân Backstage không tự động kết nối mọi secret manager nếu hạ tầng chưa cấu hình cơ chế cấp secret tương ứng.

## 11. Lỗi thường gặp khi tổ chức app-config

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Thay đổi `app-config.staging.yaml` nhưng không có hiệu lực | Chưa đặt `BACKSTAGE_ENV=staging` hoặc file không được nạp | Kiểm tra biến môi trường và thứ tự file |
| `NODE_ENV=production` nhưng Backstage vẫn dùng config nền | Nhầm `NODE_ENV` với `BACKSTAGE_ENV` | Đặt đúng `BACKSTAGE_ENV` hoặc dùng `--config` |
| File `app-config.yaml` biến mất khỏi cấu hình khi thêm `--config` | Các cờ `--config` thay thế bộ file mặc định | Truyền cả file nền và file override |
| Một phần tử trong `catalog.rules` hoặc danh sách khác bị mất | Array ở file ưu tiên cao thay thế toàn bộ array trước đó | Khai báo đầy đủ mảng mong muốn |
| Backend báo thiếu biến môi trường | Placeholder `${VAR}` không có giá trị lúc khởi động | Cấp biến bắt buộc; chỉ dùng fallback cho giá trị không nhạy cảm |
| Cấu hình boolean bị hiểu thành string | Giá trị `APP_CONFIG_` không được quote/serialize đúng kiểu JSON | Truyền `true`/`false` cho boolean; dùng JSON string khi cần string |
| `config:check` báo unknown key | Plugin không được cài, key sai chính tả hoặc schema khác phiên bản | Chạy `config:docs`, kiểm tra plugin và schema |
| Secret xuất hiện trong output frontend | Schema visibility khai báo sai hoặc đánh dấu frontend cho object nhạy cảm | Dùng `secret`/`backend` đúng phạm vi và kiểm tra `config:print --frontend` |
| Đã thay secret nhưng ứng dụng vẫn dùng giá trị cũ | Config được nạp lúc khởi động | Thực hiện restart/redeploy theo quy trình |
| Cấu hình local bị đưa vào commit | File local chưa được ignore hoặc bị force-add | Kiểm tra `.gitignore` và loại bỏ file nhạy cảm khỏi lịch sử chia sẻ theo quy trình xử lý secret |

Khi chẩn đoán, hãy xác nhận file nào thực sự được nạp trước, sau đó kiểm tra giá trị nguồn và quy tắc merge. Nếu cấu trúc hợp lệ nhưng tích hợp vẫn thất bại, chuyển sang kiểm tra credential, network, quyền API và trạng thái dịch vụ đích.

## 12. Bài tập thực hành

Một nhóm platform triển khai cùng một Backstage app ở local và staging. Portal có GitHub integration, Catalog và TechDocs. Yêu cầu:

1. Tạo cấu trúc `app-config.yaml`, `app-config.staging.yaml` và `app-config.local.yaml`.
2. Đặt URL frontend/backend dùng chung ở file nền; override URL staging ở file môi trường.
3. Cấu hình GitHub App bằng biến môi trường cho `clientSecret` và `privateKey`; không ghi giá trị bí mật vào file commit.
4. Đặt `BACKSTAGE_ENV=staging` và giải thích danh sách file được nạp.
5. Tạo ví dụ hai file có object và array rồi dự đoán kết quả merge.
6. Chạy `yarn backstage-cli config:docs`, `config:check --lax --strict` và `config:print --frontend`.
7. Kiểm tra output frontend không có GitHub secret, private key hoặc database password.

**Tiêu chí hoàn thành:** người học giải thích đúng thứ tự ưu tiên, dự đoán đúng cách merge object/array, chọn đúng cơ chế cấp secret, xác định được key nào có thể đến frontend và kiểm tra được schema cấu hình của ứng dụng.

## Tài liệu tham khảo chính thức

- [Backstage – Static Configuration](https://backstage.io/docs/conf/)
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage – Defining Configuration for Plugins](https://backstage.io/docs/conf/defining/)
- [Backstage – Setting up CI and Configuration Validation](https://backstage.io/docs/getting-started/ci/)
- [Backstage – Reading Configuration](https://backstage.io/docs/conf/reading/)
