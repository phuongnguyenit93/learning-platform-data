# Quản lý orphaned entity và chính sách khi nguồn bị loại bỏ

## 1. Vì sao entity có thể trở thành orphan?

Trong module **DEVOPS_BACKSTAGE**, Software Catalog tập hợp metadata về Component, API, System, Resource, User và Group từ nhiều nguồn như Git repository, GitHub discovery, LDAP hoặc hệ thống nội bộ. Các nguồn này liên tục thay đổi: repository có thể bị xóa, file `catalog-info.yaml` có thể được di chuyển, location có thể bị unregister, provider có thể bị gỡ khỏi backend hoặc một entity con không còn được nguồn cha phát ra.

Catalog cần xử lý những thay đổi đó để tránh giữ lại entity đã mất nguồn gốc. Một entity còn tồn tại trong database nhưng không còn được nguồn nào quản lý hoặc tham chiếu theo luồng ingestion có thể trở thành **orphaned entity**. Nếu không có chính sách phù hợp, portal có thể hiển thị dịch vụ đã ngừng tồn tại; ngược lại, xóa quá sớm có thể làm mất metadata mà một nguồn khác vẫn cần.

Trong bài này, chúng ta sẽ tìm hiểu:

- Vòng đời entity từ lúc được đăng ký tới khi processing, stitching và lưu trữ.
- Quan hệ giữa Location, Entity Provider và entity được phát ra.
- Cách Catalog nhận biết entity orphan và annotation `backstage.io/orphan`.
- Sự khác nhau giữa `catalog.orphanStrategy` và `catalog.orphanProviderStrategy`.
- Tác động của unregister Location, thay đổi discovery filter, xóa repository và gỡ provider.
- Cách chọn chính sách giữ/xóa dữ liệu, kiểm tra ảnh hưởng và xử lý an toàn.

## 2. Vòng đời của entity trong Catalog

Một entity thường đi qua các giai đoạn sau:

~~~mermaid
flowchart TD
    SRC["Nguồn dữ liệu<br/>Git, LDAP, API nội bộ"]
    LOC["Location hoặc Entity Provider"]
    ING["Ingestion<br/>Đưa entity vào Catalog"]
    PROC["Processing<br/>Policy và processors"]
    STITCH["Stitching<br/>Relations và trạng thái cuối"]
    DB["Catalog database"]
    READ["Catalog API / Portal"]
    CHANGE["Nguồn thay đổi hoặc bị gỡ"]
    ORPHAN["Orphan detection"]
    KEEP["Giữ entity<br/>backstage.io/orphan=true"]
    DELETE["Xóa entity theo policy"]
    SRC --> LOC --> ING --> PROC --> STITCH --> DB --> READ
    CHANGE --> LOC
    LOC --> ORPHAN
    ORPHAN --> KEEP
    ORPHAN --> DELETE
    KEEP --> DB
~~~

### 2.1. Đăng ký nguồn

Catalog cần biết nơi lấy entity. Một nguồn có thể là:

- **Static Location:** khai báo trong `catalog.locations` của app-config.
- **Registered Location:** được đăng ký qua Catalog API hoặc giao diện import.
- **Entity Provider:** module backend lấy dữ liệu từ một hệ thống ngoài và đưa entity vào bucket mà provider quản lý.

Location thường trỏ tới descriptor như `catalog-info.yaml`. Entity provider có thể tự tạo entity từ dữ liệu API mà không cần file descriptor trong repository.

### 2.2. Processing và stitching

Khi nhận được entity, Catalog chạy processing pipeline để chuẩn hóa dữ liệu, kiểm tra policy, chạy processor, tạo quan hệ và phát hiện các vấn đề. Sau đó stitching tổng hợp entity cùng relations và lỗi processing để tạo bản ghi được API/UI sử dụng.

Một entity có thể được cập nhật nhiều lần khi nguồn thay đổi. Processing/stitching cũng có thể chạy lại mà không có thay đổi ở repository, ví dụ khi cấu hình processor thay đổi.

### 2.3. Entity có nguồn quản lý

Catalog không chỉ lưu nội dung YAML; nó còn theo dõi nguồn đã phát ra entity. Thông tin nguồn gốc này giúp Catalog biết entity còn được quản lý hay không khi Location hoặc provider thay đổi.

