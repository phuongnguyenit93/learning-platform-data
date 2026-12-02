# Phân biệt nhãn có thể đổi với danh tính nội dung bất biến

Khi một artifact được đưa vào registry, đội phát triển thường gắn cho nó một nhãn dễ đọc như **latest**, **1.4.0**, **stable** hoặc mã build. Nhãn giúp con người tìm và chọn phiên bản thuận tiện, nhưng trong nhiều registry, nhãn có thể được chuyển sang trỏ đến nội dung khác. Nếu quy trình triển khai chỉ ghi lại nhãn, cùng một cấu hình có thể tải những nội dung khác nhau ở các thời điểm hoặc môi trường khác nhau.

Để triển khai có thể kiểm chứng và khôi phục chính xác, cần phân biệt **nhãn (tag)** với **danh tính nội dung (content digest)**. Tag là tên tham chiếu có thể thay đổi theo chính sách của registry. Digest là mã băm được tính từ nội dung manifest hoặc image index, giúp xác định chính xác nội dung artifact. Tag hữu ích cho việc tìm kiếm và quản lý phiên bản; digest phù hợp để ghi nhận và triển khai một artifact cụ thể.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, sự phân biệt này là nền tảng để quản lý artifact xuyên suốt CI/CD: build một lần, kiểm tra, đưa cùng artifact qua staging và production, xác minh nội dung thực sự đang chạy, rồi có thể quay lại đúng phiên bản đã được phê duyệt.

## 1. Artifact, tag và digest

### Artifact là gì?

Artifact triển khai là đầu ra được tạo ra từ quy trình build và được dùng để phát hành phần mềm. Tùy công nghệ, artifact có thể là container image, gói ứng dụng, thư viện, binary, archive hoặc bundle frontend. Artifact thường được lưu trong một kho chuyên dụng như container registry, package registry hoặc artifact repository.

Với container image, một artifact thường bao gồm:

- Các lớp filesystem chứa thư viện, runtime và tệp ứng dụng.
- Cấu hình image như user mặc định, entrypoint và command.
- Manifest mô tả các thành phần cấu thành image.
- Với image đa kiến trúc, một image index có thể tham chiếu đến manifest riêng cho từng nền tảng CPU và hệ điều hành.

Artifact cần được định danh rõ ràng để pipeline, người vận hành và hệ thống triển khai cùng nói về một nội dung. Nếu chỉ biết tên dự án hoặc tag mà không biết nội dung thực tế, việc kiểm toán và tái tạo lần phát hành sẽ khó tin cậy.

### Tag là nhãn tham chiếu

Tag là một tên dễ đọc gắn với một manifest hoặc image index trong repository. Ví dụ:

~~~text
registry.example.com/orders-api:1.4.0
registry.example.com/orders-api:stable
registry.example.com/orders-api:latest
registry.example.com/orders-api:build-20261202.15
~~~

Tag thường được dùng để biểu thị phiên bản sản phẩm, kênh phát hành, trạng thái hoặc mã build. Nó giúp con người nhận biết mục đích của artifact mà không phải đọc một chuỗi digest dài.

Trong nhiều registry, tag là một tham chiếu có thể cập nhật. Khi đẩy image mới với cùng tên tag, registry có thể chuyển tag đó sang manifest mới. Chẳng hạn, **stable** hôm nay trỏ đến image A nhưng sau lần phát hành tiếp theo có thể trỏ đến image B. Tag **1.4.0** cũng có thể bị ghi đè nếu registry không áp dụng chính sách ngăn ghi đè.

Vì vậy, tên tag trông giống số phiên bản không tự động khiến nó bất biến. Tính bất biến phải được bảo đảm bằng chính sách của registry và quy trình phát hành, không thể suy ra chỉ từ cách đặt tên.

### Digest là danh tính dựa trên nội dung

Digest là giá trị băm mật mã được tính từ nội dung được định danh. Với container image theo chuẩn OCI, digest thường có dạng:

~~~text
sha256:4d3f...<hex-digest>
~~~

Tham chiếu đầy đủ có thể viết như sau:

~~~text
registry.example.com/orders-api@sha256:4d3f...<hex-digest>
~~~

