# Thiết kế tag phiên bản và nhận diện rủi ro khi dùng latest

## 1. Mục tiêu và phạm vi

Tag là nhãn dễ đọc gắn với một image trong registry. Tag giúp con người chọn phiên bản, tìm artifact và tổ chức quy trình build, kiểm thử, phát hành. Tuy nhiên, tag thường có thể được cập nhật để trỏ đến image khác. Vì vậy, chỉ nhìn tên tag chưa đủ để chứng minh hai môi trường đang chạy cùng một nội dung.

Một quy trình phân phối image tốt cần đáp ứng hai nhu cầu: tên phiên bản dễ hiểu để quản lý vòng đời phát hành và định danh bất biến để triển khai, kiểm toán, tái tạo hoặc rollback chính xác. Tag phục vụ việc nhận diện và điều hướng; digest xác định nội dung image theo dữ liệu.

Bài học thuộc chương **Registry và phân phối image có kiểm soát** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Thiết kế tag là một phần của kiểm soát artifact trong chuỗi cung ứng container.

Sau bài học, người học có thể:

- Phân biệt tag, manifest và digest.
- Thiết kế quy ước tag cho phiên bản phát hành, build CI và nhánh phát triển.
- Giải thích vì sao latest không đồng nghĩa với phiên bản mới nhất đã được kiểm thử.
- Nhận diện rủi ro khi tag có thể thay đổi nhưng môi trường triển khai không được cập nhật đồng bộ.
- Dùng digest để triển khai cùng một artifact qua các môi trường.
- Xây dựng quy trình phát hành, promotion và rollback có thể truy vết.

## 2. Tag, manifest và digest

### 2.1. Tag là nhãn dễ đọc

Một tham chiếu image thường có dạng:

~~~text
registry.example.com/team/orders-api:1.4.2
~~~

Trong đó:

- registry.example.com là registry.
- team/orders-api là repository và tên image.
- 1.4.2 là tag.

Tag giúp người vận hành nhận biết phiên bản hoặc mục đích của image. Một repository có thể có nhiều tag cùng lúc, ví dụ 1.4.2, 1.4, 1, latest hoặc một tag gắn với commit CI.

Tag là tên tham chiếu có thể được cập nhật. Nếu registry cho phép ghi đè tag, publisher có thể đẩy manifest mới dưới cùng một tag. Vì vậy, orders-api:1.4.2 chỉ có ý nghĩa bất biến khi quy trình phát hành và chính sách registry bảo đảm không thay đổi tag đó sau khi phát hành.

### 2.2. Manifest mô tả image

Image manifest tham chiếu đến image config và các layer blob. Với image đa nền tảng, một image index (manifest list) có thể tham chiếu đến nhiều manifest, chẳng hạn một manifest cho Linux AMD64 và một manifest cho Linux ARM64.

Khi client pull theo tag, registry phân giải tag thành manifest hoặc image index hiện đang được tag tham chiếu. Từ manifest, client tìm các blob cần thiết và tải những nội dung chưa có trong kho cục bộ.

~~~mermaid
flowchart TD
    T["Tag: orders-api:1.4.2"] --> R["Registry phân giải tag"]
    R --> I["Manifest hoặc image index"]
    I --> M1["Manifest linux/amd64"]
    I --> M2["Manifest linux/arm64"]
    M1 --> C1["Config + layer descriptors"]
    M2 --> C2["Config + layer descriptors"]
    C1 --> D["Blob được nhận diện bằng digest"]
    C2 --> D
~~~

Tag là lớp tên dễ đọc. Manifest mô tả cấu trúc image và các nội dung cần thiết. Digest là định danh nội dung cho manifest, index, config hoặc blob tùy đối tượng được băm.

### 2.3. Digest xác định nội dung

Digest thường được biểu diễn theo dạng thuật toán và giá trị băm, ví dụ:

~~~text
sha256:9f4c... (giá trị minh họa, không dùng để pull)
~~~

Một tham chiếu image theo digest có dạng:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Digest của manifest được tính từ nội dung manifest. Nếu nội dung manifest thay đổi, digest cũng thay đổi. Điều này cho phép tham chiếu chính xác artifact đã được kiểm thử và phê duyệt.

