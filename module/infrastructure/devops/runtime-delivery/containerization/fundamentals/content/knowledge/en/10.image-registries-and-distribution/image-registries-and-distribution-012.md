# Quản lý retention và phân biệt xóa tag với thu gom blob tại registry

Registry lưu trữ image để các máy build và môi trường chạy có thể phân phối, kéo về và triển khai theo digest hoặc tag. Khi số lượng image tăng, registry cần chính sách retention để loại bỏ phiên bản không còn cần thiết và kiểm soát dung lượng. Tuy nhiên, xóa một tag, xóa manifest và thu gom blob là những thao tác khác nhau. Xóa tag không nhất thiết giải phóng dung lượng; một blob layer có thể vẫn được nhiều image khác tham chiếu. Ngược lại, garbage collection (GC) có thể xóa dữ liệu không còn được tham chiếu và khiến digest cũ không thể pull lại.

Một quy trình retention an toàn phải xác định artifact nào cần giữ, bỏ tham chiếu nào trước, khi nào manifest được xóa và lúc nào registry được phép thu gom blob. Quy trình cũng cần tính đến tag phát hành, image đang triển khai, image dùng chung layer, manifest đa kiến trúc, chữ ký, SBOM, provenance, replication và khả năng rollback.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quản lý retention đúng giúp registry duy trì dung lượng hợp lý mà vẫn bảo toàn khả năng triển khai và khôi phục phiên bản.

## 1. Các đối tượng được lưu trong registry

Một OCI image không chỉ là một file nén duy nhất. Image được mô tả bởi manifest, config và các layer blob. Với image đa kiến trúc, một image index có thể trỏ đến nhiều manifest dành cho các nền tảng khác nhau.

Các thành phần thường gặp:

- **Tag:** tên tham chiếu dễ đọc, ví dụ 1.8.2, stable hoặc build-482. Tag có thể được di chuyển sang digest khác nếu registry và chính sách cho phép.
- **Digest:** định danh nội dung theo hàm băm, thường có dạng sha256:...; tham chiếu digest xác định nội dung bất biến.
- **Manifest:** tài liệu mô tả config và các layer của một image cụ thể.
- **Image index/manifest list:** tài liệu tham chiếu đến nhiều manifest, thường theo OS và kiến trúc CPU.
- **Config blob:** cấu hình image như môi trường, entrypoint, user, lịch sử và metadata.
- **Layer blob:** dữ liệu filesystem của image, được định danh bằng digest.
- **Artifact liên quan:** chữ ký, SBOM, provenance hoặc artifact khác có thể tham chiếu đến image subject.

Quan hệ khái quát:

~~~mermaid
flowchart TD
    T1[Tag 1.8.2] --> I[Image index]
    T2[Tag stable] --> I
    I --> M1[Manifest linux amd64]
    I --> M2[Manifest linux arm64]
    M1 --> C1[Config blob]
    M1 --> L1[Layer A]
    M1 --> L2[Layer B]
    M2 --> C2[Config blob]
    M2 --> L1
    M2 --> L3[Layer C]
    M1 -. subject/referrer .-> S[Signature hoặc SBOM]
~~~

Sơ đồ cho thấy nhiều tag có thể trỏ đến cùng index và nhiều manifest có thể dùng chung một layer. Artifact như chữ ký hoặc SBOM có thể gắn với digest image. Cấu trúc thực tế phụ thuộc loại image và cách registry lưu metadata.

### 1.1. Tag không phải bản sao image

Tag là một tên tham chiếu tới manifest hoặc image index. Khi gắn thêm tag cho cùng digest, registry không cần tạo bản sao đầy đủ của mọi layer. Ví dụ, hai tag release-1.8.2 và stable có thể cùng trỏ đến một digest. Xóa một tên tham chiếu không đồng nghĩa xóa toàn bộ nội dung mà tên đó từng chỉ tới.

Tag cũng có thể thay đổi theo thời gian. Nếu tag stable được cập nhật để trỏ sang digest mới, một client pull tag đó sau cập nhật sẽ nhận image mới. Các workload cần tính tái lập nên lưu digest đã triển khai thay vì chỉ lưu tag có thể thay đổi.

### 1.2. Blob có thể được dùng chung

