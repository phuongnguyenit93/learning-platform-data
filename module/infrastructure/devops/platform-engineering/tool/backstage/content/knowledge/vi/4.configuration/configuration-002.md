# Hiểu thứ tự nạp, hợp nhất và ghi đè các nguồn cấu hình

## 1. Vì sao thứ tự cấu hình quan trọng?

Trong module **DEVOPS_BACKSTAGE**, Backstage kết nối Software Catalog, metadata sở hữu, Software Templates và TechDocs thành một cổng thông tin tự phục vụ. Cùng một portal có thể chạy trên máy lập trình viên, môi trường kiểm thử và production; mỗi môi trường có thể dùng URL khác nhau, endpoint CI/CD khác nhau, danh sách nguồn Catalog khác nhau và credential riêng.

Nếu mọi giá trị đều được ghi trực tiếp vào một tệp YAML, nhóm vận hành khó tái sử dụng cùng một bản build cho nhiều môi trường và có nguy cơ đưa bí mật vào Git. Nếu có nhiều tệp cấu hình mà không hiểu quy tắc ưu tiên, một giá trị cũ có thể âm thầm ghi đè giá trị mới, hoặc một danh sách cấu hình bị thay toàn bộ ngoài dự kiến.

Backstage cung cấp một hệ thống cấu hình tĩnh (*static configuration*) để:

- Tập trung cấu hình ứng dụng và plugin trong các tệp YAML.
- Chồng nhiều nguồn cấu hình theo thứ tự ưu tiên.
- Ghi đè cấu hình cho từng môi trường mà không cần sửa tệp nền.
- Đưa dữ liệu động và bí mật vào cấu hình từ biến môi trường hoặc tệp được mount.
- Kiểm tra cấu hình theo schema mà các package/plugin cung cấp.
- Quy định giá trị nào được phép xuất hiện ở frontend.

**Mục tiêu của bài học:** hiểu nguồn nào được nạp, nguồn nào có quyền ưu tiên cao hơn, object và array được hợp nhất ra sao, và cách kiểm tra giá trị cuối cùng mà plugin Backstage thực sự đọc được.

## 2. Cấu trúc cấu hình của Backstage

Backstage lưu cấu hình trong YAML. Tệp nền thường là `app-config.yaml`; tệp `app-config.local.yaml` được dùng cho ghi đè cục bộ và trong bộ khởi tạo dự án thường đã được thêm vào `.gitignore`.

Ví dụ cấu hình cơ bản:

~~~yaml
app:
  title: Internal Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
    credentials: true

organization:
  name: Example Engineering

catalog:
  rules:
    - allow: [Component, API, System, Domain]
~~~

Các nhóm cấu hình thường gặp:

| Nhóm | Ví dụ nội dung | Mục đích |
| --- | --- | --- |
| `app` | Tiêu đề, URL gốc của portal, cấu hình frontend | Xác định ứng dụng mà người dùng truy cập |
| `backend` | URL, CORS, cấu hình HTTP và dịch vụ backend | Xác định cách backend được truy cập và vận hành |
| `organization` | Tên tổ chức | Hiển thị ngữ cảnh tổ chức |
| `auth` | Provider đăng nhập, môi trường xác thực | Kết nối danh tính và sign-in |
| `integrations` | GitHub/GitLab và các hệ thống tích hợp | Cấu hình kết nối tới hệ thống bên ngoài |
| `catalog` | Quy tắc, nguồn và xử lý Catalog | Nạp Software Catalog |
| `techdocs` | Builder, publisher và nơi lưu tài liệu | Sinh và phân phối TechDocs |
| `scaffolder` | Cấu hình workflow/action | Hỗ trợ Software Templates |

Không phải mọi Backstage app đều có cùng các khóa. Cấu hình khả dụng phụ thuộc vào plugin và package được cài trong ứng dụng. Có thể sinh tài liệu tham chiếu đúng với project đang làm bằng:

~~~bash
yarn backstage-cli config:docs
~~~

Lệnh này giúp xác định khóa nào tồn tại, kiểu dữ liệu mong đợi và cấu hình nào có thể hiển thị ở frontend. Không nên đoán khóa chỉ từ tên plugin hoặc sao chép nguyên cấu hình của một phiên bản khác.

