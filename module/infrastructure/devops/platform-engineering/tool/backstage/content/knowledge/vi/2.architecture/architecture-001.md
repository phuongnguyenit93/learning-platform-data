# Kiến trúc frontend, backend và cơ sở dữ liệu của Backstage

## 1. Mục tiêu và bối cảnh

Backstage là nền tảng mã nguồn mở để xây dựng **cổng thông tin lập trình viên (developer portal)**. Thay vì buộc kỹ sư mở nhiều giao diện để tìm mã nguồn, chủ sở hữu dịch vụ, tài liệu, quy trình tạo dự án và trạng thái vận hành, tổ chức có thể kết hợp các khả năng ấy trong một trải nghiệm tự phục vụ. Với module **DEVOPS_BACKSTAGE**, các thành phần cốt lõi cần hiểu là **Software Catalog**, **metadata sở hữu**, **Software Templates (Scaffolder)** và **TechDocs**; từ nền tảng đó mới phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

Sau bài này, người học có thể:

- Phân biệt **frontend**, **backend** và **cơ sở dữ liệu**; giải thích trách nhiệm của mỗi lớp.
- Trình bày cách **app, frontend plugins, extensions, utility APIs, routes** hợp thành giao diện Backstage.
- Giải thích **backend instance, backend plugins, modules, extension points, core services** và lý do tách phạm vi trách nhiệm giữa plugin.
- Phân biệt dữ liệu nguồn như `catalog-info.yaml` trong Git, dữ liệu đã xử lý trong database và tài liệu TechDocs đã build trong object storage.
- Theo vết yêu cầu từ trình duyệt qua backend đến PostgreSQL và hệ thống ngoài; xác định nơi áp dụng xác thực, phân quyền, cấu hình và quan sát vận hành.

### 1.1. Ba lớp trong một Backstage deployment

```mermaid
flowchart LR
    U["Lập trình viên<br/>Trình duyệt"] -->|"HTTPS"| FE
    subgraph PORTAL["Ứng dụng Backstage"]
        FE["Frontend (React / TypeScript)<br/>App, plugins, extensions, routes"]
        BE["Backend (Node.js / TypeScript)<br/>Plugins, modules, services, HTTP APIs"]
        FE -->|"HTTP(S) /api/*"| BE
    end
    BE -->|"Knex / SQL"| DB[("PostgreSQL<br/>Dữ liệu logic tách theo plugin")]
    BE -->|"API / webhooks / polling"| SCM["GitHub / GitLab<br/>Git và CI/CD"]
    BE -->|"API"| TOOLS["Kubernetes / Cloud<br/>Công cụ DevOps"]
    BE -->|"Đọc tài liệu đã build"| OBJ[("S3 / GCS / Blob Storage<br/>TechDocs artifacts")]
    FE -.->|"Đăng nhập theo cấu hình"| IDP["Identity Provider"]
    BE -.->|"Xác minh danh tính / chính sách"| IDP
```

Đây là **sơ đồ logic**, không bắt buộc mỗi khối chạy trong một máy hoặc container riêng. Một deployment nhỏ thường có một ứng dụng frontend, một backend chứa nhiều plugin và một PostgreSQL. Khi tải tăng hoặc cần cô lập, có thể triển khai **nhiều backend instance**, mỗi instance chứa tập plugin phù hợp. Backstage là lớp tổng hợp và điều phối trải nghiệm; Git, hệ thống CI/CD, cluster Kubernetes hay kho lưu trữ tài liệu vẫn có vòng đời riêng.

| Lớp | Chạy ở đâu | Trách nhiệm chính | Không nên giao cho lớp này |
| --- | --- | --- | --- |
| **Frontend** | Trình duyệt; bundle có thể được phục vụ qua backend/CDN | Hiển thị Catalog, biểu mẫu template, tài liệu; điều hướng, gọi API | Giữ credential hệ thống, truy cập SQL trực tiếp, tự quyết định quyền truy cập dữ liệu nhạy cảm |
| **Backend** | Máy chủ Node.js, có thể là nhiều container/pod | Cung cấp HTTP API, đọc/ghi dữ liệu, tích hợp bên ngoài, xử lý tác vụ và kiểm soát truy cập | Phụ thuộc vào state trong browser để bảo vệ tài nguyên |
| **Database** | SQLite hoặc PostgreSQL và hạ tầng dữ liệu liên quan | Lưu trạng thái bền vững của các plugin, metadata Catalog đã xử lý, tác vụ và các bản ghi nội bộ | Làm nguồn sự thật duy nhất cho mọi cấu hình Git hay thay thế kho artifact TechDocs |