Điểm cần phân biệt: `spec.owner` trong entity mô tả **nhóm chịu trách nhiệm về phần mềm**. Đây là quan hệ nghiệp vụ trong Catalog, không phải bằng chứng rằng entity còn được một Location hoặc Entity Provider quản lý. Một Component có owner hợp lệ vẫn có thể trở thành orphan nếu nguồn ingestion của nó biến mất.

## 3. Orphaned entity là gì?

Một entity được xem là orphan khi nó không còn parent/source nào trong Catalog giữ nó trong luồng quản lý. Tình huống phổ biến là một Location không còn phát ra entity con trước đây, hoặc nguồn cha bị gỡ. Catalog đánh dấu entity bằng annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/orphan: 'true'
~~~

Annotation này là tín hiệu trạng thái do Catalog tạo trong entity đã xử lý. Người viết descriptor không nên tự thêm annotation này để điều khiển lifecycle. Nếu entity có nguồn hợp lệ trở lại, Catalog có thể xử lý lại và bỏ trạng thái orphan tương ứng.

### 3.1. Orphan không đồng nghĩa với entity thiếu owner

Ví dụ một Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
~~~

Component có owner, nhưng nếu Location cung cấp descriptor bị unregister và không còn nguồn nào khác phát ra Component đó, entity vẫn có thể trở thành orphan. Owner là trách nhiệm nghiệp vụ; parent/source là mối liên hệ trong quá trình ingestion.

### 3.2. Một entity có thể còn nguồn khác

Nếu cùng EntityRef được nhiều nguồn hợp lệ cung cấp hoặc có nhiều parent/source cùng tham chiếu, việc một nguồn biến mất không nhất thiết làm entity orphan ngay. Catalog phải xét các nguồn còn lại trước khi loại bỏ entity. Vì vậy, trước khi gỡ một Location/provider, cần xác định entity nào chỉ được nguồn đó quản lý và entity nào còn được nguồn khác giữ.

## 4. Chính sách `catalog.orphanStrategy`

`catalog.orphanStrategy` điều khiển cách Catalog xử lý entity orphan phát sinh từ quá trình xử lý nguồn/location. Hai lựa chọn phổ biến:

| Giá trị | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `delete` | Xóa entity orphan khỏi Catalog | Muốn Catalog phản ánh sát các nguồn đang được quản lý; đây là mặc định |
| `keep` | Giữ entity và đánh dấu orphan | Cần thời gian rà soát, phục hồi hoặc di chuyển nguồn trước khi xóa |

Ví dụ cấu hình mặc định:

~~~yaml
catalog:
  orphanStrategy: delete
~~~

Để giữ lại entity orphan:

~~~yaml
catalog:
  orphanStrategy: keep
~~~

Với `keep`, entity còn xuất hiện trong Catalog nhưng có annotation `backstage.io/orphan: 'true'`. Điều này cho phép đội platform tìm và xử lý thủ công, nhưng cũng có nghĩa Catalog có thể giữ metadata đã cũ. Cần có quy trình rà soát orphan định kỳ thay vì bật keep rồi quên theo dõi.

### 4.1. Khi nào dùng delete?

Chọn `delete` khi:

- Nguồn là authoritative và việc biến mất khỏi nguồn đồng nghĩa entity không còn hợp lệ.
- Repository bị xóa hoặc file descriptor bị loại bỏ theo quy trình đã được phê duyệt.
- Tổ chức muốn tránh entity cũ tích tụ trong Catalog.
- Có thể phục hồi bằng cách đăng ký lại nguồn khi cần.

### 4.2. Khi nào dùng keep?

Chọn `keep` khi:

- Đang di chuyển repository hoặc thay đổi cấu trúc location.
- Provider đang được thay thế bằng provider mới.
- Nguồn có thể gián đoạn tạm thời và chưa đủ căn cứ để xóa entity.
- Cần giữ lại thông tin để owner kiểm tra, xác nhận ngừng dịch vụ hoặc thực hiện migration.

Không nên dùng keep để che giấu lỗi discovery kéo dài. Nếu provider không thể truy cập GitHub do token hết hạn, việc giữ các entity cũ có thể làm Catalog trông bình thường dù dữ liệu đã stale.

## 5. Chính sách `catalog.orphanProviderStrategy`

Entity Provider quản lý entity theo bucket riêng. Khi provider bị gỡ khỏi cấu hình backend, Catalog cần quyết định phải làm gì với các entity mà provider đó từng cung cấp. Chính sách này được điều khiển bởi `catalog.orphanProviderStrategy`.