Nếu nội dung manifest hoặc image index thay đổi, digest tương ứng cũng thay đổi. Khi client yêu cầu image theo digest, registry phải cung cấp nội dung khớp với digest đó; client có thể xác minh tính toàn vẹn bằng cách tính lại mã băm. Digest vì thế xác định nội dung cụ thể thay vì một tên có thể được chuyển hướng.

Với OCI image, manifest mô tả config và các layer bằng digest của từng thành phần. Image index có thể mô tả tập hợp manifest cho nhiều nền tảng. Digest của index xác định tập hợp tham chiếu đa kiến trúc; digest của một manifest nền tảng xác định image cho nền tảng cụ thể đó.

Digest không phải là chữ ký và cũng không chứng minh ai đã tạo artifact. Nó giúp xác định nội dung và kiểm tra tính toàn vẹn. Muốn xác minh nguồn gốc hoặc người phát hành, cần kết hợp chữ ký, provenance, quyền registry và chính sách xác minh.

## 2. So sánh tag và digest

| Tiêu chí | Tag | Digest |
| --- | --- | --- |
| Cách biểu diễn | Tên dễ đọc như 1.4.0, stable, latest | Mã băm như sha256:... |
| Ý nghĩa | Nhãn tham chiếu đến manifest hoặc image index | Danh tính dựa trên nội dung được băm |
| Khả năng thay đổi | Có thể được chuyển sang nội dung khác nếu registry cho phép | Thay đổi nội dung sẽ tạo digest khác |
| Dễ đọc với con người | Cao | Thấp hơn |
| Dùng cho triển khai tái lập | Không đủ nếu tag có thể bị di chuyển | Phù hợp để pin chính xác nội dung |
| Dùng cho kênh phát hành | Thuận tiện, ví dụ candidate, stable | Không biểu thị ý nghĩa nghiệp vụ |
| Xác minh nội dung | Cần phân giải tag rồi kiểm tra digest nhận được | Có thể kiểm tra trực tiếp nội dung với digest |
| Phạm vi bảo đảm | Phụ thuộc chính sách và quyền ghi tag của registry | Bảo đảm định danh nội dung; không tự chứng minh nguồn gốc hoặc tính an toàn |

Có thể dùng tag để tìm artifact và digest để khóa nội dung đã chọn. Hai loại định danh bổ sung cho nhau, nhưng không thay thế vai trò của nhau.

## 3. Vì sao tag có thể đổi gây rủi ro triển khai?

Giả sử pipeline triển khai cấu hình:

~~~yaml
image: registry.example.com/orders-api:stable
~~~

Ở lần triển khai đầu, **stable** trỏ đến digest A. Một tuần sau, nhóm build đẩy image mới và registry chuyển **stable** sang digest B. Khi một node mới được tạo hoặc một môi trường khác triển khai lại manifest trên, nó có thể tải digest B. Hai môi trường cùng khai báo **stable** nhưng đang chạy hai nội dung khác nhau.

Điều này gây ra một số vấn đề:

- **Không tái lập được:** chạy lại cùng pipeline hoặc manifest không bảo đảm nhận cùng artifact như lần trước.
- **Khó điều tra sự cố:** log chỉ ghi **stable** không cho biết chính xác binary hoặc image nào đã chạy tại thời điểm lỗi.
- **Rollback thiếu chính xác:** triển khai lại tag cũ có thể tải nội dung mới nếu tag đã bị di chuyển.
- **Sai khác giữa môi trường:** staging có thể kiểm thử digest A trong khi production nhận digest B.
- **Cache gây nhầm lẫn:** node có thể giữ image cũ theo chính sách pull hoặc cache, trong khi node khác tải nội dung mới từ cùng tag.
- **Rủi ro chuỗi cung ứng:** người có quyền ghi tag có thể thay nội dung mà không thay đổi tên tham chiếu trong cấu hình.

Đặt tên tag theo semantic version hoặc ngày build giúp dễ quản lý hơn, nhưng vẫn cần chính sách ngăn ghi đè nếu muốn coi tag là bất biến. Với môi trường production, tham chiếu bằng digest giúp giảm sự không chắc chắn về nội dung được triển khai.

## 4. Tag bất biến và digest bất biến