Registry thường lưu blob theo digest nội dung. Nếu nhiều manifest tham chiếu cùng một layer digest, registry chỉ cần một bản blob vật lý trong vùng lưu trữ dùng chung. Xóa một image không có nghĩa layer đó đã không còn được sử dụng.

Ví dụ:

| Manifest | Các layer tham chiếu |
|---|---|
| orders:1.0 | A, B, C |
| orders:1.1 | A, B, D |
| reports:2.0 | A, E |

Nếu xóa orders:1.0, layer A và B vẫn được orders:1.1 tham chiếu; layer C có thể trở thành không còn được tham chiếu nếu không có manifest khác dùng nó. Registry chỉ có thể thu gom blob C sau khi xác định nó không còn reachable từ bất kỳ manifest hoặc artifact được giữ nào theo mô hình GC của registry.

## 2. Phân biệt xóa tag, xóa manifest và garbage collection

Ba thao tác có mục đích và tác động khác nhau:

| Thao tác | Đối tượng thay đổi | Kết quả thường thấy |
|---|---|---|
| Xóa tag hoặc bỏ tham chiếu tag | Tên tag trong registry | Tag không còn phân giải tới digest; manifest và blob có thể vẫn tồn tại |
| Xóa manifest | Tài liệu manifest hoặc index theo digest | Image reference không còn được phục vụ theo manifest đó; blob vẫn có thể còn trên storage |
| Garbage collection | Blob không còn được tham chiếu | Dữ liệu blob không còn reachable được thu hồi để giải phóng storage |

Tên gọi và khả năng của thao tác tag/manifest phụ thuộc sản phẩm registry. OCI Distribution API chuẩn cung cấp thao tác xóa manifest theo digest; không nên giả định mọi registry có một endpoint chuẩn để chỉ xóa riêng tag. Một số registry cung cấp giao diện hoặc API quản trị riêng để untag, xóa image theo tag hoặc xóa artifact.

### 2.1. Xóa tag không bảo đảm giải phóng dung lượng

Giả sử tag candidate-482 trỏ đến digest sha256:abc... và image đó chứa các layer A, B, C. Sau khi xóa tag, registry có thể vẫn lưu manifest và blob để hỗ trợ tham chiếu khác, chính sách untagged retention hoặc GC chạy sau đó.

Nếu manifest vẫn tồn tại và còn tham chiếu layer, các blob tương ứng vẫn cần được giữ. Nếu blob dùng chung với image khác, nó vẫn phải tồn tại kể cả khi manifest của image cũ bị xóa.

Vì vậy, số tag giảm không đồng nghĩa dung lượng storage giảm ngay. Dashboard của registry có thể hiển thị số artifact, số manifest và dung lượng blob theo các cách tính khác nhau.

### 2.2. Xóa manifest không nhất thiết xóa blob ngay

Khi manifest bị xóa, registry có thể loại bỏ một điểm tham chiếu đến config và layer. Blob chỉ trở thành ứng viên thu gom nếu không còn manifest hoặc đối tượng được GC nhận diện nào tham chiếu đến nó.

Một số registry giữ manifest không tag trong một khoảng thời gian; một số có chính sách giữ untagged artifact; một số hỗ trợ soft delete hoặc cơ chế khôi phục riêng. Cần đọc đúng tài liệu của sản phẩm và cấu hình registry đang vận hành.

### 2.3. GC không phải lệnh xóa image theo tên

Garbage collection là quá trình phân tích quan hệ tham chiếu trong storage rồi thu hồi các blob không còn được sử dụng. Nó thường không quyết định image nào nên được giữ theo nghiệp vụ. Quyết định retention phải được thực hiện trước, bằng cách quản lý tag hoặc manifest theo chính sách.

GC dựa trên trạng thái tham chiếu mà registry nhìn thấy tại thời điểm chạy. Nếu một blob bị đánh dấu không còn dùng nhưng sau đó có tiến trình khác tạo tham chiếu mới trong lúc GC đang quét, kết quả có thể không an toàn nếu registry không hỗ trợ GC online hoặc không được đưa vào chế độ chỉ đọc. Cần tuân thủ cơ chế khóa, read-only hoặc dừng ghi theo tài liệu registry.

## 3. Thiết kế chính sách retention

Retention là quy tắc xác định artifact nào phải giữ và artifact nào đủ điều kiện loại bỏ. Không nên chỉ dùng tuổi image làm tiêu chí duy nhất. Một image cũ có thể vẫn là phiên bản production đang chạy hoặc là điểm rollback cuối cùng; một image mới có thể chỉ là build thử nghiệm không còn giá trị.