| Giá trị | Hành vi khi provider bị loại bỏ | Khi phù hợp |
| --- | --- | --- |
| `delete` | Xóa các entity thuộc provider không còn được quản lý | Provider là nguồn authoritative và dữ liệu của nó không còn cần thiết |
| `keep` | Giữ entity do provider cũ cung cấp | Đang thay provider, tạm dừng tích hợp hoặc cần chuyển dữ liệu |

Ví dụ:

~~~yaml
catalog:
  orphanProviderStrategy: delete
~~~

Hoặc giữ entity khi provider bị gỡ:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

### 5.1. Phân biệt hai orphan strategy

| Câu hỏi | `orphanStrategy` | `orphanProviderStrategy` |
| --- | --- | --- |
| Đối tượng điều khiển | Entity orphan trong processing/location graph | Entity do provider quản lý khi provider bị gỡ |
| Tác nhân thường gặp | Location không còn phát ra entity con | Entity provider bị loại khỏi backend |
| Mục tiêu | Quyết định giữ hay xóa entity orphan | Quyết định giữ hay xóa entity mồ côi khỏi provider |
| Cấu hình | `catalog.orphanStrategy` | `catalog.orphanProviderStrategy` |

Không nên xem hai khóa là một. Một hệ thống có thể chọn `orphanStrategy: delete` để dọn entity không còn parent từ Location, đồng thời `orphanProviderStrategy: keep` để bảo toàn dữ liệu khi gỡ một provider trong giai đoạn migration.

## 6. Điều gì xảy ra khi Location bị unregister?

Location đại diện cho một nguồn hoặc vị trí chứa descriptor. Một Location có thể phát ra một entity hoặc nhiều entity, ví dụ một file `catalog-info.yaml` có thể khai báo Component, API và Resource.

Khi Location bị unregister, Catalog loại bỏ Location đó khỏi danh sách nguồn được quản lý. Các entity chỉ được Location đó phát ra có thể trở thành orphan; `orphanStrategy` quyết định giữ hay xóa chúng.

Ví dụ đăng ký một location bằng API:

~~~http
POST /api/catalog/locations
Content-Type: application/json

{
  "type": "url",
  "target": "https://github.com/acme/payment-service/blob/main/catalog-info.yaml"
}
~~~

Khi cần gỡ location, dùng ID mà API trả về:

~~~http
DELETE /api/catalog/locations/{locationId}
~~~

Không nên tự suy ra `locationId` từ tên repository hoặc EntityRef. Hãy lấy ID thực tế từ response hoặc Catalog API. Việc unregister Location khác với xóa một entity theo UID: unregister thay đổi nguồn quản lý, còn xóa entity là thao tác trên bản ghi Catalog.

### 6.1. Static Location bị loại khỏi cấu hình

Nếu location được khai báo trong `catalog.locations`, việc xóa mục đó khỏi app-config sẽ khiến Catalog không còn đăng ký location sau khi backend nạp lại cấu hình. Entity chỉ có nguồn từ location đó sẽ được xử lý theo orphan policy.

Ví dụ:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payment-service/blob/main/catalog-info.yaml
    - type: url
      target: https://github.com/acme/checkout-service/blob/main/catalog-info.yaml
~~~

Nếu bỏ mục `payment-service`, các entity chỉ được location này cung cấp có thể trở thành orphan. Trước khi thay đổi cấu hình production, cần xác minh chúng có được provider/location khác quản lý hay không.

### 6.2. Repository hoặc file descriptor biến mất

Nếu GitHub provider không còn phát hiện repository hoặc descriptor:

- Provider có thể loại entity khỏi bucket của mình tùy theo kết quả discovery/mutation.
- Nếu entity đến từ Location riêng, việc location không còn hợp lệ có thể làm entity mất parent.
- Catalog áp dụng cơ chế removal phù hợp với nguồn quản lý; không nên mặc định mọi trường hợp đều đi qua cùng một orphan strategy.

Đặc biệt, repository tạm thời không truy cập được do rate limit, lỗi mạng hoặc credential hết hạn không nên bị hiểu ngay là repository đã bị xóa. Provider cần xử lý lỗi và retry/backoff phù hợp để tránh biến sự cố kết nối ngắn hạn thành thay đổi dữ liệu ngoài ý muốn.

## 7. Điều gì xảy ra khi Entity Provider bị loại bỏ?

Provider quản lý một tập entity thông qua bucket của chính nó. Khi backend khởi tạo provider, provider có thể gửi snapshot hoặc cập nhật delta để Catalog biết tập entity hiện tại.