Với image đa nền tảng, digest có thể định danh image index. Runtime chọn manifest con phù hợp với nền tảng đích. Nếu tham chiếu digest của một manifest nền tảng cụ thể, artifact được giới hạn vào manifest đó. Khi triển khai trên nhiều kiến trúc, cần hiểu digest đang trỏ đến index hay manifest nền tảng.

## 3. Vì sao cần quy ước tag?

Nếu mỗi nhóm tự đặt tag theo cách riêng, repository sẽ khó tìm kiếm và khó biết image nào có thể triển khai. Quy ước tag giúp trả lời các câu hỏi:

- Đây là bản phát hành nào?
- Image được build từ commit nào?
- Đây là build thử nghiệm, release candidate hay bản production?
- Tag có được phép di chuyển sang manifest mới không?
- Image đã được kiểm thử và phê duyệt ở môi trường nào?
- Có thể truy lại artifact đã triển khai và rollback không?

Một quy ước tốt cần nhất quán, có thể tự động hóa, dễ đọc và không gắn ý nghĩa mơ hồ cho một tag. Cần ghi rõ tag nào bất biến theo chính sách, tag nào là alias có thể cập nhật.

## 4. Thiết kế tag theo phiên bản ứng dụng

### 4.1. Dùng phiên bản có cấu trúc

Với phần mềm phát hành theo Semantic Versioning, có thể đặt tag theo dạng:

~~~text
orders-api:1.4.2
orders-api:1.5.0
orders-api:2.0.0
~~~

SemVer có dạng MAJOR.MINOR.PATCH:

- **MAJOR:** thay đổi không tương thích ngược theo cam kết API của dự án.
- **MINOR:** thêm chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

Ví dụ, 1.4.2 xác định một bản phát hành cụ thể. Tag này nên được giữ bất biến sau khi phát hành để người vận hành có thể truy lại đúng image.

Không phải mọi dự án đều tuân thủ SemVer. Nếu dự án dùng CalVer hoặc quy ước riêng, cần công bố cách đọc tag và cách tăng phiên bản. Quan trọng là phiên bản phải ánh xạ được đến một artifact cụ thể và có lịch sử phát hành.

### 4.2. Tag major và minor dạng alias

Một số nhóm duy trì thêm alias để nhận bản cập nhật trong một dòng phiên bản:

~~~text
orders-api:1.4.2
orders-api:1.4
orders-api:1
~~~

Có thể quy ước:

- 1.4.2 trỏ đến đúng bản patch.
- 1.4 được cập nhật khi có bản phát hành mới thuộc dòng 1.4.
- 1 được cập nhật khi có bản phát hành mới thuộc major 1.

Các alias này thuận tiện trong môi trường tự động cập nhật, nhưng có thể di chuyển theo thời gian. Nếu workload cần tái lập chính xác, hãy triển khai theo tag đầy đủ đã được khóa bằng chính sách hoặc theo digest.

### 4.3. Pre-release và release candidate

Có thể dùng hậu tố pre-release để phân biệt bản chưa phát hành chính thức:

~~~text
orders-api:1.5.0-alpha.1
orders-api:1.5.0-beta.2
orders-api:1.5.0-rc.1
orders-api:1.5.0
~~~

Các tag alpha, beta và rc giúp pipeline phân biệt mức độ sẵn sàng. Chỉ chuyển sang tag release sau khi hoàn tất kiểm thử và phê duyệt theo quy trình. Không nên dùng cùng một tag rc cho nhiều candidate khác nhau nếu cần truy vết chính xác; hãy gắn số thứ tự hoặc commit/build identifier.

## 5. Tag cho CI và nhánh phát triển

### 5.1. Tag theo commit hoặc build

CI có thể tạo tag duy nhất cho mỗi lần build:

~~~text
orders-api:sha-a1b2c3d
orders-api:build-20261201-1842
orders-api:1.4.2-a1b2c3d
~~~