## 3. Các nguồn cấu hình và cách chọn tệp

### 3.1. Nạp mặc định

Khi không truyền cờ `--config`, Backstage mặc định nạp:

1. `app-config.yaml`
2. `app-config.local.yaml`, nếu tệp tồn tại

`app-config.local.yaml` thích hợp cho các giá trị riêng của máy phát triển, chẳng hạn URL dịch vụ local hoặc credential thử nghiệm. Tệp này thường bị Git ignore trong dự án được tạo bằng `create-app`, nhưng nhóm vẫn phải xác minh `.gitignore` của repository thực tế.

### 3.2. Tách cấu hình theo môi trường với `BACKSTAGE_ENV`

Biến `BACKSTAGE_ENV` cho phép chọn các tệp theo tên môi trường. Ví dụ:

~~~bash
BACKSTAGE_ENV=staging
~~~

Backstage sẽ xếp cấu hình nền và cấu hình staging trước các tệp local tương ứng. Các phiên bản hỗ trợ cấu hình nhiều môi trường cho phép truyền danh sách phân cách bằng dấu phẩy. Ví dụ:

~~~bash
BACKSTAGE_ENV=e2e-test,production
~~~

Thứ tự nạp theo tài liệu hiện hành:

| Thứ tự | Tệp | Ý nghĩa |
| ---: | --- | --- |
| 1 | `app-config.yaml` | Cấu hình nền bắt buộc theo mặc định |
| 2 | `app-config.e2e-test.yaml` | Lớp môi trường e2e-test |
| 3 | `app-config.production.yaml` | Lớp production; ưu tiên cao hơn e2e-test |
| 4 | `app-config.local.yaml` | Ghi đè cục bộ trên các lớp không-local |
| 5 | `app-config.e2e-test.local.yaml` | Ghi đè local riêng cho e2e-test |
| 6 | `app-config.production.local.yaml` | Ghi đè local riêng cho production |

Các tệp môi trường không có hậu tố `.local` được nạp trước các tệp local. Trong từng nhóm, thứ tự môi trường đi từ trái sang phải; môi trường xuất hiện sau có ưu tiên cao hơn môi trường trước. Những tệp môi trường ngoài `app-config.yaml` là tùy chọn và chỉ được nạp nếu tồn tại.

Khả năng xếp chồng nhiều giá trị `BACKSTAGE_ENV` được bổ sung trong dòng `@backstage/config-loader` 1.11.0, phát hành cùng Backstage 1.53.0. Nếu ứng dụng dùng phiên bản cũ, cần kiểm tra tài liệu và package thực tế trước khi dựa vào cú pháp danh sách phân cách bằng dấu phẩy.

### 3.3. Chỉ định tệp bằng `--config`

Có thể chỉ định một hoặc nhiều tệp cấu hình khi chạy ứng dụng:

~~~bash
yarn start --config app-config.yaml --config app-config.staging.yaml
~~~

Các tệp được nạp theo thứ tự cờ xuất hiện; **cờ cuối cùng có ưu tiên cao nhất**. Đường dẫn tương đối được tính từ working directory của process đang chạy. Nếu backend chạy từ `packages/backend`, đường dẫn tới tệp ở root repository có thể cần dạng `../../app-config.yaml`.