## 2. Frontend: giao diện ghép từ các plugin

### 2.1. App và plugin giao diện

Frontend Backstage được viết bằng **React/TypeScript**. Một Backstage **app** là nơi tổ chức chọn các plugin, cấu hình giao diện, liên kết route, theme và các API dùng chung. Trong cấu trúc dự án thông dụng, mã ứng dụng frontend nằm ở `packages/app`. App kết nối các tính năng; phần lớn chức năng nghiệp vụ được cung cấp bởi **frontend plugin**.

Các plugin có thể đảm nhận trang đầy đủ hoặc một phần của trang:

- **Catalog** trình bày danh sách/thông tin entity như `Component`, `API`, `System`, `Group` và các quan hệ sở hữu.
- **Scaffolder** hiện biểu mẫu tham số, kích hoạt template và theo dõi tiến trình tác vụ.
- **TechDocs** hiển thị tài liệu kỹ thuật gắn với một entity.
- **Kubernetes**, **Search** hoặc plugin tự phát triển bổ sung widget, trang và dữ liệu từ công cụ vận hành.

Với **Frontend System** hiện hành, các khối lắp ghép được gọi là **extensions**. App kết nối các extensions thành **app extension tree**; extension có thể đại diện trang, mục điều hướng, thẻ trên entity page hoặc một API không có giao diện. Plugin có thể xuất nhiều extension để ứng dụng lắp vào vị trí phù hợp. Các ứng dụng dùng frontend system đời trước có cách khai báo routes/plugin khác; khi chỉnh code phải kiểm tra dự án đang sử dụng hệ thống nào thay vì trộn hai cách đăng ký.

### 2.2. Route và Utility API

**Routes** liên kết các trang trong app, đồng thời cho phép plugin tham chiếu route của plugin khác mà không cố định URL bên trong. Chẳng hạn, một widget hiển thị “Xem API liên quan” có thể điều hướng đến trang Catalog bằng route binding thay vì tự nối đường dẫn chuỗi.

**Utility APIs** trừu tượng hóa chức năng frontend như cấu hình, định danh, gọi API backend hoặc hiển thị thông báo. Ví dụ, trang Catalog sử dụng một API client để lấy entities qua HTTP. Việc thay URL backend, bổ sung cách xác thực hoặc tùy biến client được xử lý tại tầng API/config; component không phải tự mở kết nối PostgreSQL.

Luồng hiển thị điển hình:

1. Người dùng truy cập trang Catalog trong frontend.
2. Plugin frontend gọi catalog client/HTTP API theo cấu hình.
3. Catalog backend xử lý xác thực, phân quyền liên quan và truy vấn dữ liệu đã xử lý.
4. Frontend nhận JSON, render danh sách entity và tạo liên kết đến trang chi tiết.

Một số plugin chỉ chạy trong trình duyệt và không cần backend riêng. Với plugin cần dữ liệu bền vững, đồng bộ dữ liệu hay kết nối hệ thống có credential, việc xử lý sẽ nằm ở backend hoặc dịch vụ ngoài.

## 3. Backend: các plugin độc lập, services và modules

### 3.1. Backend instance là đơn vị triển khai

Backstage backend dựa trên **Node.js/TypeScript**. Một **backend instance** là nơi đăng ký plugin, module và service rồi khởi chạy; bản thân instance là bộ lắp ghép chứ không tự tạo tính năng Catalog hay Scaffolder.