Chính sách nên phân loại theo loại tag và vòng đời:

| Nhóm image | Ví dụ tag | Chính sách tham khảo |
|---|---|---|
| Release ổn định | 1.8.2, 1.8.1 | Giữ theo số phiên bản hoặc thời hạn hỗ trợ; bảo vệ bản đang triển khai |
| Kênh phát hành | stable, production | Không xóa khi còn được môi trường tham chiếu; cập nhật theo quy trình release |
| Nhánh phát triển | main, develop | Giữ một số build gần nhất hoặc thời hạn ngắn |
| Pull request | pr-482, review-91 | Giữ ngắn hạn sau khi PR đóng hoặc hết thời gian kiểm thử |
| Build CI tạm | build-482, sha-... | Giữ theo số lượng gần nhất hoặc số ngày phục vụ điều tra |
| Image nền nội bộ | base-jre-21, base-python | Giữ theo lịch hỗ trợ và dependency của các ứng dụng |
| Image có legal hold | incident-2026-04 | Bảo vệ đến khi có quyết định gỡ hold |

Các giá trị cụ thể cần được chọn theo tần suất release, thời gian rollback, yêu cầu audit, chi phí lưu trữ và nghĩa vụ lưu giữ của tổ chức.

### 3.1. Bảo vệ tag quan trọng

Một số tag cần được bảo vệ khỏi retention tự động:

- Tag hoặc digest đang được môi trường production tham chiếu.
- Phiên bản release trong thời gian hỗ trợ.
- Bản phát hành cần thiết cho rollback đã được phê duyệt.
- Image được giữ để điều tra sự cố hoặc đáp ứng yêu cầu audit.
- Image nền đang được nhiều dự án sử dụng.
- Image được tham chiếu bởi pipeline hoặc hệ thống triển khai chưa chuyển sang digest mới.

Không dựa hoàn toàn vào tên tag để nhận biết production. Tag stable có thể di chuyển; nên lấy danh sách digest đang được deployment sử dụng từ hệ thống triển khai hoặc inventory có thẩm quyền.

### 3.2. Kết hợp số lượng và tuổi

Retention có thể kết hợp:

- Giữ N phiên bản gần nhất.
- Giữ image trong ít nhất X ngày.
- Xóa build tạm khi nhánh hoặc pull request đã đóng.
- Bảo vệ release được đánh dấu keep hoặc legal hold.
- Loại artifact không còn thuộc bất kỳ kênh phát hành được hỗ trợ nào.

Ví dụ chính sách minh họa:

~~~text
Release tags:
  keep: 20 versions
  minimum age before deletion: 90 days
  protect: currently deployed digests and legal holds

Pull request tags:
  keep: 5 most recent builds per open pull request
  delete: 14 days after pull request is closed

Branch build tags:
  keep: 10 most recent successful builds per branch
  delete: older than 30 days unless pinned

Untagged manifests:
  retain for review: 7 days
  then eligible for manifest cleanup and later blob GC
~~~

Đây chỉ là ví dụ để thiết kế chính sách. Registry có thể không hỗ trợ đầy đủ các điều kiện trên trong một rule duy nhất; khi đó cần phối hợp lifecycle policy, automation và bước phê duyệt.

### 3.3. Xác định thời gian rollback

Thời gian giữ image phải dài hơn hoặc bằng khoảng thời gian mà tổ chức cam kết có thể rollback. Cần tính cả:

- Thời gian phát hiện lỗi sau release.
- Thời gian điều tra và phê duyệt rollback.
- Thời gian triển khai lại trên môi trường có sự cố.
- Thời gian phục hồi registry hoặc vùng lưu trữ.
- Khoảng thời gian audit hoặc kiểm toán cần truy xuất artifact.

Nếu deployment dùng digest nhưng retention xóa digest đó trước khi kết thúc thời gian rollback, hệ thống có thể không pull được image để khôi phục. Vì vậy, retention phải được đối chiếu với deployment inventory và chính sách hỗ trợ phiên bản.

## 4. Vòng đời từ tag đến blob

Một quy trình dọn dẹp registry thường có các giai đoạn:

1. Xác định tag hoặc artifact hết hạn theo chính sách retention.
2. Bỏ tham chiếu tag hoặc xóa manifest theo cơ chế registry hỗ trợ.
3. Để manifest untagged trong thời gian grace period nếu cần rollback hoặc điều tra.
4. Xóa manifest không còn cần thiết theo chính sách.
5. Chạy GC để đánh dấu và thu gom blob không còn được tham chiếu.
6. Đo lại dung lượng storage và lưu audit log.

Luồng khái quát:

~~~mermaid
flowchart TD
    A[Đánh giá retention] --> B[Chọn tag hoặc artifact hết hạn]
    B --> C[Bỏ tag hoặc xóa tham chiếu]
    C --> D[Grace period và kiểm tra phụ thuộc]
    D --> E[Xóa manifest không còn cần giữ]
    E --> F[GC đánh dấu blob còn reachable]
    F --> G[Thu gom blob không còn tham chiếu]
    G --> H[Đo dung lượng và lưu audit]
~~~

Một số registry gộp hoặc tự động hóa nhiều giai đoạn. Sơ đồ thể hiện logic chung; thứ tự thao tác cụ thể phải theo tài liệu sản phẩm.

### 4.1. Vì sao cần grace period?

Grace period tạo khoảng thời gian giữa lúc artifact bị loại khỏi danh sách tag hoạt động và lúc dữ liệu bị thu gom vĩnh viễn. Trong khoảng đó, nhóm vận hành có thể phát hiện một tag bị xóa nhầm, kiểm tra deployment còn tham chiếu digest hay không và khôi phục tham chiếu nếu registry hỗ trợ.

Grace period không thay thế backup. Khi blob đã bị GC thu gom và không còn bản sao trong replication hoặc backup, việc khôi phục có thể không thực hiện được.

### 4.2. Không chạy retention dựa trên tag pattern đơn giản

Một rule như xóa mọi tag không khớp regex release có thể vô tình xóa:

- Tag production hoặc stable.
- Tag dùng trong pipeline đang chạy.
- Tag của image nền dùng chung.
- Tag có ký hiệu hoặc định dạng khác với quy ước cũ.
- Tag giữ artifact điều tra sự cố.

Trước khi áp dụng, cần kiểm tra danh sách kết quả dự kiến, đối chiếu digest đang triển khai, và lưu snapshot hoặc báo cáo danh sách sẽ bị tác động.

## 5. Xóa tag và manifest qua API

OCI Distribution API và các registry tương thích cung cấp cách tham chiếu manifest bằng tag hoặc digest. Một client có thể dùng HEAD để lấy digest của manifest mà tag hiện tại phân giải đến:

~~~bash
curl --head \
  -H "Accept: application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json" \
  https://registry.example.com/v2/team/orders/manifests/1.8.2
~~~

Registry có thể trả header Docker-Content-Digest. Digest đó định danh manifest hoặc image index được tag tham chiếu tại thời điểm truy vấn. Cần xác minh media type và quyền truy cập trước khi thực hiện xóa.

OCI Distribution API định nghĩa xóa manifest theo digest, ví dụ:

~~~bash
curl --request DELETE \
  -H "Authorization: Bearer $REGISTRY_TOKEN" \
  https://registry.example.com/v2/team/orders/manifests/sha256:0123456789abcdef...
~~~

Đây là ví dụ minh họa; token phải được cấp an toàn và digest phải là giá trị đầy đủ đã được xác minh. Không copy lệnh với digest rút gọn hoặc token mẫu để chạy trong production.

Một số điểm cần lưu ý:

- API chuẩn tập trung vào xóa manifest theo digest; thao tác chỉ bỏ một tag có thể cần API quản trị riêng của registry.
- Xóa manifest theo digest có thể ảnh hưởng mọi tag đang tham chiếu đến manifest đó tùy cách registry quản lý tag link.
- Registry có thể tắt quyền xóa hoặc yêu cầu bật cấu hình deletion.
- Manifest index đa kiến trúc có thể tham chiếu các manifest con; cần hiểu đối tượng đang xóa là index hay manifest nền tảng.
- Việc xóa manifest không bảo đảm blob được thu gom ngay.

Không tự động xóa digest chỉ vì một tag đã hết hạn. Hãy kiểm tra xem digest đó còn tag khác, deployment đang chạy, manifest index hoặc artifact liên quan nào tham chiếu hay không.