Một điểm dễ bỏ sót: khi đã truyền bất kỳ cờ `--config` nào, Backstage **không tự nạp bộ tệp mặc định** `app-config.yaml` và `app-config.local.yaml). Vì vậy, nếu muốn dùng cấu hình nền cùng cấu hình staging, phải liệt kê cả hai như ví dụ trên.

Có thể truyền URL thay cho đường dẫn local, nhưng khi dùng URL, cấu hình gọi `loadBackendConfig` cũng phải bật tùy chọn `remote` tương ứng. Đừng giả định một URL trong `--config` sẽ tự được tải từ xa nếu loader chưa được cấu hình cho phép.

## 4. Thứ tự ưu tiên tổng thể

Sau khi các tệp được chọn, Backstage hợp nhất chúng theo thứ tự ưu tiên. Với cách nạp mặc định, có thể ghi nhớ:

~~~text
app-config.yaml
    ↓
app-config.<environment>.yaml
    ↓
app-config.local.yaml
    ↓
app-config.<environment>.local.yaml
    ↓
APP_CONFIG_* environment overrides
~~~

Với nhiều môi trường, mỗi nhóm môi trường được xếp trái sang phải như phần trước. Biến môi trường bắt đầu bằng `APP_CONFIG_` có ưu tiên cao nhất trong các nguồn cấu hình được mô tả ở đây.

| Nguồn | Thứ tự ưu tiên | Vai trò |
| --- | --- | --- |
| `app-config.yaml` | Thấp nhất trong bộ mặc định | Giá trị nền dùng chung |
| `app-config.<env>.yaml` | Cao hơn file nền; theo thứ tự môi trường | Ghi đè theo môi trường |
| `app-config.local.yaml` | Cao hơn tất cả file không-local | Tùy chỉnh cục bộ |
| `app-config.<env>.local.yaml` | Theo thứ tự môi trường, sau file local nền | Ghi đè local theo môi trường |
| File từ `--config` | Theo thứ tự cờ; cờ cuối cao nhất | Chọn tường minh chuỗi cấu hình |
| `APP_CONFIG_*` | Cao nhất | Ghi đè một đường dẫn cấu hình cụ thể |

Hàng `--config` là một cách chọn chuỗi tệp thay cho bộ mặc định; không nên hiểu nó là một lớp luôn tự động được cộng thêm vào tất cả các tệp mặc định. Nếu dùng `--config`, thứ tự trong chuỗi cờ quyết định ưu tiên của các file đã chọn.

## 5. Quy tắc hợp nhất: object, array, giá trị nguyên thủy và null

Backstage không hợp nhất mọi loại dữ liệu theo cùng một cách:

- **Object được deep merge:** các khóa con từ nguồn có độ ưu tiên thấp vẫn được giữ lại nếu nguồn cao hơn không cung cấp giá trị tương ứng.
- **Primitive bị thay thế hoàn toàn:** string, number, boolean ở nguồn ưu tiên cao thay cho giá trị trước đó.
- **Array bị thay thế toàn bộ:** mảng mới thay cả mảng cũ, không nối phần tử và không hợp nhất theo index.
- **`null` biểu thị cấu hình vắng mặt một cách tường minh:** nó ngăn việc đọc rơi xuống giá trị ở nguồn ưu tiên thấp hơn; khi truy vấn, đường dẫn vẫn được coi như không có giá trị cấu hình.

### 5.1. Ví dụ deep merge object

`app-config.yaml`:

~~~yaml
backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
    credentials: true
    methods: [GET, POST]
~~~

`app-config.production.yaml`:

~~~yaml
backend:
  baseUrl: https://backstage.example.com
  cors:
    origin: https://backstage.example.com
~~~

Sau khi hợp nhất, object `backend` và `backend.cors` giữ các khóa không bị ghi đè:

~~~yaml
backend:
  baseUrl: https://backstage.example.com
  cors:
    origin: https://backstage.example.com
    credentials: true
    methods: [GET, POST]
~~~

`backend.baseUrl` và `backend.cors.origin` nhận giá trị production. `credentials` và `methods` vẫn lấy từ file nền vì file production không định nghĩa hai khóa đó.

### 5.2. Array bị thay thế, không nối

`app-config.yaml`:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payment-api/blob/main/catalog-info.yaml
    - type: url
      target: https://github.com/acme/order-api/blob/main/catalog-info.yaml
~~~

`app-config.production.yaml`:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/entities.yaml
~~~

Kết quả `catalog.locations` chỉ có **một phần tử** từ file production. Hai location ở file nền không tự được nối vào. Nếu production cần cả ba nguồn, phải khai báo đầy đủ cả ba trong mảng production.

Điều này cũng áp dụng cho mảng `rules`, `providers`, `integrations` hoặc danh sách kết nối nếu chúng được định nghĩa dưới dạng array. Với các cấu hình thường cần ghi đè từng mục độc lập, tài liệu Backstage khuyến nghị cân nhắc object keyed-by-name thay vì array, khi schema và plugin cho phép.

### 5.3. Giá trị null và trường hợp không fallback

Giả sử file nền định nghĩa:

~~~yaml
myPlugin:
  endpoint: https://api.example.com
~~~

File có độ ưu tiên cao hơn ghi:

~~~yaml
myPlugin:
  endpoint: null
~~~

Khi đó, việc đọc `myPlugin.endpoint` không quay về URL từ file nền. Nếu plugin dùng `getOptionalString('myPlugin.endpoint')`, nó nhận `undefined` và có thể dùng fallback do code quy định; nếu dùng `getString(...)`, cấu hình bắt buộc bị thiếu và sẽ phát sinh lỗi. Đây là cách chủ động làm cho một giá trị không còn khả dụng ở lớp ưu tiên cao hơn, không phải cú pháp xóa một phần tử trong array.

## 6. Ghi đè từng khóa bằng biến môi trường `APP_CONFIG_`

Để ghi đè một đường dẫn cấu hình cụ thể mà không tạo thêm tệp YAML, có thể dùng biến môi trường có tiền tố `APP_CONFIG_`.

Quy tắc:

1. Bỏ tiền tố `APP_CONFIG_`.
2. Phần tên còn lại được ánh xạ thành đường dẫn cấu hình; dấu gạch dưới `_` được thay bằng dấu chấm `.`.
3. Tên biến có phân biệt chữ hoa/chữ thường.
4. Giá trị được parse như JSON; nếu không parse được JSON thì được hiểu là chuỗi.

Ví dụ ghi đè `app.baseUrl`:

~~~bash
export APP_CONFIG_app_baseUrl='"https://backstage.example.com"'
~~~

Ví dụ ghi đè một giá trị boolean:

~~~bash
export APP_CONFIG_backend_cors_credentials='false'
~~~

Giá trị `false` được parse thành boolean. Nếu muốn giá trị string là `"false"`, phải truyền chuỗi JSON có dấu nháy kép bên trong:

~~~bash
export APP_CONFIG_example='"false"'
~~~

Nếu truyền `false` không có dấu nháy kép, giá trị được hiểu là boolean `false`, không phải string. Kiểu dữ liệu quan trọng vì Config API kiểm tra kiểu khi đọc; Backstage không tự chuyển một string thành number hay boolean theo mong muốn của người gọi.

Nên dùng `APP_CONFIG_` cho một vài khác biệt nhỏ giữa các môi trường hoặc khi triển khai cần tái sử dụng cùng artifact. Không nên biến hàng chục biến môi trường thành một bản cấu hình YAML thứ hai khó kiểm soát. Với cấu hình lớn, hãy giữ cấu trúc trong file và dùng biến môi trường để đưa vào những giá trị thật sự thay đổi.

## 7. Phân biệt ba cơ chế đưa dữ liệu môi trường vào YAML

Backstage hỗ trợ ba cú pháp thường gặp: **environment variable substitution**, **include** và **APP_CONFIG override**. Chúng có mục đích khác nhau.

### 7.1. Thay thế biến trong chuỗi: `${VAR}`

Trong file YAML:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST}
~~~

Backstage thay `${PORTAL_HOST}` bằng giá trị môi trường khi nạp cấu hình. Nếu biến không tồn tại, toàn bộ giá trị cấu hình đó sẽ trở thành `undefined`. Có thể cung cấp giá trị mặc định:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST:-localhost:3000}
~~~

Nếu biến chưa được đặt hoặc có giá trị rỗng, phần sau `:-` được sử dụng. Khi cần giữ nguyên chuỗi có dạng `${...}` mà không thay thế, dùng cú pháp escape:

~~~yaml
somePlugin:
  template: '$${NOT_A_BACKSTAGE_VARIABLE}'
~~~

### 7.2. Lấy giá trị từ biến hoặc file: `$env` và `$file`

`$env` đọc chuỗi từ biến môi trường:

~~~yaml
integrations:
  internalApi:
    token:
      $env: INTERNAL_API_TOKEN
~~~

`$file` đọc toàn bộ nội dung của một tệp văn bản; đường dẫn tương đối được tính từ **tệp cấu hình đang chứa include**:

~~~yaml
integrations:
  github:
    privateKey:
      $file: ./secrets/github-app.pem
~~~

Cách này phù hợp khi secret manager hoặc hệ thống triển khai mount private key thành file mà process backend có thể đọc.

### 7.3. Nạp một file cấu hình khác: `$include`

`$include` có thể nạp và parse file JSON, YAML hoặc YML. Có thể chọn một phần của file bằng fragment `#` với đường dẫn key phân cách bằng dấu chấm:

~~~yaml
auth:
  providers:
    github:
      development:
        $include: ./secrets/auth-providers.yaml#github.development
~~~

File được include:

~~~yaml
github:
  development:
    clientId: example-client-id
    clientSecret:
      $env: GITHUB_CLIENT_SECRET
~~~

Include hữu ích khi muốn tách phần cấu hình nhạy cảm hoặc cấu hình dài ra khỏi file nền. Tuy nhiên, việc tách file không tự làm cho dữ liệu trở nên bí mật: file được include vẫn phải được lưu trữ, phân quyền và mount đúng cách.

### 7.4. So sánh các cơ chế

| Cơ chế | Dùng khi | Đơn vị được đưa vào |
| --- | --- | --- |
| `${VAR}` | Thay một phần của chuỗi, ví dụ host trong URL | Nội dung chuỗi |
| `$env: VAR` | Đọc toàn bộ một giá trị từ environment variable | Chuỗi từ biến |
| `$file: path` | Đọc secret hoặc nội dung văn bản được mount thành file | Toàn bộ nội dung file |
| `$include: path` | Tách một object hoặc một phần cấu hình thành file riêng | Cấu hình JSON/YAML đã parse |
| `APP_CONFIG_key_path` | Ghi đè trực tiếp một key sau khi các file đã được nạp | Một giá trị cấu hình theo đường dẫn |