Tag theo commit giúp truy ngược về source revision. Tag theo build number giúp nhận diện lần chạy pipeline. Có thể kết hợp phiên bản ứng dụng với commit ngắn để tag dễ đọc nhưng vẫn phân biệt các build.

Không nên chỉ dùng một tag chung như ci, test hoặc build nếu tag đó liên tục bị ghi đè và cần giữ lịch sử. Nếu dùng tag động cho môi trường thử nghiệm, hãy xác định rõ nó là alias tạm thời và không dùng làm định danh phát hành.

### 5.2. Tag theo branch

Ví dụ:

~~~text
orders-api:main
orders-api:develop
orders-api:feature-payment
~~~

Tag branch thường di chuyển mỗi khi có commit mới trên nhánh. Chúng phù hợp để thử nghiệm liên tục hoặc cập nhật môi trường development, nhưng không phù hợp làm định danh bất biến cho production.

Tên branch có thể chứa ký tự không hợp lệ với quy tắc tag hoặc gây khó đọc. Pipeline nên chuẩn hóa tên branch, giới hạn độ dài và tránh tạo va chạm giữa hai tên khác nhau sau khi chuẩn hóa.

### 5.3. Không gộp nhiều ý nghĩa vào một tag

Tránh quy ước mơ hồ như stable, prod, release nếu không có định nghĩa chính thức:

- prod có thể có nghĩa đang chạy production, đã phê duyệt cho production hoặc bản mới nhất dự kiến phát hành.
- stable không cho biết phiên bản nào và tiêu chí ổn định là gì.
- release không cho biết đó là release nào.

Nếu vẫn dùng alias như stable hoặc production, hãy xác định ai được phép cập nhật, khi nào cập nhật, cách kiểm toán và cách quay lại nội dung trước. Tag môi trường không nên thay thế thông tin phiên bản và digest trong hồ sơ triển khai.

## 6. latest là gì và không phải là gì?

### 6.1. latest là một tag thông thường

latest là tên tag có quy ước đặc biệt trong một số lệnh và công cụ, nhưng ở registry nó vẫn là một tag tham chiếu đến manifest hoặc image index. Registry không tự hiểu latest là phiên bản SemVer cao nhất, cũng không tự động cập nhật tag khi có bản phát hành mới.

Ví dụ:

~~~bash
docker pull registry.example.com/team/orders-api
~~~

Khi không chỉ định tag hoặc digest, Docker mặc định dùng tag latest. Điều đó chỉ có nghĩa client yêu cầu tham chiếu :latest; nó không chứng minh nội dung được tham chiếu là bản mới nhất đã kiểm thử hoặc phiên bản production hiện hành.

Nhà phát hành phải chủ động gắn hoặc cập nhật tag latest trong pipeline nếu muốn duy trì alias đó.

### 6.2. latest có thể trỏ đến nội dung khác ở hai thời điểm

Giả sử registry đang có:

~~~text
orders-api:latest -> manifest A
~~~

Sau một lần phát hành, publisher cập nhật:

~~~text
orders-api:latest -> manifest B
~~~

Một node đã pull trước đó có thể đang giữ manifest A và các layer tương ứng; node mới pull sau khi tag di chuyển có thể nhận manifest B. Hai node cùng khai báo orders-api:latest nhưng có thể chạy hai nội dung khác nhau tùy thời điểm pull và chính sách cache.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant R as Registry
    participant A as Node A
    participant B as Node B
    P->>R: latest trỏ manifest A
    A->>R: Pull latest
    R-->>A: Manifest A
    P->>R: Cập nhật latest sang manifest B
    B->>R: Pull latest
    R-->>B: Manifest B
    Note over A,B: Cùng tag nhưng khác digest
~~~

Điều này làm giảm khả năng tái lập và gây khó khăn khi so sánh lỗi giữa các node.

### 6.3. Những rủi ro khi dùng latest cho production