Một số registry hỗ trợ chính sách **immutable tags**. Khi bật chính sách này, một tag đã được tạo có thể bị cấm ghi đè hoặc chuyển sang manifest khác. Cơ chế này hữu ích để bảo vệ các tag phát hành như **1.4.0** hoặc **release-2026-12**.

Tuy nhiên, tag bất biến là một quy tắc quản trị ở registry. Cần xác định rõ:

- Registry áp dụng chính sách cho repository nào và tag pattern nào?
- Người dùng hoặc pipeline nào có quyền ghi, xóa hoặc thay đổi tag?
- Có ngoại lệ cho tag tạm như **ci-latest** hoặc **branch-main** không?
- Hành vi khi cố ghi đè tag đã tồn tại là từ chối, cảnh báo hay cho phép theo quyền đặc biệt?
- Chính sách có được áp dụng đồng nhất trên registry chính và các registry mirror không?

Digest có đặc tính định danh nội dung theo mã băm, nhưng điều đó không có nghĩa artifact sẽ luôn còn tồn tại trên registry. Quản trị viên vẫn có thể xóa manifest hoặc layer, registry có thể áp dụng chính sách retention, hoặc dịch vụ lưu trữ có thể gặp sự cố. Vì vậy, tính bất biến về danh tính cần đi cùng tính sẵn sàng và khả năng lưu giữ artifact.

Một quy trình vững chắc thường kết hợp:

1. Tag dễ đọc, có quy ước rõ ràng.
2. Chính sách immutable tag cho các nhãn phát hành quan trọng.
3. Digest được ghi nhận ngay sau khi push thành công.
4. Cấu hình production tham chiếu digest.
5. Quyền ghi/xóa registry được giới hạn và audit.
6. Chính sách retention bảo đảm artifact còn tồn tại trong thời gian cần rollback hoặc kiểm toán.

## 5. Quy trình build và định danh artifact

Một pipeline có thể tạo tag phục vụ tra cứu, đẩy artifact lên registry, lấy digest do registry xác nhận và lưu digest vào metadata của lần build.

Ví dụ, một image được gắn cả tag phiên bản và tag build:

~~~bash
docker build \
  -t registry.example.com/orders-api:1.4.0 \
  -t registry.example.com/orders-api:build-20261202.15 \
  .

docker push registry.example.com/orders-api:1.4.0
docker push registry.example.com/orders-api:build-20261202.15
~~~

Sau khi push, pipeline cần lấy digest từ kết quả push hoặc truy vấn registry. Công cụ **docker buildx imagetools inspect** có thể hiển thị thông tin manifest hoặc image index:

~~~bash
docker buildx imagetools inspect registry.example.com/orders-api:1.4.0
~~~

Giả sử registry trả về digest:

~~~text
sha256:4d3f...<hex-digest>
~~~

Pipeline ghi lại tham chiếu:

~~~text
registry.example.com/orders-api@sha256:4d3f...<hex-digest>
~~~

Giá trị này nên được lưu trong build metadata hoặc release record cùng với:

- Tên repository và tag phục vụ tra cứu.
- Digest của manifest hoặc image index.
- Commit nguồn và mã lần chạy pipeline.
- Phiên bản công cụ build, thông tin dependency và build parameters quan trọng.
- Kết quả kiểm thử, quét bảo mật và SBOM nếu quy trình tạo SBOM.
- Chữ ký hoặc provenance gắn với digest, nếu hệ thống hỗ trợ.

Không nên tự tạo digest bằng cách băm một file archive không liên quan rồi dùng nó thay digest do registry công bố. Cần sử dụng đúng digest của manifest hoặc image index mà registry phân phối.

## 6. Triển khai cùng một digest qua nhiều môi trường

Một nguyên tắc hữu ích của CI/CD là **build một lần, promote cùng artifact**. Pipeline build image một lần, kiểm thử và quét image, sau đó đưa chính digest đã được phê duyệt qua staging và production. Cấu hình môi trường có thể khác nhau, nhưng artifact ứng dụng phải được giữ nguyên.