## 6. Garbage collection và cơ chế mark-and-sweep

Nhiều registry dùng biến thể của thuật toán mark-and-sweep:

1. **Mark:** bắt đầu từ các đối tượng gốc còn được giữ, duyệt manifest và các descriptor để đánh dấu blob có thể truy cập.
2. **Sweep:** xác định blob không được đánh dấu và xóa chúng khỏi storage.

Các đối tượng gốc và cách duyệt phụ thuộc implementation. Registry có thể xét tag, manifest, index, artifact referrer, upload chưa hoàn tất hoặc metadata nội bộ. Không nên tự giả định một registry chỉ đánh dấu layer blob mà bỏ qua các loại artifact khác.

### 6.1. Blob dùng chung chỉ được thu gom khi không còn tham chiếu

Nếu layer A được nhiều manifest sử dụng, A vẫn được đánh dấu reachable khi chỉ một manifest bị xóa. Chỉ khi tất cả tham chiếu hợp lệ đến A không còn và GC xác định A không cần thiết, blob mới trở thành ứng viên sweep.

Do đó, dung lượng giải phóng có thể nhỏ hơn tổng kích thước các image đã xóa. Một số layer lớn được chia sẻ giữa hàng trăm image vẫn cần giữ lại.

### 6.2. Untagged manifest và unreferenced blob không giống nhau

Manifest không có tag có thể vẫn tồn tại trong registry. Nếu manifest đó vẫn được lưu và được GC coi là đối tượng gốc, các blob nó tham chiếu vẫn được giữ. Một số registry có tùy chọn hoặc retention rule riêng để xóa manifest untagged.

Blob không còn được tham chiếu là đối tượng khác: nó có thể không còn được bất kỳ manifest được giữ nào dùng đến và có thể bị GC thu gom. Vì thế, “untagged” không đồng nghĩa “đã an toàn để xóa blob”.

### 6.3. Registry phải kiểm soát ghi trong lúc GC

Một số công cụ GC yêu cầu registry dừng ghi hoặc chuyển sang read-only. Nếu registry tiếp tục nhận push, tag update hoặc manifest upload trong khi GC quét, trạng thái tham chiếu có thể thay đổi giữa hai giai đoạn mark và sweep.

Chỉ chạy GC theo cơ chế được registry hỗ trợ. Có thể cần:

- Dừng tiến trình registry hoặc đưa nó vào chế độ read-only.
- Tạm dừng push và các pipeline publish.
- Chờ upload đang diễn ra hoàn tất hoặc hết hạn.
- Chạy GC theo phiên bản công cụ tương ứng.
- Khởi động lại hoặc đưa registry về chế độ ghi sau khi GC hoàn tất.

Với registry hỗ trợ online GC, vẫn cần tuân thủ locking, concurrency và grace period mà sản phẩm quy định.

## 7. Ví dụ với Docker Distribution Registry

Docker Distribution Registry hỗ trợ xóa manifest theo digest khi cấu hình cho phép deletion. Việc thu gom blob được thực hiện bằng lệnh garbage-collect của registry. Cơ chế và tùy chọn có thể thay đổi theo phiên bản, nên phải đọc tài liệu đúng phiên bản đang chạy.

### 7.1. Bật quyền xóa

Trong file cấu hình registry, tính năng storage deletion cần được bật. Ví dụ cấu hình YAML:

~~~yaml
storage:
  delete:
    enabled: true
~~~

Đây là đoạn cấu hình minh họa cho Distribution Registry. Cần đặt trong cấu trúc cấu hình phù hợp và xác nhận registry đã nạp cấu hình mới. Không sửa file cấu hình đang chạy mà không kiểm soát rollout.

### 7.2. Xóa manifest bằng digest

Trước khi xóa, truy vấn tag để lấy Docker-Content-Digest, sau đó dùng API DELETE với digest. Phải xác nhận digest không còn được tag quan trọng hoặc deployment nào sử dụng. Distribution Registry không nên được xem như có một API tag-delete độc lập theo chuẩn OCI; thao tác manifest deletion có thể ảnh hưởng các tag tham chiếu cùng manifest theo implementation.

### 7.3. Chạy garbage collection

Với Distribution Registry, quy trình GC truyền thống cần registry ngừng ghi hoặc ở chế độ read-only để tránh xóa blob vừa được tham chiếu. Một lệnh minh họa:

~~~bash
registry garbage-collect --dry-run /etc/docker/registry/config.yml
~~~

Nếu phiên bản công cụ hỗ trợ dry-run, dùng nó trước để xem blob dự kiến được thu gom. Sau khi kiểm tra kết quả, thực hiện GC thật theo quy trình bảo trì:

~~~bash
registry garbage-collect /etc/docker/registry/config.yml
~~~

Các lệnh trên minh họa cú pháp thường gặp; đường dẫn binary, file cấu hình và tùy chọn phải phù hợp với phiên bản cài đặt. Một số phiên bản có tùy chọn xử lý untagged manifest riêng. Không bật tùy chọn xóa untagged nếu chưa hiểu tác động đến rollback, signature, SBOM và các đối tượng phụ thuộc.

Sau GC, kiểm tra log registry, khả năng pull image còn được giữ và số liệu storage. Nếu registry dùng object storage, dung lượng hiển thị có thể cập nhật chậm do cơ chế listing, lifecycle hoặc đo lường của nhà cung cấp.

## 8. Registry managed và chính sách retention của nhà cung cấp

Các registry managed thường cung cấp lifecycle policy hoặc retention rule riêng. Chính sách có thể xóa image theo tag prefix, tuổi, số image mới nhất, trạng thái untagged hoặc các tiêu chí khác. Nhà cung cấp có thể thực hiện manifest cleanup và blob GC ở tầng dịch vụ mà người dùng không trực tiếp điều khiển.

Khi dùng registry managed:

- Đọc rõ rule áp dụng cho tag hay toàn bộ image digest.
- Kiểm tra image có nhiều tag và hành vi khi xóa một tag.
- Xác định retention rule có bảo vệ tag bất biến hay không.
- Kiểm tra thời gian trễ từ lúc xóa đến lúc dung lượng quota giảm.
- Xác định có soft delete, recovery window hoặc backup hay không.
- Kiểm tra ảnh hưởng đến replication, cross-region copy và pull-through cache.
- Dùng chế độ preview hoặc báo cáo dry-run nếu sản phẩm hỗ trợ.

Không nên suy luận rằng dashboard giảm số image có nghĩa blob storage đã được thu gom. Dùng chỉ số storage thực tế, báo cáo GC và tài liệu của nhà cung cấp để xác nhận.

## 9. OCI artifacts, signature và SBOM

Image hiện đại thường đi kèm artifact phục vụ bảo mật và supply chain:

- Chữ ký xác nhận nguồn gốc image.
- SBOM mô tả package và thành phần.
- Provenance mô tả quy trình build và nguồn đầu vào.
- Attestation cho kết quả kiểm tra hoặc chính sách.

OCI artifacts có thể tham chiếu image bằng subject digest hoặc quan hệ referrer. Nếu xóa image subject nhưng giữ signature/SBOM, registry có thể xử lý các artifact này theo quy tắc riêng. Nếu GC không nhận diện đúng quan hệ referrer hoặc retention xóa artifact trước, metadata phục vụ xác minh có thể bị mất.

Chính sách retention nên quyết định:

1. Artifact bảo mật có được giữ cùng vòng đời image subject hay không.
2. Chữ ký và provenance cần giữ trong bao lâu để phục vụ audit.
3. Có cần giữ SBOM của các bản phát hành đã triển khai hoặc đã bị thu hồi hay không.
4. Registry có hỗ trợ referrer-aware retention và GC hay cần quy trình bổ sung.
5. Artifact có được lưu ở hệ thống riêng ngoài registry hay không.

Không chỉ xóa tag image rồi cho rằng mọi metadata liên quan sẽ tự được giữ hoặc tự bị xóa đúng. Hãy xác minh hành vi cụ thể của registry và công cụ ký/scan đang dùng.

## 10. Retention trong môi trường nhiều registry và replication

Một image có thể được sao chép giữa registry trung tâm, registry vùng, cache gần cluster và registry phục vụ disaster recovery. Xóa artifact ở một nơi không nhất thiết xóa bản sao ở nơi khác; ngược lại, replication có thể truyền thao tác xóa hoặc không tùy chính sách.

Trước khi áp dụng retention:

- Liệt kê registry nguồn và đích có bản sao của image.
- Xác định registry nào là nguồn chuẩn và nơi nào chỉ là cache.
- Kiểm tra replication có đồng bộ deletion, tag mutation và artifact referrers hay không.
- Giữ đủ image ở vùng DR để đáp ứng thời gian khôi phục.
- Kiểm tra pipeline pull có thể chuyển sang registry dự phòng hay không.
- Tránh xóa đồng thời mọi bản sao của digest còn cần cho rollback.

Với pull-through cache, dữ liệu cache có thể được tải lại từ upstream nếu còn tồn tại và chính sách cho phép. Tuy nhiên, không nên xem cache là bản lưu trữ release có bảo đảm; image nguồn có thể đã bị xóa hoặc upstream có thể không truy cập được.

## 11. Đo hiệu quả sau retention và GC

Sau khi chạy retention hoặc GC, cần đánh giá cả số lượng đối tượng và dung lượng thực tế:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Số tag | Có bao nhiêu tên tham chiếu còn lại? |
| Số manifest/index | Bao nhiêu image descriptor còn được lưu? |
| Số untagged manifest | Có bao nhiêu manifest không còn tag nhưng chưa bị xóa? |
| Số blob | Registry đang quản lý bao nhiêu blob? |
| Storage bytes | Dung lượng vật lý hoặc logical storage đã giảm bao nhiêu? |
| Shared blob ratio | Bao nhiêu dữ liệu còn được dùng chung? |
| Pull success | Image đang được giữ có pull thành công không? |
| Deployment references | Có digest đang chạy nào bị retention tác động không? |

Không dùng tổng kích thước các image hiển thị trong danh sách tag để ước lượng dung lượng sẽ giải phóng. Layer dùng chung có thể bị tính lặp trong tổng logic. Storage thực tế phụ thuộc blob duy nhất, compression, replication, deduplication và cơ chế object storage.

Một số hệ thống lưu object đã xóa trong soft-delete hoặc versioning của object storage. Khi đó, GC ở registry có thể xóa tham chiếu logic nhưng dung lượng vật lý hoặc chi phí lưu trữ chỉ giảm sau khi lifecycle của object storage hoàn tất.

### 11.1. So sánh trước và sau

Ghi nhận baseline trước khi chạy retention:

- Thời điểm đo và registry/project/repository.
- Số tag, manifest và untagged manifest.
- Dung lượng storage và cách đo.
- Danh sách digest đang triển khai hoặc được bảo vệ.
- Các artifact liên quan như signature và SBOM.

Sau khi chạy, lấy lại cùng chỉ số và cùng phạm vi. Nếu dung lượng không giảm như dự kiến, kiểm tra blob dùng chung, manifest untagged còn giữ, replication, soft delete, object storage lifecycle và độ trễ cập nhật metrics.

## 12. Quy trình retention an toàn

Một quy trình vận hành có thể chia thành các giai đoạn:

### Giai đoạn 1: Lập danh sách ứng viên

1. Đọc chính sách retention đã phê duyệt.
2. Liệt kê tag, digest, thời điểm tạo, lần pull gần nhất nếu có và repository.
3. Đối chiếu digest với deployment inventory, release record và rollback window.
4. Đánh dấu artifact có legal hold, incident hold hoặc yêu cầu audit.
5. Xác định signature, SBOM và provenance cần giữ.

### Giai đoạn 2: Preview và phê duyệt

1. Tạo báo cáo danh sách tag hoặc manifest dự kiến bị loại.
2. Kiểm tra các tag nhiều tên cùng trỏ đến một digest.
3. Kiểm tra manifest index và các manifest nền tảng.
4. Ước tính blob có thể trở thành không còn tham chiếu; không cộng lặp layer dùng chung.
5. Cho chủ sở hữu service xác nhận các digest không còn cần thiết.
6. Lưu báo cáo và người phê duyệt.

### Giai đoạn 3: Bỏ tham chiếu và xóa manifest

1. Xóa hoặc untag theo API được registry hỗ trợ.
2. Xóa manifest theo digest khi chính sách yêu cầu và đã xác minh các tham chiếu.
3. Giữ grace period theo quy định.
4. Theo dõi lỗi pull hoặc pipeline cho các artifact còn được giữ.

### Giai đoạn 4: Thu gom blob

1. Kiểm tra điều kiện GC của registry.
2. Chuyển registry sang read-only hoặc tạm dừng ghi nếu implementation yêu cầu.
3. Chạy preview/dry-run nếu có.
4. Chạy GC theo quy trình bảo trì và phiên bản công cụ đã xác nhận.
5. Khôi phục chế độ hoạt động và kiểm tra registry health.