Ví dụ minh họa khi dự án đã cài các package tương ứng, trong `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

// Mỗi dòng bổ sung một backend plugin vào cùng instance.
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

Đoạn mã thể hiện cách **lắp backend**, chưa phải cấu hình production hoàn chỉnh. Một ứng dụng thật còn phải đăng ký những plugin/module phụ thuộc cần thiết, giải quyết authentication, permission, integration và cấu hình tương ứng. Khi cần tách tài nguyên hoặc bảo vệ ranh giới, có thể đặt Scaffolder và Catalog ở các backend instance khác nhau; việc tách đòi hỏi cấu hình URL và giao tiếp mạng giữa chúng.

### 3.2. Backend plugin, core services và module

Các đơn vị thường bị nhầm với nhau:

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Backend plugin** | Sở hữu một tính năng server-side và giao diện API của tính năng đó | `catalog`, `scaffolder`, `techdocs` |
| **Core service** | Cung cấp khả năng hạ tầng cho plugin qua dependency injection | Logger, configuration, database, HTTP router, scheduler, cache |
| **Extension point** | Hợp đồng mà plugin công bố để phần mở rộng đăng ký hành vi | Thêm entity provider cho Catalog; thêm custom action cho Scaffolder |
| **Backend module** | Mở rộng một plugin thông qua extension point | Tích hợp nguồn entity từ SCM; bổ sung template action nội bộ |
| **Backend instance** | Ghép và chạy các plugin, module, service | Một process phục vụ `/api/catalog`, `/api/scaffolder`... |

Backend plugin hoạt động với **ranh giới độc lập**: plugin khác không nên gọi trực tiếp vào đối tượng triển khai nội bộ của nó. Khi cần giao tiếp giữa plugin, sử dụng API qua mạng theo hợp đồng được hỗ trợ. Module thì gắn vào **một plugin mục tiêu** qua extension point và được triển khai cùng backend instance với plugin ấy.

Các service được cung cấp bằng **service reference** và dependency injection, tránh mỗi plugin tự cài logging, database connection hay đọc config theo cách khác nhau. Một ví dụ dạng rút gọn về plugin tự xây dựng:

```ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const healthPlugin = createBackendPlugin({
  pluginId: 'portal-health',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ logger, httpRouter }) {
        const router = Router();
        router.get('/health', (_req, res) => {
          res.json({ status: 'ok' });
        });
        httpRouter.use(router);
        logger.info('portal-health plugin initialized');
      },
    });
  },
});
```

Khi plugin này được cài và khởi chạy, HTTP router của plugin được gắn dưới prefix API theo plugin ID (thông thường `/api/portal-health/health`). Đây là ví dụ cơ bản để thấy **registration → dependency injection → HTTP route**. Một endpoint thực tế phải dùng authentication/authorization tương xứng với dữ liệu được phục vụ và thiết kế kiểm tra lỗi, timeout, logging phù hợp.

### 3.3. Backend và hệ thống ngoài

Backstage backend thường thực hiện các hoạt động cần bí mật hoặc nhiều bước: đọc SCM bằng token, tạo repository từ template, gọi API Kubernetes, lấy thông tin CI/CD, hoặc trả nội dung TechDocs từ storage. Thông tin bảo mật cần được cấp cho backend qua secret/env hoặc cơ chế quản lý secret của hạ tầng. Frontend chỉ nhận dữ liệu và các khả năng mà backend chủ động cho phép.

Có thể tích hợp hệ thống ngoài trực tiếp từ frontend ở một số trường hợp được thiết kế rõ ràng, nhưng các vấn đề như **CORS, credentials, phân quyền và audit** khiến backend/proxy trở thành ranh giới phổ biến cho các integration quan trọng.

## 4. Cơ sở dữ liệu: tính bền vững và cách ly theo plugin

### 4.1. Vai trò và công nghệ

Backstage sử dụng lớp database service, thường kết hợp **Knex** để truy vấn và quản lý migration. Các plugin có phạm vi lưu trữ **tách biệt về mặt logic**, để bảng/migration của Catalog không vô tình xung đột với Scaffolder. Nhiều database logic có thể nằm cùng một máy chủ PostgreSQL; không nên suy luận rằng mỗi plugin bắt buộc có máy chủ vật lý riêng.

Hai lựa chọn phổ biến:

- **SQLite**: thuận tiện cho môi trường local, demo và kiểm thử; cấu hình mặc định hoặc in-memory có thể mất dữ liệu khi restart.
- **PostgreSQL**: lựa chọn được Backstage khuyến nghị cho môi trường production, đặc biệt khi yêu cầu dữ liệu bền vững và triển khai nhiều backend instance.

Không phải plugin nào cũng cần database; nhiều plugin chỉ tiêu thụ API của hệ thống ngoài. Cơ sở dữ liệu của Backstage không tự động thay thế Git, Kubernetes API hay object storage.

### 4.2. Phân biệt ba nhóm dữ liệu

| Dữ liệu | Nguồn/địa điểm hợp lý | Ai quản lý thay đổi? |
| --- | --- | --- |
| Định nghĩa entity như `catalog-info.yaml` | Repository Git hoặc nguồn dữ liệu có thẩm quyền | Nhóm sở hữu service, hệ thống SCM hoặc entity provider |
| Entity đã chuẩn hóa, quan hệ sở hữu, trạng thái xử lý Catalog | Database phía Catalog backend | Catalog ingestion/processing; truy cập thông qua Catalog API |
| Trạng thái tác vụ Software Template | Persistence của Scaffolder backend | Scaffolder task runner và backend API |
| Tài liệu Markdown gốc | Repository cùng mã nguồn hoặc tài liệu | Nhóm phát triển |
| HTML/CSS/ảnh TechDocs đã build | Artifact storage như S3, GCS, Azure Blob; local storage cho demo | CI/CD hoặc TechDocs builder/publisher |
| Trạng thái hệ thống Kubernetes, CI/CD, cloud | API và hệ thống nguồn tương ứng | Hệ thống hạ tầng đang vận hành |

Điểm quan trọng: **Software Catalog database là nơi lưu entity đã ingest và xử lý để phục vụ truy vấn**, trong khi file YAML trong Git hoặc entity provider vẫn có thể là nguồn có thẩm quyền. Sửa tay một dòng dữ liệu Catalog trong PostgreSQL không thay thế quy trình cập nhật metadata nguồn; lần đồng bộ sau có thể ghi đè hoặc tạo sự không nhất quán.

### 4.3. Ví dụ cấu hình PostgreSQL

Ví dụ `app-config.yaml` dưới đây chỉ minh họa phần liên hệ giữa app, backend và database; tên miền/port và môi trường triển khai cần thay bằng giá trị phù hợp:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
```

