# Phân biệt builder, generator và publisher

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. TechDocs biến tài liệu Markdown được quản lý cùng mã nguồn thành website tài liệu có thể khám phá từ trang entity trong Catalog.

Khi cấu hình TechDocs, ba thành phần thường bị nhầm lẫn là **builder**, **generator** và **publisher**. Chúng đảm nhiệm ba quyết định khác nhau:

- **Builder:** quyết định ai chịu trách nhiệm điều phối việc build tài liệu: TechDocs backend hay một quy trình bên ngoài như CI/CD.
- **Generator:** chọn engine và môi trường thực thi để chuyển source documentation thành site tĩnh.
- **Publisher:** chọn nơi lưu trữ site đã được generate để TechDocs backend có thể phục vụ cho người đọc.

Nếu nhầm ba thành phần, có thể cấu hình đúng MkDocs nhưng không có pipeline build, build thành công nhưng publish sai storage, hoặc backend tìm kiếm site ở nơi chưa từng được upload.

Sau bài học, người học có thể phân biệt ba trách nhiệm, hiểu luồng Basic/local và Recommended/external, cấu hình engine/runtime/storage, thiết kế pipeline generate/publish và chẩn đoán lỗi theo đúng giai đoạn Prepare, Generate, Publish, Read.

## 2. Ba thành phần trả lời ba câu hỏi

| Thành phần | Câu hỏi cần trả lời | Cấu hình chính | Ví dụ |
| --- | --- | --- | --- |
| **Builder** | Ai điều phối build và publish? | `techdocs.builder` | `local`, `external` |
| **Generator** | Dùng engine nào và chạy ở đâu? | `techdocs.generator` | MkDocs, Zensical; Docker hoặc local runtime |
| **Publisher** | Site đã build được lưu ở đâu? | `techdocs.publisher` | Local filesystem, GCS, S3, Azure Blob Storage |

Hãy hình dung một tài liệu nguồn gồm `mkdocs.yml` và thư mục `docs/`. Builder quyết định backend hay CI/CD khởi chạy quy trình. Generator đọc Markdown, áp dụng theme/plugin và tạo HTML, CSS, JavaScript cùng tài nguyên tĩnh. Publisher đưa các file kết quả vào storage theo định danh entity mà TechDocs sử dụng.

~~~mermaid
flowchart LR
  Source["Source docs<br/>mkdocs.yml + docs/"]
  Builder["Builder<br/>orchestrate"]
  Generator["Generator<br/>engine + runtime"]
  Site["Generated static site"]
  Publisher["Publisher<br/>storage adapter"]
  Storage["Storage<br/>local / GCS / S3 / Azure"]
  Reader["TechDocs reader"]
  Source --> Builder --> Generator --> Site --> Publisher --> Storage --> Reader
~~~

Builder, generator và publisher phối hợp với nhau nhưng không thay thế nhau. Đổi builder từ `local` sang `external` không tự đổi MkDocs thành engine khác; đổi `generator.runIn` từ Docker sang local cũng không chuyển việc build từ backend sang CI/CD; đổi publisher chỉ đổi đích lưu site, không tạo ra site nếu chưa có generator chạy.

## 3. Builder: nơi điều phối quá trình build

Builder được cấu hình bằng `techdocs.builder` trong `app-config.yaml`. Với chiến lược mặc định, có hai giá trị chính:

- `local`: TechDocs backend chịu trách nhiệm chuẩn bị source, gọi generator, publish site và phục vụ kết quả.
- `external`: TechDocs backend giả định site đã được build và publish bởi một quy trình khác; backend chỉ đọc các file tĩnh từ publisher.

### 3.1. Local builder — Basic setup

~~~yaml
techdocs:
  builder: 'local'
~~~

Khi người dùng mở trang TechDocs của entity, backend có thể thực hiện các bước:

1. Đọc `backstage.io/techdocs-ref` để xác định source documentation.
2. Chuẩn bị source từ repository hoặc location.
3. Gọi generator để tạo site.
4. Gọi publisher để lưu kết quả.
5. Đọc site từ storage và trả nội dung cho TechDocs frontend.

Mô hình này tiện để khởi động nhanh vì không cần tạo pipeline riêng cho mỗi repository. Đổi lại, backend phải thực hiện công việc build và cần tài nguyên CPU, memory, filesystem, quyền đọc source và quyền ghi storage.

### 3.2. External builder — Recommended setup

~~~yaml
techdocs:
  builder: 'external'
~~~