| Rủi ro | Hệ quả |
|---|---|
| Tag di chuyển mà manifest không được ghi nhận | Không xác định chắc chắn node đang chạy nội dung nào |
| Node pull ở thời điểm khác nhau | Replica có thể chạy các phiên bản khác nhau |
| Rollback theo tag | latest có thể đã trỏ sang bản mới nên không quay lại artifact cũ |
| Cache cục bộ khác nhau | Các node có thể giữ nội dung khác nhau khi không pull lại cùng thời điểm |
| Audit thiếu chính xác | Hồ sơ chỉ ghi latest, không chỉ ra manifest/digest đã triển khai |
| Phát hành ngoài dự kiến | Một pipeline hoặc người có quyền push có thể cập nhật tag mà không qua phê duyệt |
| Khó tái tạo sự cố | Build hoặc môi trường kiểm thử sau đó có thể lấy nội dung khác với lần trước |

latest có thể hữu ích cho demo, thử nghiệm nhanh hoặc môi trường phát triển chấp nhận thay đổi. Với production, nên ghi nhận digest đã được phê duyệt và triển khai đúng digest đó.

## 7. Tag bất biến và tag có thể thay đổi

### 7.1. Phân loại tag theo chính sách

Một quy ước rõ ràng có thể chia tag thành hai nhóm:

| Nhóm | Ví dụ | Chính sách |
|---|---|---|
| Tag phát hành bất biến | 1.4.2, 1.4.2-a1b2c3d | Không ghi đè sau khi push; chỉ tạo tag mới cho artifact mới |
| Tag alias di động | 1.4, 1, stable, latest, main | Có thể cập nhật theo quy trình được phê duyệt |

Tên tag tự nó không bảo đảm tính bất biến. Một registry có thể cho phép ghi đè tag 1.4.2 nếu không bật chính sách bảo vệ. Vì vậy, cần kết hợp quy ước đặt tên với quyền ghi, immutable tag policy hoặc quy trình kiểm soát phía CI.

### 7.2. Enforce tính bất biến

Một quy trình có thể thực hiện:

- CI chỉ được tạo tag release mới, không được ghi đè tag đã tồn tại.
- Tài khoản người dùng thông thường không có quyền push vào repository release.
- Registry bật immutable tag hoặc tag retention policy nếu hỗ trợ.
- Mọi lần cập nhật alias phải được ghi log và gắn với pipeline/run đã phê duyệt.
- Artifact đã phát hành được tham chiếu bằng digest trong hồ sơ triển khai.
- Có chính sách retention giữ các manifest và blob cần thiết cho rollback.

Nếu registry không hỗ trợ immutable tag, CI có thể kiểm tra tag đã tồn tại trước khi push và từ chối ghi đè. Tuy nhiên, kiểm tra ở pipeline không mạnh bằng chính sách phía registry nếu có nhiều publisher đồng thời.

## 8. Dùng tag và digest trong quy trình phát hành

Một luồng phát hành có thể gồm các bước:

~~~mermaid
flowchart TD
    A["Commit source"] --> B["CI build image"]
    B --> C["Push tag duy nhất theo commit/build"]
    C --> D["Lấy digest từ registry"]
    D --> E["Scan, test và ký artifact"]
    E --> F{"Được phê duyệt?"}
    F -->|Không| G["Giữ artifact cho điều tra hoặc loại theo policy"]
    F -->|Có| H["Gắn tag release bất biến"]
    H --> I["Promotion cùng digest qua môi trường"]
    I --> J["Ghi nhận digest đã triển khai"]
~~~

### 8.1. Build và push tag duy nhất

Ví dụ:

~~~bash
docker build -t registry.example.com/team/orders-api:1.4.2-a1b2c3d .
docker push registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

Tag kết hợp phiên bản và commit giúp nhận diện build. Pipeline nên bảo đảm commit identifier phản ánh source revision thực sự được dùng trong build context. Nếu source tree có thay đổi chưa commit, chỉ dùng commit SHA có thể gây hiểu nhầm; nên kiểm tra working tree hoặc lưu provenance tương ứng.

### 8.2. Lấy digest sau khi push

Có thể xem digest được Docker ghi nhận:

~~~bash
docker image inspect --format '{{json .RepoDigests}}' registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

Hoặc dùng công cụ Buildx để inspect image trên registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