Trong môi trường dùng reverse proxy, `app.baseUrl`/`backend.baseUrl` phải phản ánh URL thực tế mà browser và client dùng; API path và cấu hình proxy phải nhất quán. Giá trị `${POSTGRES_PASSWORD}` là cú pháp tham chiếu biến môi trường của Backstage: không ghi mật khẩu thật vào Git. Với triển khai thực, còn phải xác định database name/SSL nếu cần, quyền của account PostgreSQL, pool, backup, migration và quản lý secret.

Đối với custom plugin, database service được lấy qua `coreServices.database`. Plugin có thể gọi `database.getClient()` để nhận Knex client riêng và áp dụng migration của plugin. Tránh tạo table trong database của plugin khác hoặc truy vấn trực tiếp vào bảng nội bộ của Catalog, vì schema nội bộ có thể thay đổi.

## 5. Luồng dữ liệu thực tế: Software Catalog và metadata sở hữu

Giả sử nhóm `payments` quản lý service `payments-api` và đặt file `catalog-info.yaml` trong repository:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

`spec.owner` thể hiện **quyền sở hữu metadata** dưới dạng tham chiếu entity `Group`; nó không tự động cấp toàn bộ quyền hệ thống hay thay thế cơ chế authorization. Để liên kết hoạt động đầy đủ, entity `Group` (`payments`) và `System` (`checkout`) cũng cần được khai báo/đưa vào Catalog theo cấu hình của tổ chức.

Luồng dữ liệu từ Git đến giao diện:

```mermaid
sequenceDiagram
    participant Git as Git/nguồn metadata
    participant Provider as Entity Provider
    participant Processor as Policies & Processors
    participant DB as Catalog DB
    participant API as Catalog Backend API
    participant UI as Catalog Frontend

    Provider->>Git: Đọc catalog-info.yaml / đồng bộ nguồn
    Git-->>Provider: Entity thô
    Provider->>DB: Ingest entity
    Processor->>DB: Đọc và xử lý dữ liệu thô
    Processor->>DB: Stitch entity, relations và errors
    UI->>API: GET /api/catalog/entities
    API->>DB: Truy vấn entity cuối
    DB-->>API: Metadata / relations
    API-->>UI: JSON entities
```

Trong triển khai thật, ingestion, processing và stitching thường diễn ra **bất đồng bộ/theo lịch**; sơ đồ mô tả thứ tự logic chứ không phải mỗi lần mở trang sẽ chạy toàn bộ pipeline. Catalog hỗ trợ entity providers, policies và processors để thu thập, xác thực, bổ sung quan hệ và hợp nhất dữ liệu. Chỉ sau xử lý, entity cuối cùng mới được phục vụ qua API.