Trong mô hình này, mỗi repository hoặc pipeline được giao trách nhiệm:

1. Checkout source documentation.
2. Chạy TechDocs generator/CLI.
3. Publish site vào storage mà TechDocs backend sử dụng.

TechDocs backend không cố generate và publish site khi người dùng mở trang. Nó đọc site tĩnh đã có trong publisher. Vì vậy, pipeline phải chạy thành công trước khi người dùng có thể xem phiên bản tài liệu mới.

Đây là mô hình được khuyến nghị cho production trong tài liệu TechDocs vì công việc build được phân tán vào CI/CD, có thể kiểm soát dependency và quyền theo repository, đồng thời giảm tải build cho Backstage backend.

### 3.3. So sánh local và external

| Tiêu chí | `builder: local` | `builder: external` |
| --- | --- | --- |
| Nơi điều phối build | TechDocs backend | CI/CD hoặc quy trình ngoài Backstage |
| Thời điểm | Khi backend xử lý yêu cầu/luồng cập nhật theo chiến lược mặc định | Theo trigger của pipeline |
| Source checkout | Backend thực hiện Prepare | CI runner checkout |
| Generate | Backend gọi generator | CI runner gọi CLI/engine |
| Publish | Backend gọi publisher | Pipeline gọi CLI/publisher |
| Trải nghiệm đọc | Backend build rồi phục vụ site | Backend đọc site đã publish |
| Phù hợp | Local development, thử nghiệm, quy mô nhỏ | Production, nhiều repository, pipeline chuẩn hóa |
| Trách nhiệm owner | Duy trì source và cấu hình TechDocs | Duy trì source cùng pipeline build/publish |

### 3.4. Không nhầm builder với generator runtime

Hai cấu hình sau kiểm soát hai khía cạnh khác nhau:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
~~~

- `builder: local`: TechDocs backend điều phối build.
- `generator.runIn: docker`: generator được chạy trong Docker container.

Nếu đổi `runIn` thành `local`, backend vẫn là builder; chỉ thay đổi cách chạy engine. MkDocs và các dependency cần thiết phải được cài trong môi trường backend.

## 4. Generator: engine và môi trường tạo site

Generator chịu trách nhiệm chuyển tài liệu nguồn thành site tĩnh. Nó xử lý Markdown, navigation, theme, plugin, hình ảnh, sơ đồ và các extension được cấu hình.

### 4.1. Documentation engine

Engine quyết định công cụ tạo site. TechDocs mặc định sử dụng **MkDocs**. Có thể mở rộng engine thông qua module tương ứng, ví dụ **Zensical** trong các phiên bản TechDocs hỗ trợ.

~~~yaml
techdocs:
  generator:
    defaultEngine: 'mkdocs'
~~~

Nếu tổ chức cài và đăng ký Zensical engine module, có thể đặt engine mặc định:

~~~yaml
techdocs:
  generator:
    defaultEngine: 'zensical'
~~~

Entity cũng có thể chọn engine qua annotation `backstage.io/techdocs-engine` nếu engine đó đã được đăng ký trong backend:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-engine: zensical
~~~

Annotation chỉ chọn engine; nó không tự cài engine package, Docker image hoặc dependency. Backend/CI runner phải có generator tương ứng.

### 4.2. Runtime: Docker hoặc local

`techdocs.generator.runIn` quyết định generator chạy trong Docker hay trực tiếp trên môi trường hiện tại:

| Giá trị | Hành vi | Điều kiện |
| --- | --- | --- |
| `docker` | Chạy TechDocs generator trong container | Runtime có Docker daemon và quyền tạo container |
| `local` | Chạy MkDocs trên môi trường hiện tại | Python, MkDocs, `mkdocs-techdocs-core` và plugin/dependency đã cài tương thích |

Ví dụ Docker:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
    dockerImage: 'spotify/techdocs'
~~~

`dockerImage` cho phép chỉ định image generator tùy chỉnh. Tùy chọn này áp dụng cho MkDocs engine khi `runIn` là `docker`; engine khác có thể có cấu hình image riêng.

Ví dụ chạy MkDocs trực tiếp:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'local'
~~~

Khi chọn local runtime, cần cài dependency đúng phiên bản vào môi trường backend. Ví dụ với Python environment:

~~~sh
python -m pip install mkdocs-techdocs-core
~~~

Có thể cần thêm Graphviz, PlantUML hoặc package khác nếu tài liệu sử dụng plugin tương ứng. Dependency phải được khóa phiên bản và cài trong image/runtime dùng để chạy TechDocs.