Các include được nạp lúc khởi động. Thay đổi file hoặc environment variable sau khi process đã chạy không tự cập nhật giá trị mà plugin đang sử dụng.

## 8. Bí mật và phạm vi hiển thị frontend

### 8.1. Không commit secret vào cấu hình

Không ghi client secret, private key, token CI/CD, mật khẩu database hoặc credential Kubernetes trực tiếp vào `app-config.yaml` được commit. Có thể sử dụng:

- Secret manager như Vault hoặc dịch vụ secrets của nền tảng triển khai.
- Biến môi trường được inject khi chạy backend.
- File secret được mount với quyền truy cập tối thiểu và tham chiếu qua `$file`.
- File local chỉ dùng cho phát triển, được Git ignore và không đưa vào image/artifact.

Không log object cấu hình đầy đủ để debug, vì cấu hình có thể chứa token hoặc private key. Khi cần điều tra, chỉ log tên đường dẫn và trạng thái đã nạp, không log giá trị bí mật.

### 8.2. Cấu hình frontend và backend

Cấu hình Backstage có thể được dùng chung giữa frontend và backend, nhưng **không có nghĩa mọi giá trị đều được gửi xuống trình duyệt**. Theo mặc định, cấu hình chỉ có visibility `backend`. Schema có thể đánh dấu:

- `frontend`: giá trị có thể được cung cấp cho frontend và backend.
- `backend`: chỉ backend được đọc; đây là mặc định.
- `secret`: chỉ backend và được xử lý thận trọng hơn ở một số ngữ cảnh, chẳng hạn loại trừ khỏi log.

Ví dụ schema TypeScript của một plugin nội bộ:

~~~ts
export interface Config {
  integrations: {
    internalApi: {
      baseUrl: string;
      /**
       * Credential chỉ được dùng ở backend.
       * @visibility secret
       */
      token: string;
    };
  };
}
~~~

Chỉ đánh dấu `frontend` cho những giá trị mà trình duyệt thật sự cần, chẳng hạn URL gốc của ứng dụng hoặc cấu hình hiển thị công khai. Không bao giờ đưa token tích hợp, private key hoặc thông tin xác thực hệ thống DevOps xuống frontend.

Với ứng dụng có public entry point, `app.publicConfig` có thể giới hạn những khóa frontend-visible được inject cho người chưa có session đăng nhập. Cơ chế allowlist này có điều kiện áp dụng theo cách build/serve (tài liệu hiện hành ghi nhận hỗ trợ default Rspack build); nó không thay thế visibility schema, xác thực hoặc phân quyền ở backend.