Ví dụ frontend có thể nhận JSON từ endpoint mang tính minh họa:

```http
GET /api/catalog/entities?filter=kind=component
```

Khi nhóm sửa `spec.owner` từ `payments` thành một nhóm khác trong Git, frontend không sửa trực tiếp PostgreSQL. Sau khi Catalog đồng bộ thành công, trang entity mới hiển thị owner tương ứng. **Chậm đồng bộ, lỗi policy/processor hoặc entity tham chiếu chưa tồn tại** là các nguyên nhân thường gặp khi quan hệ sở hữu trên UI chưa đúng.

## 6. Luồng tự phục vụ: Software Templates và TechDocs

### 6.1. Software Templates (Scaffolder)

Một kỹ sư muốn tạo service mới thường đi theo quy trình:

1. Mở template trong frontend Scaffolder, nhập tên service, owner và repository đích.
2. Frontend gửi yêu cầu tạo task đến Scaffolder backend.
3. Backend xác thực/kiểm tra quyền, chạy các **template actions** đã đăng ký và dùng integration credentials thích hợp để tạo mã, commit/push hoặc mở pull request.
4. Scaffolder lưu tiến độ/đầu ra task trong dữ liệu backend; frontend hiển thị log và trạng thái.
5. Nếu template sinh `catalog-info.yaml` và đăng ký nguồn phù hợp, Catalog sau đó ingest entity mới; service xuất hiện trên trang Catalog.

Việc bấm “Create” trên giao diện **không đồng nghĩa** service đã chạy trong Kubernetes. Template chỉ tự động hóa những bước được khai báo (tạo code, đăng ký entity, kích hoạt pipeline, provisioning qua action ...). Muốn triển khai thật phải nối với công cụ CI/CD và cơ chế cấp quyền phù hợp.

### 6.2. TechDocs

TechDocs tách **tài liệu nguồn**, **công đoạn build** và **đường đọc**:

```mermaid
flowchart LR
    MD["Markdown + mkdocs.yml<br/>trong Git"] -->|"CI/CD build<br/>MkDocs / techdocs-cli"| ART["Static site artifacts"]
    ART -->|"Publish"| STORAGE[("Object storage<br/>S3 / GCS / Blob")]
    UI["TechDocs frontend<br/>Reader"] -->|"Entity ref + đường dẫn"| TD["techdocs-backend"]
    TD -->|"Đọc nội dung"| STORAGE
    TD -->|"Trả HTML/CSS/ảnh"| UI
```

Với môi trường production, cách triển khai được khuyến nghị là **build tài liệu trong CI/CD**, xuất bản artifact vào object storage, sau đó để `techdocs-backend` phục vụ nội dung cho frontend. Môi trường local có thể dùng builder và publisher tại máy chạy backend, nhưng lưu trên filesystem của một pod khiến dữ liệu khó chia sẻ khi scale hoặc restart. Trường `backstage.io/techdocs-ref` giúp liên kết entity với vị trí tài liệu nguồn; cách resolve và build phụ thuộc cấu hình TechDocs.

Do đó, PostgreSQL có thể chứa metadata Catalog chỉ đến tài liệu, còn **HTML đã build** lại nằm trong object storage. Thêm trang TechDocs không có nghĩa là đưa toàn bộ Markdown hoặc HTML vào bảng của Catalog.

## 7. Thiết kế plugin: đặt code ở đâu?

Khi tích hợp công cụ DevOps mới, chọn vị trí xử lý theo tính chất công việc:

| Yêu cầu | Vị trí phù hợp | Lý do |
| --- | --- | --- |
| Thêm card “Trạng thái build” lên entity page | Frontend plugin/extension | UI cần render dữ liệu theo entity |
| Lấy trạng thái từ CI/CD bằng access token nội bộ | Backend plugin hoặc service được quản lý | Giữ secret, áp dụng permission, timeout và retry |
| Đăng ký entity từ nguồn SCM tự động | Catalog backend module/entity provider | Dùng extension point ingestion của Catalog |
| Thêm action cấp repository tiêu chuẩn | Scaffolder backend module/custom action | Chạy ở ngữ cảnh backend task, có credential được kiểm soát |
| Lưu cấu hình nghiệp vụ của custom plugin | Database service trong chính plugin | Ranh giới dữ liệu riêng, migration riêng |
| Tạo trang tài liệu kỹ thuật | Markdown + TechDocs pipeline | Documentation-as-code và artifact build |