### 7.1. Full mutation và delta mutation

Entity provider có thể cập nhật bucket theo hai kiểu:

| Kiểu mutation | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `full` | Cung cấp snapshot đầy đủ của tập entity do provider quản lý | Dùng khi provider có thể liệt kê toàn bộ kết quả hiện tại |
| `delta` | Thêm/cập nhật và loại bỏ một phần entity so với trạng thái trước | Dùng khi nguồn hỗ trợ đồng bộ tăng dần |

Với full mutation, tập entity gửi lên đại diện cho trạng thái hiện tại của provider; entity trước đây có trong bucket nhưng không còn xuất hiện sẽ được xem là đã bị loại khỏi tập do provider quản lý. Với delta mutation, provider cần chỉ rõ các thay đổi thêm/cập nhật và loại bỏ.

Ví dụ minh họa ý tưởng:

~~~ts
await connection.applyMutation({
  type: 'full',
  entities: [
    {
      entity: paymentComponent,
      locationKey: 'github:acme/payment-service',
    },
    {
      entity: checkoutComponent,
      locationKey: 'github:acme/checkout-service',
    },
  ],
});
~~~

Đây là ví dụ khái niệm về snapshot; tên kiểu và import cần đối chiếu với API của phiên bản Catalog backend đang cài. Khi provider gửi snapshot tiếp theo mà không còn `checkoutComponent`, Catalog có thể loại entity khỏi bucket của provider đó. Nếu entity còn được nguồn khác quản lý, nó không nên bị xóa chỉ vì một provider không còn cung cấp nó.

### 7.2. Gỡ provider khỏi backend

Nếu xóa module provider khỏi `packages/backend/src/index.ts` hoặc không còn cấu hình để provider được khởi tạo, Catalog nhận biết provider không còn hoạt động và áp dụng `orphanProviderStrategy` cho dữ liệu provider-owned tương ứng.

Ví dụ backend nạp GitHub provider:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
~~~

Nếu module GitHub discovery bị gỡ, các entity do provider đó quản lý sẽ chịu tác động của provider removal policy. Vì vậy, thao tác xóa package hoặc dòng `backend.add(...)` trong production có thể làm thay đổi nội dung Catalog sau khi backend khởi động lại.

### 7.3. Tạm dừng provider mà vẫn giữ entity

Nếu chỉ muốn tạm ngừng discovery nhưng vẫn giữ dữ liệu hiện có, tài liệu Backstage khuyến nghị không vội gỡ provider khỏi backend. Có thể giữ provider được đăng ký và đặt lịch chạy rất thưa, hoặc vô hiệu hóa tác vụ theo cách provider hỗ trợ, đồng thời cấu hình chiến lược giữ dữ liệu phù hợp.

Ví dụ minh họa lịch rất dài:

~~~yaml
catalog:
  providers:
    github:
      platformEngineering:
        organization: acme
        catalogPath: '/catalog-info.yaml'
        schedule:
          frequency: { years: 10 }
          timeout: { minutes: 5 }
          scope: global
  orphanProviderStrategy: keep
~~~

Đây chỉ là cách minh họa ý tưởng giữ provider đã đăng ký trong khi giảm tần suất đồng bộ; hãy kiểm tra duration và schema scheduler của phiên bản đang dùng. Nếu mục tiêu là migration, nên có kế hoạch thay thế provider và xác minh bucket mới trước khi bỏ provider cũ.

## 8. Tác động khi thay đổi phạm vi discovery

Thay đổi filter của provider có thể khiến một số repository không còn nằm trong phạm vi quét. Ví dụ:

- Thêm `filters.repository` chỉ nhận repository bắt đầu bằng `platform-`.
- Bỏ topic `backstage-catalog` khỏi repository.
- Chuyển descriptor từ root sang thư mục khác nhưng chưa cập nhật `catalogPath`.
- Đổi branch chính từ `master` sang `main`.
- Đặt `allowArchived: false` khiến repository archived không còn được phát hiện.

Các thay đổi đó không chỉ ảnh hưởng tới discovery mới; chúng còn ảnh hưởng tới tập entity hiện được provider quản lý. Nếu provider dùng full snapshot, entity không còn nằm trong kết quả có thể bị loại khỏi bucket. Vì thế, trước khi áp dụng filter mới, cần xem nó sẽ loại những repository/entity nào.

### 8.1. Mô phỏng phạm vi trước khi triển khai