Với image đa nền tảng, cần ghi nhận digest của index hoặc manifest đúng mục tiêu triển khai. Đừng lấy một digest từ một kiến trúc rồi giả định nó đại diện cho mọi kiến trúc nếu digest đó thực tế chỉ trỏ đến manifest nền tảng.

### 8.3. Triển khai theo digest

Thay vì khai báo:

~~~yaml
image: registry.example.com/team/orders-api:latest
~~~

Có thể khai báo:

~~~yaml
image: registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Digest trong ví dụ là placeholder; khi triển khai phải thay bằng digest thực lấy từ registry. Tham chiếu này bảo đảm client yêu cầu đúng nội dung được định danh, kể cả khi một tag alias được cập nhật sau đó.

Có thể lưu cả tag dễ đọc và digest trong metadata phát hành hoặc deployment record để con người thuận tiện tra cứu. Trong cấu hình triển khai, digest là định danh đáng tin cậy cho artifact đã phê duyệt.

## 9. Promotion giữa development, staging và production

Một nguyên tắc quan trọng là **build một lần, kiểm thử và promotion cùng artifact**. Nếu build lại ở mỗi môi trường, dù source revision giống nhau, kết quả có thể khác do base image, dependency, build argument, thời điểm tải package hoặc môi trường builder.

Luồng gợi ý:

1. CI build image từ một commit và push tag duy nhất.
2. Pipeline lấy digest của artifact.
3. Chạy kiểm thử, quét bảo mật và kiểm tra provenance trên digest đó.
4. Đưa đúng digest vào development hoặc môi trường tích hợp.
5. Sau khi phê duyệt, promotion cùng digest sang staging và production.
6. Gắn alias như stable hoặc latest nếu quy trình cần, nhưng không dùng alias làm bằng chứng duy nhất về artifact đã triển khai.
7. Lưu digest, source commit, build run, kết quả kiểm thử và người/phê duyệt trong deployment record.

~~~mermaid
flowchart LR
    A["Build một lần"] --> B["Digest D"]
    B --> C["Development"]
    C --> D["Staging"]
    D --> E["Production"]
    B --> F["Deployment record"]
    F --> G["Source commit + scan + approval"]
~~~

Promotion không nhất thiết phải tải và build lại image. Có thể cập nhật tag alias ở registry để trỏ đến cùng manifest hoặc triển khai trực tiếp digest đã kiểm thử. Nếu có thao tác copy image giữa registry, cần xác nhận digest và nội dung manifest được giữ nguyên.

## 10. Rủi ro về cache và chính sách pull

### 10.1. Tag có thể thay đổi nhưng node giữ image cũ

Runtime có thể đã có image cục bộ. Nếu chính sách pull không yêu cầu kiểm tra registry ở mỗi lần chạy, node có thể tiếp tục sử dụng nội dung đã cache dù tag trên registry đã di chuyển. Điều này làm cho cùng một khai báo tag tạo kết quả khác nhau giữa node mới và node cũ.

Ngược lại, chính sách luôn pull có thể khiến node phân giải tag về manifest mới khi tạo container. Điều này không làm tag trở nên bất biến; nó chỉ thay đổi thời điểm client kiểm tra registry.

### 10.2. Kubernetes imagePullPolicy

Kubernetes có các giá trị thường gặp:

- **Always:** kubelet yêu cầu runtime phân giải image tham chiếu qua registry khi khởi chạy container; các layer đã có vẫn có thể được tái sử dụng theo digest.
- **IfNotPresent:** dùng image có sẵn trên node nếu phù hợp, chỉ pull khi chưa có.
- **Never:** không pull; image phải có sẵn trên node.

Nếu không khai báo imagePullPolicy, Kubernetes áp dụng mặc định dựa trên image reference tại thời điểm object được tạo. Tag latest hoặc không ghi tag thường dẫn đến Always; tag cụ thể thường dẫn đến IfNotPresent. Giá trị mặc định này được đặt khi object được tạo và không tự thay đổi chỉ vì sau đó tag trong spec được sửa.