Một plugin frontend có thể cung cấp giao diện mà không cần database riêng; một backend plugin có thể chỉ gọi API ngoài; module mở rộng plugin hiện có khi có extension point phù hợp. Cân nhắc phạm vi sở hữu trước khi tạo thêm backend hoặc bảng dữ liệu.

## 8. Triển khai và kiểm soát vận hành

### 8.1. Topology từ local đến production

**Local/POC** thường chạy frontend dev server, backend Node.js và SQLite (có thể ở bộ nhớ), cộng với các hệ thống ngoài thử nghiệm. Đây là cách nhanh để phát triển plugin, nhưng dữ liệu in-memory và tài liệu lưu tại pod không đáp ứng yêu cầu bền vững.

**Production** thường triển khai frontend qua backend hoặc lớp phục vụ static assets/reverse proxy, backend trên container/Kubernetes, PostgreSQL được backup, object storage cho TechDocs, và secret manager cho tokens/credentials. Mỗi plugin sử dụng các core services cần thiết; nếu chạy nhiều replicas, tránh phụ thuộc state in-memory của một process cho tác vụ cần chia sẻ.

Đặc điểm vận hành cần kiểm tra:

- **Lưu lượng và tính sẵn sàng:** nhiều replicas backend, health checks, connection pool PostgreSQL, giới hạn tài nguyên và timeout tích hợp.
- **Dữ liệu:** persistence, backup/restore, migration, quyền tài khoản database và giám sát số lượng connection.
- **Đồng bộ Catalog:** nguồn entity providers, lịch refresh, lỗi processing, độ trễ thay đổi metadata và entity relations.
- **TechDocs:** quyền đọc artifact, publisher, cache; tránh lưu artifact chỉ trong filesystem của một pod khi cần scale.
- **Quan sát:** logs có correlation/context, metrics phù hợp và tracing khi có thể; không ghi secrets vào log.

### 8.2. Xác thực, danh tính và quyền truy cập

Cần phân biệt ba tầng:

1. **Authentication:** người dùng đăng nhập thông qua identity provider như OAuth/OIDC theo cấu hình; Backstage xác định danh tính người dùng và liên kết tới thông tin phù hợp.
2. **Authorization:** backend và permission policy quyết định ai được đọc/thực hiện hành động, đặc biệt với Catalog, Scaffolder và custom plugin. Chỉ ẩn nút trên frontend không phải là cơ chế bảo vệ.
3. **Credentials đến hệ thống ngoài:** token SCM, Kubernetes hoặc cloud nên có phạm vi quyền tối thiểu, lưu và sử dụng ở backend/secret store; hành động được audit khi cần.

Không mặc định rằng `spec.owner` trong Catalog là một bảng phân quyền đầy đủ; owner phục vụ quan hệ metadata, còn quyền thực thi phải dựa vào chính sách được triển khai. Đặt TLS/reverse proxy phù hợp, kiểm soát CORS, nguồn đăng nhập, URL callback và cấu hình quyền của từng integration.

## 9. Chẩn đoán lỗi theo đúng lớp

| Triệu chứng | Lớp nên kiểm tra trước | Cách khoanh vùng |
| --- | --- | --- |
| Mở trang thấy 404 hoặc component frontend không render | App, route, frontend plugin | Plugin/extension đã đăng ký chưa? Route có được gắn vào app không? |
| UI tải nhưng gọi `/api/catalog` trả 401/403 | Auth / permissions / backend | Token/danh tính gửi đúng chưa? Backend policy có từ chối không? |
| API trả lỗi 500 hoặc lỗi migration | Backend / database | Log plugin, kết nối PostgreSQL, quyền schema và version migration |
| Entity không xuất hiện sau khi commit metadata | Catalog ingestion/processing | Provider/location có đọc file không? Lỗi validation, permissions SCM, lịch đồng bộ? |
| Owner hoặc relation không đúng | Metadata nguồn và Catalog processing | Kiểm tra `spec.owner`, tham chiếu `Group`, relations và lỗi xử lý |
| Template chạy nhưng repository không được tạo | Scaffolder backend / SCM integration | Task logs, action, quyền token, destination và lỗi API ngoài |
| TechDocs mở entity nhưng báo không tìm thấy tài liệu | TechDocs backend / artifact storage | Annotation, CI build, publisher, quyền đọc object và đường dẫn artifact |
| Plugin CI/CD bị CORS hoặc timeout | Đường frontend–backend–hệ thống ngoài | Client gọi đúng API/proxy chưa, network egress và timeout ra sao? |