Nên lập danh sách repository hiện có và kết quả sau filter:

| Repository | Branch | Topic | Archived | Kết quả dự kiến |
| --- | --- | --- | --- | --- |
| `platform-api` | `main` | `backstage-catalog` | Không | Giữ |
| `payments-service` | `main` | `backstage-catalog` | Không | Giữ |
| `experiments-2025` | `main` | `experiments` | Không | Loại theo topic |
| `old-checkout` | `main` | `backstage-catalog` | Có | Loại nếu không cho archived |
| `customer-service` | `develop` | `backstage-catalog` | Không | Loại nếu chỉ quét main |

Nếu `old-checkout` bị loại nhưng entity vẫn cần để tra cứu lịch sử, hãy cân nhắc chuyển sang nguồn quản lý lưu trữ hoặc giữ entity theo quy trình có owner xác nhận. Đừng dựa hoàn toàn vào `orphanProviderStrategy: keep` để biến Catalog thành kho lưu trữ lâu dài.

### 8.2. Quy trình thay provider không mất dữ liệu

Khi chuyển từ provider A sang provider B:

1. Đảm bảo provider B có thể đọc cùng nguồn hoặc nguồn thay thế.
2. Chuẩn hóa EntityRef để provider B phát ra đúng `kind`, `namespace`, `name` như dữ liệu hiện tại.
3. Cài và chạy provider B trong khi provider A vẫn còn hoạt động, nếu kiến trúc cho phép.
4. Xác nhận các entity cần thiết đã được provider B quản lý và relations được xử lý đầy đủ.
5. Chuyển lịch hoặc webhook sang provider B.
6. Chỉ gỡ provider A sau khi kiểm tra entity coverage và cấu hình `orphanProviderStrategy`.
7. Theo dõi orphan, duplicate/conflict và processing errors sau migration.

Tránh để hai provider cùng phát một EntityRef với dữ liệu mâu thuẫn. Nếu cần overlap trong giai đoạn chuyển đổi, phải xác định nguồn authoritative và quy tắc đồng bộ rõ ràng.

## 9. Xóa entity thủ công và readonly mode

Catalog API có endpoint thao tác với entity theo UID, nhưng cần phân biệt xóa bản ghi với gỡ nguồn quản lý.

~~~http
DELETE /api/catalog/entities/by-uid/{uid}
~~~

Thao tác này phù hợp với một số trường hợp dọn entity orphan hoặc xử lý quản trị đã xác minh. Nếu entity vẫn được Location hoặc provider quản lý, nó có thể xuất hiện trở lại sau processing/discovery tiếp theo. Muốn ngừng quản lý entity, cần xử lý Location hoặc provider sở hữu nguồn.

Nếu Catalog được dùng như bản mirror của hệ thống nguồn authoritative và không muốn người dùng tự đăng ký/gỡ location qua API, có thể bật:

~~~yaml
catalog:
  readonly: true
~~~

Readonly mode vô hiệu hóa các thao tác đăng ký và xóa Location qua Catalog API. Nó không phải chính sách orphan và không ngăn provider đồng bộ dữ liệu từ nguồn. Cần kiểm tra ảnh hưởng đến plugin import hoặc workflow có sử dụng location registration trước khi bật.

## 10. Chọn chính sách phù hợp

| Tình huống | Chiến lược đề xuất | Lý do |
| --- | --- | --- |
| Repository bị xóa theo quy trình ngừng dịch vụ | `orphanStrategy: delete` hoặc provider removal theo nguồn | Catalog phản ánh trạng thái hiện tại |
| Di chuyển descriptor sang repository mới | Tạm giữ orphan trong thời gian migration | Tránh mất entity khi nguồn mới chưa ổn định |
| Gỡ một provider đã thay thế bằng provider mới | `orphanProviderStrategy: keep` trong giai đoạn chuyển tiếp | Giữ dữ liệu nếu bucket mới chưa hoàn toàn xác minh |
| Nguồn authoritative cần mirror chính xác | Delete theo policy đã kiểm thử | Loại dữ liệu không còn được nguồn quản lý |
| Nguồn ngoài mất kết nối tạm thời | Giữ provider, retry/backoff và điều tra | Không biến lỗi mạng thành xóa hàng loạt |
| Entity cần giữ để kiểm toán hoặc tra cứu lịch sử | Lưu vào hệ thống lưu trữ phù hợp hoặc nguồn archive | Catalog không phải kho audit bất biến |
| Portal cho phép người dùng import location | Chỉ bật readonly khi workflow import không còn cần API mutation | Tránh vô hiệu hóa thao tác người dùng đang sử dụng |