Với tag di động, IfNotPresent có thể khiến các node sử dụng nội dung cache khác nhau. Always buộc phân giải tham chiếu khi khởi chạy nhưng nếu tag đã thay đổi thì node có thể nhận nội dung mới. Với digest, nội dung được định danh rõ ràng; IfNotPresent vẫn có thể dùng cache của đúng digest, còn Always vẫn xác minh tham chiếu theo chính sách runtime/registry.

### 10.3. Cache không thay thế versioning

Cache tối ưu thời gian tải và lưu trữ. Nó không phải cơ chế quản lý phiên bản. Muốn biết một container đang chạy artifact nào, hãy kiểm tra image ID/digest và deployment record thay vì chỉ dựa vào tag trong cấu hình.

## 11. Rollback và lưu giữ artifact

Rollback đáng tin cậy cần xác định được digest của phiên bản trước và bảo đảm registry còn giữ manifest cùng các blob cần thiết.

Ví dụ hồ sơ triển khai:

| Lần triển khai | Tag dễ đọc | Digest | Source commit | Trạng thái |
|---|---|---|---|---|
| Release A | 1.4.1 | sha256:aaa... | a1b2c3d | Đã chạy trước đó |
| Release B | 1.4.2 | sha256:bbb... | d4e5f6a | Hiện tại |

Digest trong bảng chỉ là ví dụ minh họa. Khi cần rollback, triển khai lại digest của Release A thay vì giả định tag latest hoặc stable vẫn trỏ đến image cũ.

Cần xây dựng retention policy để không xóa image đang chạy hoặc artifact còn cần cho rollback. Xóa một tag không nhất thiết giải phóng blob ngay vì blob có thể được manifest khác tham chiếu; ngược lại, garbage collection của registry có thể thu hồi nội dung không còn được giữ bởi tag hoặc policy. Hãy xác nhận cơ chế retention và garbage collection của registry đang dùng.

## 12. Bảo mật và kiểm soát quyền cập nhật tag

Tag có thể bị thay đổi là một phần của bề mặt rủi ro chuỗi cung ứng. Nếu tài khoản hoặc pipeline không phù hợp có quyền ghi đè tag release, một image chưa được phê duyệt có thể được phân phối dưới tên quen thuộc.

Các kiểm soát nên cân nhắc:

- Dùng tài khoản CI riêng với quyền push tối thiểu vào repository cần thiết.
- Hạn chế quyền ghi vào tag release; tách quyền phát hành khỏi quyền build thử nghiệm.
- Bật immutable tag hoặc chính sách ngăn ghi đè release nếu registry hỗ trợ.
- Bảo vệ nhánh và quy trình phê duyệt thay đổi tag alias.
- Quét image, lưu SBOM và kiểm tra provenance trước khi promotion.
- Ký image hoặc xác minh chữ ký theo chính sách của tổ chức.
- Triển khai theo digest và lưu deployment record.
- Theo dõi audit log cho thao tác push, delete và thay đổi tag.
- Đặt retention phù hợp để giữ artifact cần điều tra và rollback.

Digest giúp xác định nội dung nhưng không chứng minh nguồn gốc hoặc mức độ an toàn. Muốn xác nhận ai build image, từ source nào và qua quy trình nào, cần provenance, chữ ký, SBOM và hệ thống kiểm soát phát hành tương ứng.

## 13. Ví dụ quy ước tag cho một nhóm phát triển

Một nhóm có thể công bố quy ước như sau:

| Mẫu tag | Ví dụ | Mục đích | Có được di chuyển? |
|---|---|---|---|
| MAJOR.MINOR.PATCH | 2.3.1 | Release cụ thể | Không |
| MAJOR.MINOR | 2.3 | Alias của dòng minor | Có |
| MAJOR | 2 | Alias của dòng major | Có |
| version-commit | 2.3.1-d4e5f6a | Artifact gắn source revision | Không |
| branch-commit | main-d4e5f6a | Build nhánh | Tạo mới cho từng commit |
| rc-N | 2.4.0-rc.2 | Release candidate | Không |
| latest | latest | Alias tiện dụng theo chính sách | Có |

Quy ước kèm theo:

- Tag release cụ thể không được ghi đè.
- Tag branch hoặc alias có thể cập nhật nhưng không dùng trực tiếp cho production.
- CI ghi lại digest sau khi push.
- Staging và production dùng cùng digest đã qua kiểm thử.
- Mọi rollback dùng digest release trước.
- Chỉ pipeline phát hành được quyền cập nhật alias stable hoặc latest.

Quy ước này chỉ là ví dụ. Nhóm cần thống nhất cách tăng version, xử lý hotfix, pre-release, retention và quyền cập nhật theo quy trình thực tế.

## 14. Thực hành với Docker CLI

### Bước 1: build tag có phiên bản

~~~bash
docker build -t registry.example.com/team/orders-api:1.4.2 .
~~~

### Bước 2: gắn thêm tag build hoặc alias

~~~bash
docker tag registry.example.com/team/orders-api:1.4.2 registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

Lệnh tag tạo một tham chiếu khác đến cùng image cục bộ tại thời điểm đó. Nó không build lại image.

### Bước 3: push các tag

~~~bash
docker push registry.example.com/team/orders-api:1.4.2
docker push registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

Nếu registry bật immutable policy và tag đã tồn tại, thao tác ghi đè có thể bị từ chối. Đây là hành vi mong muốn với tag release đã phát hành.

### Bước 4: kiểm tra digest

~~~bash
docker image inspect --format '{{json .RepoDigests}}' registry.example.com/team/orders-api:1.4.2
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
~~~

Ghi lại digest thực tế trong hồ sơ build và release.

### Bước 5: pull và chạy theo digest

~~~bash
docker pull registry.example.com/team/orders-api@sha256:0123456789abcdef...
docker run -d --name orders-api registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Thay digest minh họa bằng digest thực tế. Khi chạy theo digest, client yêu cầu nội dung cụ thể ngay cả khi tag alias đã thay đổi.

## 15. Checklist trước khi phát hành và triển khai

- Quy ước tag được công bố và áp dụng thống nhất trong CI/CD.
- Tag release có phiên bản cụ thể, dễ truy ngược source commit.
- Tag alias như 1, stable hoặc latest được xác định rõ mục đích và chủ sở hữu.
- Tag release bất biến được enforce bằng registry policy hoặc kiểm soát tương đương.
- Pipeline không ghi đè tag release đã tồn tại.
- Digest được lấy sau khi push và lưu trong hồ sơ build.
- Kiểm thử, scan và phê duyệt gắn với đúng digest.
- Development, staging và production promotion cùng artifact.
- Deployment record ghi digest thực tế đang chạy.
- Rollback tham chiếu digest cũ còn được retention.
- Pull policy của nền tảng phù hợp với chiến lược tag và digest.
- Quyền push, delete và cập nhật alias được giới hạn và audit.
- Registry retention và garbage collection không xóa nhầm artifact cần dùng.

## 16. Kết luận

Tag giúp con người nhận diện phiên bản và tổ chức quá trình phát hành, nhưng tag có thể được cập nhật để trỏ đến manifest khác. Tag SemVer cụ thể như 1.4.2 phù hợp để nhận diện release; tag commit/build giúp truy vết CI; alias như 1.4, 1, stable hoặc latest có thể di chuyển theo chính sách. Tên tag không tự bảo đảm tính bất biến, vì vậy cần enforce bằng quyền và policy của registry.

latest chỉ là một tag, không phải cam kết rằng image đang được tham chiếu là bản mới nhất đã kiểm thử hoặc bản production được phê duyệt. Khi tag thay đổi, các node pull ở thời điểm khác nhau có thể nhận digest khác nhau; cache và pull policy càng làm hành vi giữa các node khó đoán nếu chỉ dùng tag di động.

Với triển khai cần tái lập, hãy build một lần, lấy digest, kiểm thử và promotion cùng digest qua các môi trường. Lưu digest trong deployment record, giữ artifact theo retention policy và rollback bằng digest đã biết. Kết hợp quy ước tag rõ ràng, digest bất biến, quyền push tối thiểu, chữ ký/provenance và audit log sẽ giúp phân phối image có thể truy vết và kiểm soát hơn.