~~~mermaid
flowchart TD
    A["Source commit"] --> B["Build image"]
    B --> C["Push image và nhận digest"]
    C --> D["Test và scan theo digest"]
    D --> E{"Đạt điều kiện phát hành?"}
    E -- "Không" --> F["Dừng pipeline và xử lý"]
    E -- "Có" --> G["Promote digest sang staging"]
    G --> H["Kiểm thử staging"]
    H --> I{"Được phê duyệt?"}
    I -- "Không" --> F
    I -- "Có" --> J["Deploy cùng digest lên production"]
    J --> K["Xác minh sau phát hành"]
~~~

Ví dụ manifest triển khai production tham chiếu trực tiếp digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...<hex-digest>
          ports:
            - containerPort: 3000
~~~

Trong thực tế, chuỗi digest phải là giá trị đầy đủ do registry trả về; phần rút gọn trong ví dụ chỉ để minh họa. Pipeline nên cập nhật manifest hoặc tham số triển khai bằng digest thực, rồi lưu lại cấu hình đã áp dụng.

Khi promote từ staging sang production, pipeline không build lại image. Nó thay đổi trạng thái phê duyệt hoặc cấu hình triển khai để cùng digest được dùng ở môi trường đích. Điều này giúp kết quả staging có liên hệ trực tiếp với nội dung được đưa lên production.

## 7. Xác minh artifact thực sự đang chạy

Sau khi triển khai, cần kiểm tra nội dung mà nền tảng thực thi đã tải. Chỉ đọc manifest đầu vào là chưa đủ vì rollout có thể chưa hoàn tất, một số pod cũ vẫn đang chạy hoặc một node gặp lỗi kéo image.

Các bước xác minh thường gồm:

1. Kiểm tra cấu hình workload đang tham chiếu digest mong muốn.
2. Kiểm tra số replica mới đã sẵn sàng và số replica cũ đã được thay thế.
3. Kiểm tra trạng thái image được runtime báo cáo cho từng container.
4. Xác minh log, metric và các giao dịch nghiệp vụ sau khi chuyển lưu lượng.
5. Ghi nhận digest, môi trường, thời điểm triển khai và kết quả xác minh trong release record.

Trong Kubernetes, có thể xem image được khai báo và trạng thái pod:

~~~bash
kubectl get deployment orders-api -o yaml
kubectl get pods -l app=orders-api
kubectl describe pod <pod-name>
~~~

Phần **Image** thể hiện tham chiếu khai báo, còn **Image ID** trong thông tin container thường cho biết định danh image mà runtime đã sử dụng. Cách biểu diễn **Image ID** có thể khác nhau theo runtime và nền tảng; cần đối chiếu với digest mong muốn thay vì chỉ so sánh chuỗi theo giả định.

Nếu workload có nhiều container hoặc nhiều kiến trúc, cần xác minh đúng container và nền tảng. Với image index đa kiến trúc, digest index có thể giống nhau trong khi runtime chọn manifest con phù hợp với kiến trúc node. Đây là hành vi bình thường nếu digest index là artifact đã được phê duyệt.

## 8. Digest của image không đại diện cho toàn bộ lần phát hành

Pin digest giải quyết việc xác định chính xác image, nhưng một lần phát hành có thể gồm nhiều thành phần thay đổi độc lập:

- Container image hoặc package ứng dụng.
- Manifest Kubernetes, Helm chart hoặc cấu hình triển khai.
- ConfigMap, secret và các tham số môi trường.
- Schema database và migration.
- Feature flag, routing rule hoặc cấu hình service mesh.
- Phiên bản dịch vụ phụ thuộc và hợp đồng API.

Do đó, hai môi trường có cùng image digest vẫn có thể có hành vi khác nhau nếu cấu hình, secret, schema hoặc dịch vụ phụ thuộc khác nhau. Release record nên ghi lại các thành phần quan trọng, chẳng hạn:

| Thành phần | Thông tin nên ghi nhận |
| --- | --- |
| Image | Repository và digest đầy đủ |
| Mã nguồn | Commit hoặc source revision |
| Build | Pipeline run, builder và metadata quan trọng |
| Cấu hình triển khai | Commit manifest, chart version hoặc cấu hình đã render |
| Cấu hình runtime | Phiên bản cấu hình không nhạy cảm; không lưu giá trị secret thô |
| Dữ liệu | Migration/schema version và trạng thái migration |
| Xác minh | Kết quả test, scan, chữ ký/provenance và kiểm tra sau phát hành |