## 9. Định nghĩa schema và đọc cấu hình trong plugin

### 9.1. Schema đến từ các package

Mỗi plugin/package có thể đóng góp một phần JSON Schema vào schema tổng hợp của ứng dụng. Schema xác định kiểu, khóa bắt buộc, cấu trúc hợp lệ và visibility. Package có thể khai báo schema trong trường `configSchema` của `package.json`, trỏ tới file JSON hoặc file TypeScript `config.d.ts`.

Ví dụ:

~~~json
{
  "configSchema": "config.d.ts",
  "files": [
    "dist",
    "config.d.ts"
  ]
}
~~~

Một schema tốt giúp người cài plugin biết phải cấu hình gì, ngăn khóa sai chính tả và bảo vệ credential khỏi frontend. Hãy dùng quy ước `camelCase` cho key, giữ cấu trúc lồng nhau rõ ràng và ưu tiên object thay cho array khi người vận hành cần override từng mục.

### 9.2. Đọc cấu hình trong backend plugin

Trong backend system mới, plugin nhận config qua service `coreServices.rootConfig`:

~~~ts
import {
  createBackendPlugin,
  coreServices,
} from '@backstage/backend-plugin-api';

export const internalApiPlugin = createBackendPlugin({
  pluginId: 'internal-api',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ config, logger }) {
        const baseUrl = config.getString(
          'integrations.internalApi.baseUrl',
        );
        const timeoutMs =
          config.getOptionalNumber(
            'integrations.internalApi.timeoutMs',
          ) ?? 5000;

        logger.info('Internal API configuration loaded');
        // Khởi tạo client bằng baseUrl và timeoutMs.
        // Không log token hoặc toàn bộ config.
      },
    });
  },
});
~~~

Config API dùng đường dẫn phân cách bằng dấu chấm. `getString`, `getNumber`, `getBoolean` là các getter bắt buộc: nếu key không tồn tại hoặc kiểu dữ liệu không đúng, lời gọi sẽ báo lỗi. Các getter `getOptionalString`, `getOptionalNumber` và tương tự trả về `undefined` khi key không tồn tại, nhưng vẫn kiểm tra kiểu nếu có giá trị. Dùng `??` để áp dụng default cho cấu hình tùy chọn.

Ví dụ:

~~~ts
const timeoutMs =
  config.getOptionalNumber('integrations.internalApi.timeoutMs') ?? 5000;
~~~

Không nên dùng getter tùy chọn cho một giá trị mà plugin không thể hoạt động nếu thiếu, ví dụ URL endpoint bắt buộc. Với cấu hình bắt buộc, fail fast lúc khởi động giúp phát hiện sai lệch sớm thay vì để request đầu tiên mới thất bại.

## 10. Kiểm tra cấu hình trước khi chạy và trước khi deploy

### 10.1. Sinh tài liệu cấu hình

~~~bash
yarn backstage-cli config:docs
~~~

Dùng kết quả để kiểm tra khóa có tồn tại, kiểu dữ liệu, yêu cầu bắt buộc và visibility của từng phần cấu hình.

### 10.2. Kiểm tra schema và cấu trúc

~~~bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

`config:check` kiểm tra cấu hình với schema tổng hợp của ứng dụng. `--strict` yêu cầu cấu trúc phù hợp với schema. Trong CI không có secret production, có thể kết hợp `--lax` để cho phép các biến môi trường chưa được phân giải:

~~~bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

Khi đã truyền `--config`, hãy liệt kê đầy đủ các file cần kiểm tra, bao gồm file nền và các file môi trường. Việc kiểm tra một file riêng lẻ không chứng minh chuỗi cấu hình deploy thực tế hợp lệ.

### 10.3. Kiểm tra cấu hình frontend

~~~bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

Lệnh này giúp xem phần cấu hình được phép xuất hiện ở frontend. Hãy kiểm tra để chắc rằng token, private key, mật khẩu hoặc thông tin kết nối nội bộ không bị đánh dấu `frontend`. Không đưa đầu ra có thể chứa dữ liệu nhạy cảm vào log CI công khai.

### 10.4. Quy trình kiểm tra trong CI/CD

Một pipeline có thể thực hiện theo thứ tự:

1. Cài dependency theo lockfile.
2. Kiểm tra schema cấu hình bằng `config:check`.
3. Kiểm tra TypeScript và lint cho plugin/module.
4. Chạy test.
5. Build backend và image.
6. Deploy với đúng bộ file cấu hình và secret của môi trường đích.
7. Kiểm tra health/readiness và xác nhận các tích hợp thiết yếu hoạt động.

Kiểm tra schema giúp phát hiện cấu hình sai trước khi deploy, nhưng không thay thế kiểm thử kết nối tới Git provider, database, identity provider hoặc CI/CD. Một cấu hình đúng schema vẫn có thể trỏ tới host không truy cập được hoặc credential đã hết hạn.

## 11. Tình huống thực tế: DEVOPS_BACKSTAGE trên local, staging và production

Giả sử portal cần:

- Frontend URL khác nhau giữa local, staging và production.
- Backend URL đúng với domain của từng môi trường.
- Catalog dùng danh sách entity source khác nhau.
- Kết nối GitHub và CI/CD sử dụng credential riêng.
- TechDocs được xuất bản tới nơi lưu trữ phù hợp với môi trường.

Một cách tổ chức repository:

~~~text
backstage/
├── app-config.yaml
├── app-config.staging.yaml
├── app-config.production.yaml
├── app-config.local.yaml
├── app-config.staging.local.yaml
├── app-config.production.local.yaml
├── packages/
│   └── backend/
└── plugins/
~~~

File nền giữ những giá trị dùng chung:

~~~yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007

catalog:
  rules:
    - allow: [Component, API, System, Domain]
~~~

File production chỉ khai báo các khác biệt:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com

catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/entities.yaml
~~~

Credential được inject từ secret manager thành environment variables hoặc file mount, không commit vào hai tệp trên. Khi deploy, pipeline đặt `BACKSTAGE_ENV=production` và cung cấp secret theo đúng tên biến đã khai báo trong config. Nếu dùng cờ `--config`, pipeline phải chỉ định rõ cả file nền và file production.

Trước khi phát hành, kiểm tra:

- `app.baseUrl` và `backend.baseUrl` có đúng domain production.
- Danh sách `catalog.locations` là đầy đủ vì array production thay cả mảng nền.
- `integrations` có credential hợp lệ, được lấy từ secret manager.
- Cấu hình TechDocs trỏ tới publisher/storage đã chuẩn bị.
- Các giá trị nhạy cảm giữ visibility backend/secret.
- `config:check` được chạy với đầy đủ file môi trường.

## 12. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Cấu hình local không được nạp | Chạy với `--config` nên bộ mặc định bị bỏ qua | Liệt kê tệp nền và local cần dùng trong các cờ |
| Giá trị production vẫn là local | File local được nạp sau file môi trường | Kiểm tra `app-config.local.yaml` và `app-config.production.local.yaml` |
| Một số Catalog location biến mất | Array ở lớp ưu tiên cao đã thay toàn bộ array nền | Khai báo đầy đủ danh sách trong lớp ghi đè |
| Key không nhận giá trị environment | Sai tên biến, sai chữ hoa/chữ thường hoặc sai cách ánh xạ key | Kiểm tra tiền tố `APP_CONFIG_`, dấu gạch dưới và kiểu JSON |
| String `false` bị đọc thành boolean | Environment value là JSON boolean thay vì JSON string | Bao giá trị trong dấu nháy kép JSON |
| Config API báo thiếu key | Key không có trong hợp nhất cuối cùng hoặc bị lớp cao hơn đặt `null` | Kiểm tra mọi lớp cấu hình và getter bắt buộc/tùy chọn |
| Config API báo sai kiểu | YAML hoặc biến môi trường cung cấp kiểu không đúng schema | Sửa kiểu dữ liệu, không dựa vào ép kiểu tự động |
| Thay đổi secret không có hiệu lực | Process đã khởi động trước khi secret được cập nhật | Cập nhật nguồn secret và khởi động lại backend theo quy trình deploy |
| Config check báo khóa không nhận diện | Plugin chưa cài schema, sai tên key hoặc dùng schema phiên bản khác | Chạy `config:docs`, kiểm tra package và `configSchema` |
| Bí mật xuất hiện ở frontend | Schema đánh dấu sai visibility hoặc in cấu hình ra log/bundle | Đặt backend/secret, kiểm tra `config:print --frontend` và log |