### 4.3. Docker-in-Docker

Nếu Backstage backend chạy trong Docker và generator dùng Docker, container backend cần truy cập Docker daemon để khởi chạy container TechDocs. Đây là tình huống thường được gọi là Docker-in-Docker hoặc Docker socket passthrough, tùy cách triển khai.

Các lựa chọn:

- Giữ `runIn: docker` và cấu hình quyền/runtime Docker phù hợp.
- Dùng `runIn: local` và cài đầy đủ generator dependency trong image Backstage.
- Chuyển sang `builder: external` để CI runner chịu trách nhiệm generate.

Không mount Docker socket với quyền rộng chỉ để làm TechDocs chạy mà chưa đánh giá ranh giới bảo mật. Quyền truy cập Docker daemon có thể tương đương quyền kiểm soát host trong nhiều môi trường.

### 4.4. Engine và runtime là hai lớp khác nhau

| Engine | Runtime | Ý nghĩa |
| --- | --- | --- |
| MkDocs | Docker | MkDocs chạy trong techdocs-container hoặc image tùy chỉnh |
| MkDocs | Local | MkDocs chạy trực tiếp trên backend/CI runner |
| Zensical | Runtime do module Zensical hỗ trợ | Cấu hình theo module/engine; không suy ra mọi tùy chọn MkDocs áp dụng tương tự |

Không nhầm `defaultEngine` với `runIn`: một trường chọn công cụ generate; trường còn lại chọn nơi thực thi generator.

## 5. Publisher: nơi lưu site đã generate

Publisher là lớp lưu trữ và truy xuất site tĩnh. Nó không parse Markdown và không tạo HTML; publisher nhận thư mục kết quả từ generator rồi lưu theo định danh entity.

Các publisher phổ biến:

| Publisher type | Nơi lưu | Phù hợp |
| --- | --- | --- |
| `local` | Filesystem của TechDocs backend | Development hoặc một instance đơn giản |
| `googleGcs` | Google Cloud Storage bucket | Production trên GCP hoặc hạ tầng dùng GCS |
| `awsS3` | Amazon S3 bucket | Production trên AWS |
| `azureBlobStorage` | Azure Blob Storage container | Production trên Azure |

### 5.1. Local publisher

~~~yaml
techdocs:
  publisher:
    type: 'local'
    local:
      publishDirectory: '/var/lib/backstage/techdocs'
~~~

Local publisher lưu site trên filesystem của backend. Đây là lựa chọn đơn giản cho local development hoặc môi trường một instance. Với nhiều replica, filesystem cục bộ của mỗi pod/container có thể không đồng bộ; site được publish ở instance này có thể không có ở instance khác.

Nếu dùng local publisher trong production, cần quản lý persistent volume, quyền đọc/ghi, backup và tính nhất quán giữa các backend replica. Trong kiến trúc nhiều instance, external object storage thường phù hợp hơn.

### 5.2. Google Cloud Storage

~~~yaml
techdocs:
  publisher:
    type: 'googleGcs'
    googleGcs:
      bucketName: backstage-techdocs
~~~

Backend cần quyền đọc site đã publish; builder/pipeline cần quyền ghi. Cấp IAM theo nguyên tắc least privilege và dùng workload identity/service account phù hợp thay vì commit service account key vào repository.

### 5.3. AWS S3

~~~yaml
techdocs:
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

Pipeline dùng external builder cần quyền upload object vào bucket/prefix được phép. TechDocs backend cần quyền đọc object và metadata cần thiết. Có thể dùng IAM role/workload identity; tránh chia sẻ access key tĩnh trong template hoặc source repository.

### 5.4. Azure Blob Storage

~~~yaml
techdocs:
  publisher:
    type: 'azureBlobStorage'
    azureBlobStorage:
      containerName: backstage-techdocs
~~~

Chi tiết cấu hình authentication, account và endpoint phụ thuộc publisher/version. Cấp quyền đọc cho TechDocs backend và quyền ghi cho CI publisher theo phạm vi container phù hợp.

### 5.5. Publisher là contract chung giữa builder và reader

Trong local builder, backend vừa publish vừa đọc site qua publisher đã cấu hình. Trong external builder, pipeline publish và backend đọc cùng một storage. Vì vậy, hai bên phải thống nhất publisher type, bucket/container hoặc filesystem path, entity reference dùng làm storage key, quyền đọc/ghi, region/endpoint và quy tắc retention/cleanup.