Một chính sách an toàn thường là:

- Production dùng `delete` khi nguồn authoritative đã xác nhận entity không còn tồn tại.
- Migration dùng `keep` tạm thời và có thời hạn rà soát.
- Lỗi truy cập nguồn được xử lý bằng retry, alert và giữ provider hoạt động, không chủ động gỡ provider.
- Trước khi xóa hàng loạt, thống kê entity bị ảnh hưởng theo provider/location và xác minh owner.

## 11. Theo dõi orphan và quy trình vận hành

Nên theo dõi ít nhất các thông tin sau:

| Chỉ số/tín hiệu | Ý nghĩa |
| --- | --- |
| Số entity có annotation `backstage.io/orphan: 'true'` | Số entity đang được giữ lại dù mất parent/source |
| Số Location đang hoạt động | Phạm vi nguồn descriptor hiện được đăng ký |
| Số entity theo provider | Quy mô dữ liệu mỗi provider đang quản lý |
| Provider last run, duration và lỗi | Provider có đồng bộ đúng cadence và hoàn tất không |
| Số entity bị thêm/cập nhật/loại bỏ | Tác động thực tế của một lượt discovery |
| Processing errors | Entity nào không thể xử lý hoặc vi phạm policy |
| Số entity bị xóa sau thay đổi config | Tác động của việc gỡ location/provider hoặc đổi filter |

Một quy trình xử lý orphan có thể gồm:

1. Lọc entity có annotation `backstage.io/orphan: 'true'`.
2. Xác định nguồn trước đây: Location, provider ID, repository hoặc hệ thống đồng bộ.
3. Kiểm tra thay đổi gần nhất: location bị unregister, filter đổi, provider bị gỡ hay parent descriptor thay đổi.
4. Liên hệ owner trong Catalog để xác nhận entity còn được dùng hay đã ngừng.
5. Nếu entity cần tồn tại, khôi phục nguồn hoặc chuyển sang provider/location mới.
6. Nếu entity đã ngừng, để policy xóa hoặc thực hiện cleanup theo quy trình quản trị.
7. Ghi nhận nguyên nhân và theo dõi xem entity có xuất hiện lại không.

Đặc biệt, cần phân biệt orphan do nguồn thực sự bị loại bỏ với orphan phát sinh từ lỗi cấu hình hoặc gián đoạn hệ thống. Ví dụ, một token GitHub hết hạn có thể làm discovery thất bại; đây là sự cố tích hợp, không phải tín hiệu đáng tin cậy để xóa hàng loạt entity.

## 12. Bài thực hành định hướng

Giả sử DEVOPS_BACKSTAGE đang ingest các repository `payment-service`, `checkout-service` và `customer-service` từ GitHub provider. Nhóm quyết định chuyển discovery sang GitHub App mới và loại repository archived khỏi phạm vi.

Hãy thực hiện:

1. Xác định Location hoặc provider đang quản lý từng entity và phân biệt metadata owner với source parent.
2. Ghi lại danh sách entity được provider hiện tại phát ra trước khi đổi filter.
3. Thêm provider mới với cùng organization và catalogPath, bảo đảm phát ra cùng EntityRef.
4. So sánh snapshot entity của provider mới với Catalog hiện tại.
5. Cấu hình `orphanProviderStrategy: keep` trong giai đoạn migration.
6. Chuyển sang provider mới, sau đó gỡ provider cũ khi đã xác minh dữ liệu.
7. Kiểm tra annotation `backstage.io/orphan` và xác định entity nào còn được nguồn khác quản lý.
8. Chuyển chiến lược về `delete` sau khi owner xác nhận các entity orphan không còn cần thiết.
9. Thử unregister một Location trong môi trường thử nghiệm và quan sát `orphanStrategy`.
10. Ghi lại quy trình rollback nếu số entity bị orphan/xóa vượt ngưỡng dự kiến.

**Kết quả mong đợi:** người học giải thích được nguồn nào sở hữu entity, khi nào entity trở thành orphan, phân biệt hai orphan strategy, dự đoán tác động của unregister Location hoặc gỡ provider, và thiết kế quy trình migration không làm mất metadata ngoài ý muốn.

## Tài liệu tham khảo

- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage – External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage – Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage – Catalog Backend Module System](https://backstage.io/docs/backend-system/architecture/)