Khi điều tra, hãy xem **toàn bộ chuỗi nguồn được nạp**, không chỉ mở một file rồi kết luận. Đặc biệt kiểm tra xem process có dùng `--config` không, `BACKSTAGE_ENV` đang mang giá trị gì và có biến `APP_CONFIG_*` nào đang ghi đè hay không.

## 13. Nguyên tắc thiết kế cấu hình dễ bảo trì

1. **Giữ cấu hình nền nhỏ và ổn định:** chỉ đặt giá trị thực sự cần thay đổi giữa các lần triển khai vào static config.
2. **Dùng file môi trường cho khác biệt có cấu trúc:** tránh tạo một danh sách dài biến môi trường khó kiểm tra.
3. **Hiểu rõ array replacement:** nếu cần giữ các phần tử cũ, khai báo lại danh sách hoàn chỉnh hoặc thiết kế schema dạng object khi phù hợp.
4. **Không lạm dụng top-level key:** đặt cấu hình plugin trong namespace có ý nghĩa, theo quy ước hiện có.
5. **Định nghĩa schema:** mô tả kiểu, bắt buộc/tùy chọn và visibility để người dùng plugin có thể cấu hình đúng.
6. **Tách secret khỏi Git:** inject qua secret manager, biến môi trường hoặc file được mount có kiểm soát.
7. **Fail fast cho cấu hình bắt buộc:** dùng getter bắt buộc và kiểm tra schema trong CI.
8. **Ghi rõ chuỗi nạp khi deploy:** pipeline cần thể hiện rõ file nào được dùng và theo thứ tự nào.
9. **Restart khi đổi static config:** các giá trị và include được nạp lúc startup; không giả định process tự reload.
10. **Giữ cấu hình theo phiên bản:** kiểm tra thay đổi của Backstage và plugin khi nâng cấp, đặc biệt với schema và config loader.

## 14. Bài thực hành định hướng

Hãy cấu hình một portal DEVOPS_BACKSTAGE có hai môi trường `staging` và `production`:

1. Tạo `app-config.yaml` chứa URL local, cấu hình CORS, một nhóm Catalog rule và hai Catalog location.
2. Tạo `app-config.staging.yaml` đổi frontend/backend URL, đồng thời thêm một location staging.
3. Tạo `app-config.production.yaml` đổi URL production và định nghĩa một danh sách Catalog location đầy đủ.
4. Thiết lập `BACKSTAGE_ENV=staging,production` trên phiên bản config loader hỗ trợ xếp chồng nhiều môi trường; dự đoán file nào có quyền ưu tiên cao nhất.
5. Thêm một biến `APP_CONFIG_app_baseUrl` và giải thích vì sao nó thắng giá trị trong các file.
6. Thử thay một thuộc tính con của object và một array để quan sát hai quy tắc hợp nhất khác nhau.
7. Thử đặt một key ở file ưu tiên cao hơn thành `null`, sau đó đọc bằng getter bắt buộc và getter tùy chọn để phân tích kết quả.
8. Đưa token tích hợp Git vào secret manager, inject vào môi trường chạy và đảm bảo schema không cho frontend nhìn thấy.
9. Chạy `config:docs`, `config:check --strict` và `config:print --frontend`; lưu lại các phát hiện mà không công bố giá trị secret.

**Kết quả mong đợi:** người học có thể dự đoán giá trị cuối cùng của một key từ nhiều nguồn, giải thích vì sao object được deep merge nhưng array bị thay thế, chọn đúng cơ chế đưa biến/secret vào cấu hình và xác minh cấu hình Backstage trước khi triển khai.

## Tài liệu tham khảo

- [Backstage – Static Configuration](https://backstage.io/docs/conf/)
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage – Reading Configuration](https://backstage.io/docs/conf/reading/)
- [Backstage – Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/)
- [Backstage – Setting up CI and configuration validation](https://backstage.io/docs/getting-started/ci/)
- [Backstage v1.53.0 – comma-separated BACKSTAGE_ENV support](https://backstage.io/docs/releases/v1.53.0-changelog/)