Không đưa giá trị secret vào release record. Chỉ ghi nhận định danh hoặc phiên bản secret nếu hệ thống quản lý secret hỗ trợ và chính sách cho phép.

## 9. Digest, chữ ký và provenance

Digest trả lời câu hỏi: **nội dung này có đúng là nội dung được định danh bởi mã băm đó không?** Nó không tự trả lời:

- Ai đã build image?
- Image được build từ commit nào?
- Pipeline có chạy trên builder đáng tin cậy không?
- Artifact đã qua những kiểm thử hoặc bước phê duyệt nào?
- Image có bị thay thế bởi một bên không được phép trước khi được đưa vào registry không?

Để trả lời những câu hỏi này, cần bổ sung các cơ chế chuỗi cung ứng phần mềm:

- **Chữ ký artifact:** xác minh artifact được ký bởi danh tính hoặc khóa được tin cậy. Chữ ký cần gắn với digest để không bị tách khỏi nội dung.
- **Provenance:** mô tả nguồn đầu vào, builder, quy trình và thông tin tạo artifact.
- **SBOM:** liệt kê thành phần phần mềm và dependency trong artifact để hỗ trợ đánh giá lỗ hổng.
- **Policy enforcement:** chỉ cho phép triển khai artifact đáp ứng chính sách, ví dụ digest đã ký, nguồn build được tin cậy và scan đạt điều kiện.
- **Access control và audit:** giới hạn ai có thể push, xóa hoặc thay đổi tag; lưu lịch sử thao tác trên registry.

Digest, chữ ký và provenance giải quyết các câu hỏi khác nhau và nên được sử dụng cùng nhau khi yêu cầu bảo đảm cao.

## 10. Quản lý tag và digest trong quy trình CI/CD

Một quy ước đặt tag rõ ràng giúp con người tìm artifact, còn digest giúp pipeline khóa nội dung. Có thể dùng các nhóm tag sau:

| Loại tag | Ví dụ | Mục đích | Chính sách gợi ý |
| --- | --- | --- | --- |
| Phiên bản phát hành | 1.4.0 | Nhãn sản phẩm dễ tra cứu | Cấm ghi đè sau khi phát hành |
| Mã build | build-20261202.15 | Liên kết với một lần chạy pipeline | Duy nhất theo build |
| Commit | git-a1b2c3d | Truy ngược mã nguồn | Không tái sử dụng cho nội dung khác |
| Kênh phát hành | candidate, stable | Chỉ phiên bản hiện được chọn cho một kênh | Có thể di chuyển theo quy trình phê duyệt |
| Nhãn tiện ích | latest | Chỉ nhanh đến image được xem là mới nhất | Không dùng làm định danh production |

Một quy trình thực hành:

1. Pipeline checkout một commit xác định và build image.
2. Pipeline tạo tag duy nhất theo build hoặc commit.
3. Pipeline push image lên registry và lấy digest trả về.
4. Các bài kiểm tra, scan và ký artifact được thực hiện hoặc gắn với digest đó.
5. Release record lưu digest cùng metadata và kết quả kiểm tra.
6. Staging triển khai bằng digest; sau khi đạt điều kiện, production dùng đúng digest đó.
7. Tag kênh như **stable** có thể được cập nhật để hỗ trợ tra cứu, nhưng manifest production vẫn giữ digest đã phê duyệt.
8. Registry giữ artifact đủ lâu để phục vụ rollback, kiểm toán và điều tra sự cố.

Nếu registry hỗ trợ immutable tags, pipeline nên thất bại rõ ràng khi cố ghi đè tag phát hành đã tồn tại. Không nên âm thầm chuyển sang một tag khác hoặc bỏ qua lỗi, vì điều đó có thể làm sai lệch liên kết giữa release record và artifact.

## 11. Rollback và điều tra sự cố

Khi phiên bản mới gây lỗi, digest giúp xác định artifact cũ cần khôi phục. Thay vì triển khai lại một tag có thể đã di chuyển, đội vận hành dùng digest được lưu trong release record trước đó.

Một quy trình rollback cơ bản:

1. Xác định release đang gây lỗi và digest đang chạy.
2. Tìm release record gần nhất đã được xác minh thành công.
3. Kiểm tra digest cũ còn tồn tại trên registry và tương thích với cấu hình, schema và dịch vụ phụ thuộc hiện tại.
4. Cập nhật workload về digest cũ.
5. Theo dõi rollout, health check, lỗi, độ trễ và giao dịch nghiệp vụ.
6. Ghi nhận quyết định, digest trước/sau và kết quả khôi phục.

Digest giúp tái tạo chính xác image, nhưng không đảm bảo rollback toàn bộ hệ thống an toàn. Nếu migration database đã thay đổi schema theo hướng không tương thích, hoặc secret và cấu hình đã thay đổi, cần có kế hoạch roll-forward hoặc khôi phục dữ liệu riêng. Vì thế, release record phải liên kết image digest với phiên bản cấu hình và migration.

Trong điều tra sự cố, nên trả lời được:

- Môi trường bị ảnh hưởng đã chạy digest nào?
- Digest đó được build từ commit và pipeline run nào?
- Tag nào đã trỏ đến digest đó tại thời điểm phát hành?
- Những kiểm thử, scan, chữ ký và phê duyệt nào đã hoàn tất?
- Cấu hình và schema ở môi trường đó là phiên bản nào?
- Lần thay đổi tag gần nhất là khi nào và do danh tính nào thực hiện?

## 12. Các lỗi thường gặp

**Cho rằng tag phiên bản luôn bất biến:** tag **1.4.0** vẫn có thể bị ghi đè nếu registry cho phép. Cần bật chính sách immutable và pin digest khi triển khai.

**Dùng latest trong production:** tag này thường được cập nhật theo image mới nhất được push hoặc quy ước của nhóm. Nó không cho biết release đã được phê duyệt và có thể làm các node chạy nội dung khác nhau.

**Build lại khi promote sang production:** build lại từ cùng commit vẫn có thể tạo digest khác do dependency, thời gian build, base image hoặc môi trường builder thay đổi. Nên promote đúng artifact đã kiểm thử.

**Cho rằng digest chứng minh image an toàn:** digest chỉ xác định nội dung. Cần scan, chữ ký, provenance, policy và kiểm soát quyền để đánh giá nguồn gốc và rủi ro.

**Chỉ lưu digest trong pipeline log:** log có thể hết hạn hoặc khó truy vấn khi cần khôi phục. Nên lưu digest trong release metadata hoặc hệ thống quản lý phát hành có thời gian lưu giữ phù hợp.

**Cho rằng pin digest đảm bảo artifact luôn tải được:** digest không ngăn registry xóa nội dung. Cần retention, backup hoặc sao chép artifact phù hợp với yêu cầu khôi phục.

## 13. Checklist quản lý danh tính artifact

- [ ] Mỗi build có mã định danh và tag tra cứu rõ ràng.
- [ ] Pipeline lấy digest đầy đủ từ registry sau khi push.
- [ ] Các bước test, scan và ký artifact tham chiếu đúng digest.
- [ ] Tag phát hành được bảo vệ khỏi ghi đè theo chính sách registry.
- [ ] Manifest production pin digest thay vì chỉ dùng tag có thể đổi.
- [ ] Staging và production sử dụng cùng digest đã được phê duyệt.
- [ ] Release record liên kết digest với commit, pipeline, cấu hình và migration.
- [ ] Quyền push, xóa và thay đổi tag được giới hạn, có audit.
- [ ] Registry giữ artifact đủ lâu để rollback và điều tra sự cố.
- [ ] Sau triển khai, digest thực tế của workload được đối chiếu với digest mong muốn.

## Kết luận

Tag là nhãn dễ đọc và có thể được registry chuyển sang nội dung khác; digest là danh tính dựa trên nội dung giúp xác định chính xác manifest hoặc image index. Quy trình triển khai đáng tin cậy dùng tag để tra cứu, digest để pin artifact, và chữ ký cùng provenance để xác minh nguồn gốc. Khi pipeline build một lần, lưu digest, kiểm tra rồi promote cùng artifact qua các môi trường, đội vận hành có thể giảm sai khác, điều tra sự cố rõ ràng hơn và khôi phục đúng phiên bản đã được phê duyệt.