Nếu CI publish vào bucket A nhưng backend đọc bucket B, pipeline có thể thành công mà trang TechDocs vẫn báo không tìm thấy site.

## 6. Cấu hình tổng hợp: Basic và Recommended

### 6.1. Basic setup cho development

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

Luồng:

1. Developer mở Docs tab trên entity.
2. TechDocs backend đọc source qua `techdocs-ref`.
3. Builder local yêu cầu generator chạy MkDocs trong Docker.
4. Generator tạo site.
5. Publisher local lưu site vào filesystem backend.
6. Backend trả site cho TechDocs reader.

Ưu điểm là ít thành phần cần thiết lập. Hạn chế là backend gánh công việc build và local storage không tự chia sẻ giữa nhiều instance.

### 6.2. Recommended setup cho production

Backend:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

CI/CD:

~~~sh
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name backstage-techdocs \
  --entity commerce/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
~~~

Trong ví dụ, CI runner đã checkout repository vào thư mục hiện tại và cài `@techdocs/cli`, MkDocs cùng `mkdocs-techdocs-core`. Pipeline cũng phải cấp credential AWS an toàn. Giá trị `--entity` có thứ tự `namespace/kind/name`; cần dùng đúng entity reference mà Catalog đã đăng ký.

Luồng:

1. Commit thay đổi docs hoặc `mkdocs.yml` kích hoạt pipeline.
2. Runner checkout source.
3. Generator tạo site trong thư mục `site`.
4. Publisher upload site lên S3 theo entity triplet.
5. TechDocs backend với `builder: external` đọc site từ publisher.
6. Developer mở tài liệu đã publish trên entity page.

`--skip-if-unchanged` cho phép CLI bỏ qua upload khi nội dung sinh ra không đổi theo cơ chế hash/etag của CLI. Điều này giúp giảm thời gian và băng thông pipeline.

### 6.3. Vì sao Recommended setup cần CI/CD?

Khi `builder: external`, TechDocs backend không build thay repository. Nếu pipeline không được tạo hoặc không publish, publisher không có phiên bản mới để reader hiển thị.

Mỗi repository cần một quy trình checkout đúng source/branch, cài engine/plugin tương thích, generate site, publish đúng namespace/kind/name và dùng credential có quyền ghi đúng bucket/container. Có thể chỉ kích hoạt pipeline khi docs hoặc cấu hình build thay đổi.

## 7. Vai trò của techdocs-ref trong ba thành phần

`backstage.io/techdocs-ref` là annotation chỉ ra source documentation cho entity. Nó liên quan trực tiếp tới bước **Prepare** khi cần tải source để generate.

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Trong local builder, TechDocs backend dùng reference này để tìm source. Trong external builder, CI pipeline thường checkout source theo repository context của chính nó; backend chủ yếu đọc static site đã publish. Dù vậy, annotation vẫn có ý nghĩa như metadata source và được khuyến nghị giữ trên entity.

Không dùng `techdocs-ref` để chỉ bucket URL hoặc trang HTML đã build. Source reference và storage location là hai khái niệm khác nhau:

| Giá trị | Thuộc giai đoạn | Ví dụ |
| --- | --- | --- |
| `backstage.io/techdocs-ref` | Prepare/source | `dir:.` hoặc SCM URL |
| `techdocs.builder` | Orchestration | `local` hoặc `external` |
| `techdocs.generator` | Generate | MkDocs/Zensical và runtime |
| `techdocs.publisher` | Publish/read | Local, GCS, S3, Azure |

## 8. Quyền truy cập và bảo mật theo từng giai đoạn

Không có một credential duy nhất mặc nhiên cần cho cả luồng. Mỗi runtime có một trách nhiệm:

| Runtime | Tài nguyên cần truy cập | Quyền cần có |
| --- | --- | --- |
| TechDocs backend khi local builder | SCM source, generator runtime, publisher storage | Đọc source; chạy generator; ghi và đọc site |
| CI runner khi external builder | Source repository, generator dependencies, publisher storage | Checkout source; chạy generator; upload site |
| TechDocs backend khi external builder | Publisher storage | Đọc site đã publish |
| Developer | Backstage và hệ thống tài liệu theo chính sách | Đọc entity/site được phép |

Nguyên tắc:

- Không nhúng PAT, cloud access key hoặc private key vào `techdocs-ref`, `mkdocs.yml` hay repository.
- Dùng secret manager, workload identity hoặc service account phù hợp cho CI/backend.
- Tách quyền ghi storage của CI khỏi quyền đọc của TechDocs backend nếu nền tảng hỗ trợ.
- Giới hạn quyền bucket/container theo prefix và môi trường khi có thể.
- Kiểm soát dependency/plugin MkDocs; generator xử lý nội dung từ repository nên cần review plugin và nguồn tài liệu.
- Bảo vệ filesystem của local publisher và tránh mount storage có quyền rộng.
- TechDocs frontend sanitize HTML trước khi hiển thị; không vô hiệu hóa sanitizer để sửa lỗi hiển thị.

Với external builder, bảo mật phụ thuộc cả pipeline lẫn storage. Người có quyền sửa workflow publish có thể thay đổi nội dung site mà developer đọc; cần branch protection, code review và bảo vệ CI secrets.

## 9. Chọn mô hình theo nhu cầu DEVOPS_BACKSTAGE

| Bối cảnh | Builder | Generator | Publisher | Lý do |
| --- | --- | --- | --- | --- |
| Developer thử TechDocs trên máy local | `local` | Docker hoặc local | `local` | Dễ khởi động, ít phụ thuộc hạ tầng |
| Backstage chạy trong Docker nhưng không có Docker daemon bên trong | `local` | `local` | Local hoặc external storage | Tránh Docker-in-Docker; phải cài đủ MkDocs dependency |
| Portal production có nhiều repository | `external` | CI runner dùng engine đã khóa phiên bản | GCS/S3/Azure | Phân tán build, backend chỉ đọc site |
| Tổ chức có nhiều đội dùng plugin MkDocs riêng | `external` | CI image riêng hoặc engine được quản lý | External storage | Mỗi pipeline kiểm soát dependency |
| Một số team chưa có CI pipeline, team khác đã chuẩn hóa | Custom/hybrid build strategy | Local hoặc CI tùy entity | External storage | Chuyển đổi dần, không ép mọi repository cùng mức trưởng thành |

### Hybrid build strategy

TechDocs hỗ trợ khả năng tùy biến build strategy. Một tổ chức có thể build local cho repository mới hoặc team chưa có pipeline, đồng thời build external cho repository production đã chuẩn hóa CI/CD.

Đây không phải một giá trị builder thứ ba có sẵn trong cấu hình mặc định. Cần triển khai custom build strategy theo API TechDocs đang dùng và định nghĩa quy tắc chọn local/external cho từng entity. Chỉ triển khai khi có nhu cầu vận hành rõ ràng và có test cho cả hai luồng.

## 10. Lỗi thường gặp theo từng thành phần

| Triệu chứng | Thành phần cần kiểm tra | Nguyên nhân và hướng xử lý |
| --- | --- | --- |
| Mở Docs nhưng backend không build | Builder | Đang dùng `external` nhưng pipeline chưa generate/publish |
| Backend báo lỗi khi mở Docs | Builder/Prepare | Sai `techdocs-ref`, SCM integration hoặc quyền đọc source |
| Không tìm thấy `mkdocs.yml` | Prepare | Reference trỏ sai thư mục hoặc repo checkout thiếu file |
| Generator không khởi chạy | Generator runtime | Docker daemon không truy cập được hoặc local dependencies thiếu |
| Plugin MkDocs không được nhận diện | Generator engine/environment | Plugin chưa cài trong Docker image hoặc CI environment |
| Build thành công nhưng reader báo không có docs | Publisher | Pipeline publish sai bucket/container/entity triplet hoặc backend đọc storage khác |
| CI publish bị AccessDenied | Publisher credentials | Runner thiếu quyền ghi object hoặc sai region/container |
| Backend không đọc được site | Publisher credentials | Backend thiếu quyền đọc object hoặc cấu hình storage không khớp |
| Docs cũ dù pipeline thành công | Pipeline/publisher/cache | Publish sai entity key, nhánh hoặc pipeline chưa upload nội dung mới |
| Chỉ một backend replica thấy docs | Local publisher | Filesystem không được chia sẻ giữa các replica |
| Build khác nhau giữa local và CI | Generator | Khác phiên bản engine/plugin, dependency hoặc cấu hình |
| Zensical không được chọn | Generator engine registration | Chưa cài/đăng ký module hoặc annotation/default engine sai |

### Quy trình chẩn đoán theo thứ tự