Nên bắt đầu ở điểm **phát sinh dữ liệu hoặc hành động** rồi theo tuyến API đến lớp sở hữu. Ví dụ trang Catalog lỗi khi PostgreSQL mất kết nối sẽ không được khắc phục bằng cách đổi React component; ngược lại, endpoint trả đúng JSON nhưng card không hiện thường là vấn đề frontend hoặc route wiring.

## 10. Bài thực hành kiến trúc

**Bối cảnh:** Công ty muốn có trang `payments-api` để biết owner, xem TechDocs, quan sát CI/CD và tạo nhanh service tương tự.

Thiết kế một giải pháp có thể kiểm tra được:

1. Đặt `catalog-info.yaml` và metadata owner trong repository. Khai báo entity `Group` phù hợp và cấu hình Catalog ingestion.
2. Dùng Catalog frontend/backend để hiển thị entity và relations; không tạo một bảng PostgreSQL thủ công chỉ để sao chép các field của YAML.
3. Lưu Markdown cùng repository, build TechDocs trong CI và publish artifact lên object storage; gắn annotation `backstage.io/techdocs-ref`.
4. Tạo frontend card trạng thái CI/CD, gọi qua API/backend integration có token được lưu an toàn và chỉ trả thông tin được phép.
5. Tạo Software Template có tham số owner, repository, ngôn ngữ; Scaffolder backend thực hiện action khởi tạo, sau đó Catalog ingest entity mới.
6. Kiểm tra lỗi của từng lớp: sửa owner trong Git có cập nhật sau đồng bộ không; token CI hết hạn có báo lỗi ở đâu; mất kết nối database ảnh hưởng gì; xoá artifact TechDocs thì UI hiển thị ra sao.

**Tiêu chí hoàn thành:** người học chỉ rõ dữ liệu nào đến từ Git, dữ liệu nào được Backstage persist, thành phần nào thực hiện từng API call, nơi lưu secret và các bước phân quyền. Nếu thay đổi một plugin frontend mà không thể giải thích backend/database đi kèm, cần xem lại sơ đồ trách nhiệm trước khi triển khai.

## 11. Những nguyên tắc cần giữ

- **Frontend** phối hợp trải nghiệm và gọi API; **backend** xử lý logic có quyền hạn, integration và tác vụ; **database** giữ trạng thái phục vụ các plugin.
- **Plugin** là đơn vị đóng gói tính năng. Core services tái sử dụng hạ tầng; backend module mở rộng plugin qua extension point; backend instance là đơn vị triển khai.
- **Catalog metadata nguồn** thường đến từ Git/provider; entity đã xử lý được lưu và phục vụ qua Catalog API. Owner metadata khác với quyền thực thi.
- **Scaffolder** tạo tài nguyên theo actions đã khai báo. **TechDocs** đọc nội dung build, thường qua object storage trong production.
- **PostgreSQL và secret management** là những thành phần quan trọng khi triển khai portal an toàn, bền vững, nhiều replicas. Theo dõi cả pipeline đồng bộ metadata và hệ thống ngoài, không chỉ trạng thái frontend.

## Tài liệu tham khảo

- [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/): các lớp frontend/backend/database, plugin, core services và database isolation.
- [Backstage — Frontend System Architecture](https://backstage.io/docs/frontend-system/architecture/index/): app, extensions, plugins, Utility APIs và routes.
- [Backstage — Backend Instances](https://backstage.io/docs/backend-system/architecture/backends/) và [Backend Services](https://backstage.io/docs/backend-system/architecture/services/): cách lắp backend instance và dependency injection.
- [Backstage — Database](https://backstage.io/docs/getting-started/config/database/): cấu hình PostgreSQL cho Backstage.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing và stitching trong Catalog.
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): build, publish, lưu và phục vụ tài liệu.