### Giai đoạn 5: Xác minh và audit

1. Pull thử các digest quan trọng còn được giữ.
2. Kiểm tra image đang chạy và khả năng rollback.
3. Đo lại dung lượng storage, số blob và manifest.
4. Lưu log thao tác, danh sách digest, người thực hiện và thời điểm.
5. Cập nhật dashboard hoặc báo cáo retention.

## 13. Các rủi ro thường gặp

**Xóa tag production do pattern quá rộng.** Một rule retention có thể khớp tag quan trọng. Dùng preview, protected tags và đối chiếu deployment inventory trước khi áp dụng.

**Giả định xóa tag sẽ giải phóng dung lượng.** Manifest và blob có thể vẫn còn. Phân biệt tag deletion, manifest deletion và GC.

**Xóa manifest đang được nhiều tag sử dụng.** Một thao tác theo digest có thể ảnh hưởng tất cả tag tham chiếu đến manifest theo implementation. Kiểm tra mọi tham chiếu trước khi xóa.

**GC trong lúc registry đang nhận push.** Tham chiếu có thể thay đổi trong lúc quét. Dùng read-only, maintenance window hoặc cơ chế online GC được hỗ trợ.

**Xóa layer dùng chung.** Blob chỉ được thu gom khi không còn tham chiếu hợp lệ. Không tự xóa file blob trong storage bằng script ngoài cơ chế registry.

**Xóa image nhưng bỏ quên chữ ký và SBOM.** Artifact liên quan có thể cần cho audit và xác minh. Định nghĩa vòng đời cho referrers cùng image subject.

**Retention ngắn hơn rollback window.** Deployment có thể không pull được digest cũ khi cần phục hồi. Bảo vệ image đang triển khai và các bản release trong thời gian hỗ trợ.

**Cho rằng GC xong là quota giảm ngay.** Object storage versioning, replication và metrics có thể làm dung lượng cập nhật chậm. Xác minh ở lớp lưu trữ thực tế.

**Dùng lệnh GC của phiên bản khác.** Cú pháp, tùy chọn và điều kiện an toàn thay đổi theo registry. Kiểm tra phiên bản và tài liệu trước khi chạy.

## 14. Checklist thiết kế retention

- Chính sách phân biệt release, branch build, pull request, CI tạm và image nền.
- Digest đang được triển khai, rollback hoặc giữ để audit được bảo vệ.
- Tag bất biến và tag có thể di chuyển được xử lý theo đúng vai trò.
- Có preview/dry-run hoặc báo cáo danh sách ứng viên trước khi xóa.
- Xác định rõ thao tác là untag, manifest delete hay blob GC.
- Đã kiểm tra tag khác cùng trỏ đến digest và layer dùng chung.
- Manifest index đa kiến trúc và manifest nền tảng được hiểu đúng.
- Signature, SBOM, provenance và referrers có chính sách retention tương ứng.
- Grace period đủ cho điều tra và rollback.
- GC chạy theo cơ chế concurrency/read-only được registry hỗ trợ.
- Registry backup, replication và disaster recovery đã được xem xét.
- Có số liệu trước/sau về tag, manifest, blob và storage.
- Có audit log, chủ sở hữu, người phê duyệt và cách phục hồi nếu có.

## 15. Nguyên tắc kết luận

Retention quyết định artifact nào còn cần thiết; xóa tag bỏ một tên tham chiếu; xóa manifest loại một tài liệu image theo digest; garbage collection thu hồi blob không còn được tham chiếu. Ba bước này có thể liên quan trong một quy trình nhưng không thể xem là một thao tác duy nhất. Layer dùng chung phải tiếp tục tồn tại khi còn manifest hợp lệ tham chiếu đến nó, và artifact bảo mật như chữ ký hoặc SBOM cần được xem xét cùng image subject.

Hãy xây dựng retention theo vòng đời phát hành, rollback và audit; preview danh sách trước khi xóa; tuân thủ điều kiện GC của registry; rồi xác minh dung lượng và khả năng pull các image còn được giữ. Quy trình có kiểm soát giúp registry giảm dữ liệu dư thừa mà không làm mất image cần cho triển khai, điều tra hoặc khôi phục.