1. **Builder:** xác nhận backend đang dùng `local` hay `external`.
2. **Prepare:** kiểm tra entity reference và source path.
3. **Generator:** xác nhận engine, version, runtime và dependency.
4. **Build output:** kiểm tra thư mục site có HTML và tài nguyên cần thiết.
5. **Publisher:** xác nhận đúng storage type, bucket/container và entity triplet.
6. **Credentials:** kiểm tra quyền đọc/ghi của đúng runtime.
7. **Reader:** kiểm tra TechDocs backend/frontend có đọc được site từ storage.
8. **Cache/refresh:** xác nhận phiên bản mới đã được publish và reader không dùng dữ liệu cũ.

Không xử lý lỗi publisher bằng cách đổi generator, hoặc xử lý lỗi build bằng cách cấp thêm quyền storage khi log cho thấy MkDocs chưa chạy. Xác định đúng giai đoạn thất bại trước khi thay đổi cấu hình.

## 11. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE có 120 Component. Ban đầu các nhóm dùng TechDocs local builder và local publisher. Khi portal triển khai nhiều replica, tài liệu không nhất quán giữa các instance. Tổ chức muốn chuyển dần sang CI/CD build và S3 publisher.

**Yêu cầu:**

1. Giải thích trách nhiệm của builder, generator và publisher trong cấu hình hiện tại.
2. Đề xuất cấu hình Basic để developer vẫn thử tài liệu ở local.
3. Thiết kế cấu hình production với `builder: external` và `publisher.type: awsS3`.
4. Chọn engine và runtime cho CI runner; khóa phiên bản MkDocs/plugin.
5. Viết pipeline gồm checkout, generate và publish bằng TechDocs CLI.
6. Xác định quyền AWS cần cấp cho CI runner và TechDocs backend.
7. Chỉ ra nơi `backstage.io/techdocs-ref` được sử dụng trong hai mô hình.
8. Thiết kế cách chuyển từng repository sang external builder và xác nhận pipeline publish trước khi đổi backend.
9. Tạo test cho lỗi generate, AccessDenied khi publish và sai entity triplet.
10. Đề xuất cách rollback nếu một nhóm chưa sẵn sàng duy trì pipeline.

**Tiêu chí hoàn thành:** Người học giải thích đúng ba trách nhiệm; cấu hình local/external không bị nhầm; CI tạo site và publish đúng entity key; backend đọc đúng storage; credential được giới hạn theo runtime; quá trình chuyển đổi không làm mất tài liệu đã publish.

## 12. Checklist review cấu hình

- [ ] `techdocs.builder` được chọn có chủ đích (`local` hoặc `external`).
- [ ] Team hiểu builder quyết định nơi điều phối build, không chọn engine.
- [ ] `generator.defaultEngine` phù hợp với engine đã cài/đăng ký.
- [ ] `generator.runIn` phù hợp runtime và dependency thực tế.
- [ ] Docker image được khóa phiên bản nếu cần tính tái lập.
- [ ] Local generator có đầy đủ MkDocs/plugin dependency.
- [ ] Publisher type thống nhất giữa builder/pipeline và TechDocs backend.
- [ ] Storage có quyền đọc/ghi đúng cho từng principal.
- [ ] External builder có CI pipeline checkout, generate và publish.
- [ ] `--entity` dùng đúng `namespace/kind/name`.
- [ ] `techdocs-ref` trỏ tới source documentation, không phải site đã build.
- [ ] Local publisher có persistent/shared storage nếu chạy nhiều replica.
- [ ] Có log/metrics để xác định lỗi ở Prepare, Generate, Publish hay Read.
- [ ] Có kiểm soát secret, IAM, SCM permission và dependency.
- [ ] Có kế hoạch migration/rollback cho các repository chưa chuyển đổi.

## 13. Ghi nhớ

**Builder** quyết định ai điều phối việc build: TechDocs backend (`local`) hay CI/CD (`external`). **Generator** quyết định engine và runtime tạo site: ví dụ MkDocs chạy trong Docker hoặc local environment. **Publisher** quyết định nơi lưu site: filesystem, GCS, S3 hoặc Azure Blob Storage. Ba cấu hình phải khớp với nhau: builder phải gọi đúng generator, publisher phải được cả bên ghi và bên đọc truy cập, và entity key phải thống nhất. Khi phân biệt rõ ba trách nhiệm này, DEVOPS_BACKSTAGE có thể bắt đầu đơn giản với local setup rồi chuyển sang CI/CD và external storage mà không nhầm lẫn giữa build, generate và publish.

## Tài liệu tham khảo

- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs Sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — TechDocs Documentation](https://backstage.io/docs/features/techdocs/)
