# Chính sách lưu phiên bản phục vụ đối chiếu và hoàn tác

Khi triển khai một phiên bản mới, nhóm vận hành cần biết chính xác phiên bản nào đang chạy, phiên bản trước đó là gì và có thể khôi phục artifact nào nếu phát hành gặp lỗi. Những câu hỏi này chỉ có thể trả lời đáng tin cậy khi các phiên bản được định danh rõ ràng và được lưu giữ theo một chính sách có chủ đích. **Chính sách lưu phiên bản (version retention policy)** quy định artifact và dữ liệu phát hành nào phải được giữ lại, trong bao lâu, ở đâu, ai có quyền xóa và điều kiện nào cho phép thu hồi.

Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, chính sách này là một phần của khả năng đối chiếu và hoàn tác an toàn. Nó giúp nhóm tái dựng lịch sử triển khai, so sánh các bản phát hành, điều tra lỗi và khôi phục một artifact đã biết. Nếu xóa phiên bản quá sớm, kế hoạch rollback có thể chỉ tồn tại trên giấy. Nếu giữ mọi thứ vô thời hạn mà không kiểm soát, registry và kho lưu trữ sẽ tăng chi phí, khó quản lý và có thể tiếp tục lưu các artifact chứa lỗ hổng hoặc dữ liệu nhạy cảm.

## 1. Chính sách lưu phiên bản giải quyết vấn đề gì?

Mỗi lần build có thể tạo ra một hoặc nhiều artifact: container image, gói ứng dụng, binary, package, chart, manifest hoặc tệp cấu hình đã đóng gói. Pipeline có thể tạo ra nhiều bản trong một ngày, trong khi production chỉ sử dụng một phần trong số đó. Nếu không có quy tắc lưu giữ, nhóm khó biết bản nào còn cần thiết và bản nào có thể xóa.

Chính sách lưu phiên bản giúp đáp ứng các nhu cầu sau:

- **Rollback:** giữ artifact của phiên bản đang chạy và những phiên bản trước còn được phép khôi phục.
- **Đối chiếu:** so sánh artifact hiện tại với artifact cũ để xác định thay đổi về mã, thư viện, cấu hình đóng gói hoặc nội dung phụ thuộc.
- **Điều tra sự cố:** tái tạo môi trường và xác minh chính xác artifact đã gây ra lỗi.
- **Kiểm toán và truy xuất:** chứng minh phiên bản nào đã được build, phê duyệt, triển khai vào môi trường nào và vào thời điểm nào.
- **Tuân thủ và hỗ trợ:** giữ các bản phát hành cần thiết theo yêu cầu pháp lý, hợp đồng hoặc thời hạn hỗ trợ sản phẩm.
- **Kiểm soát chi phí và rủi ro:** xóa artifact không còn giá trị theo quy tắc rõ ràng, đồng thời tránh xóa nhầm bản đang được tham chiếu.

Lưu ý rằng giữ artifact không đồng nghĩa với giữ bản sao lưu dữ liệu ứng dụng. Artifact giúp khôi phục phần mềm; backup và quy trình phục hồi dữ liệu xử lý trạng thái dữ liệu. Một lần rollback ứng dụng có thể thất bại nếu schema hoặc dữ liệu đã thay đổi theo cách phiên bản cũ không hiểu.

## 2. Định danh phiên bản để có thể tái sử dụng chính xác

Muốn lưu giữ và khôi phục đáng tin cậy, mỗi artifact cần có định danh ổn định. Định danh thường kết hợp tên sản phẩm, phiên bản phát hành, mã build hoặc mã băm nội dung.

Ví dụ, một container image có thể được tham chiếu bằng tag phiên bản:

```text
registry.example.com/orders-api:2.3.1
```

Tag giúp con người nhận biết phiên bản, nhưng tag có thể bị di chuyển nếu registry cho phép ghi đè. Với yêu cầu tái lập nghiêm ngặt, digest của image xác định nội dung theo mã băm:

```text
registry.example.com/orders-api@sha256:0123456789abcdef...
```

Digest ở ví dụ trên chỉ minh họa hình thức tham chiếu. Pipeline và hệ thống triển khai cần lấy digest thực do registry trả về, không tự tạo hoặc suy đoán giá trị.

Các nguyên tắc định danh hữu ích gồm:

- Gắn phiên bản phát hành rõ ràng cho artifact được đưa vào môi trường dùng thật.
- Không dùng tag thay đổi liên tục như `latest` làm định danh duy nhất trong lịch sử triển khai.
- Ưu tiên tham chiếu bằng digest khi cần chắc chắn nội dung được triển khai không đổi.
- Thiết lập chính sách ngăn ghi đè tag phát hành quan trọng hoặc ghi nhận mọi lần thay đổi tag.
- Lưu metadata build như commit nguồn, pipeline run, thời điểm tạo, nền tảng build và người hoặc quy trình khởi tạo.
- Khi promote artifact từ staging lên production, dùng lại cùng artifact đã kiểm thử thay vì build lại một bản có thể khác nội dung.

Việc build lại cùng commit không nhất thiết tạo ra artifact giống hệt nếu phụ thuộc, image nền, thời gian hoặc môi trường build thay đổi. Vì vậy, đối chiếu theo commit nguồn là chưa đủ; cần định danh artifact thực tế đã được triển khai.

## 3. Những gì cần được giữ cùng một phiên bản

Rollback thường cần nhiều hơn một file binary hoặc một container image. Để hiểu và tái dựng một lần triển khai, nhóm nên liên kết artifact với các thành phần và metadata cần thiết.

| Thành phần | Vai trò khi đối chiếu hoặc rollback |
|---|---|
| Binary, package hoặc container image | Nội dung phần mềm chính xác đã được build |
| Manifest, chart hoặc deployment package | Cách khai báo tài nguyên và cách cài đặt phiên bản |
| Metadata build và commit | Truy nguyên nguồn tạo artifact và pipeline đã chạy |
| SBOM và kết quả kiểm tra | Biết các thành phần phần mềm có trong artifact và kết quả đánh giá tại thời điểm phát hành |
| Chữ ký và provenance | Xác minh nguồn gốc, tính toàn vẹn và quy trình tạo artifact |
| Migration script và thông tin schema | Đánh giá tương thích giữa phiên bản ứng dụng và dữ liệu |
| Release note và kết quả kiểm thử | Hiểu thay đổi, giới hạn đã biết và bằng chứng phê duyệt |
| Tham chiếu cấu hình | Biết cấu hình nào được dùng trong môi trường, không nhất thiết lưu bí mật cùng artifact |

Không nên đóng gói secrets vào artifact hoặc lưu mật khẩu, token và khóa riêng trong metadata phát hành. Thay vào đó, lưu tham chiếu đến phiên bản cấu hình hoặc secret phù hợp với cơ chế quản lý của môi trường. Khi cần tái dựng triển khai, người có quyền mới truy xuất giá trị bí mật từ hệ thống chuyên dụng.

SBOM, chữ ký và provenance cũng cần được liên kết với digest của artifact. Nếu artifact bị thay đổi, bằng chứng gắn với digest cũ không chứng minh nội dung mới. Khi lưu giữ bản phát hành, hãy giữ các tài liệu xác minh tương ứng để có thể kiểm tra lại về sau.

## 4. Xác định thời gian và số lượng phiên bản cần giữ

Không có một con số retention phù hợp cho mọi hệ thống. Thời hạn cần giữ phụ thuộc vào tốc độ phát hành, thời gian phát hiện lỗi, thời gian hỗ trợ rollback, yêu cầu kiểm toán và khả năng tái tạo artifact.

Chính sách thường kết hợp nhiều điều kiện:

**Giữ theo số lượng:** luôn giữ một số phiên bản gần nhất, ví dụ 10 bản phát hành ổn định. Cách này dễ áp dụng với sản phẩm phát hành thường xuyên, nhưng số lượng cố định có thể không đủ nếu khoảng thời gian giữa các lần phát hành thay đổi.

**Giữ theo thời gian:** giữ artifact trong một khoảng thời gian tối thiểu, ví dụ 90 ngày. Cách này hữu ích khi sự cố được phát hiện chậm hoặc cần đối chiếu theo chu kỳ. Tuy nhiên, bản đang chạy có thể đã cũ hơn thời hạn đó và vẫn cần được giữ.

**Giữ theo trạng thái sử dụng:** luôn giữ artifact đang chạy ở bất kỳ môi trường nào, artifact được phê duyệt cho release, và các phiên bản còn nằm trong cửa sổ rollback. Đây là điều kiện quan trọng để tránh xóa một artifact vẫn được triển khai.

**Giữ theo yêu cầu hỗ trợ hoặc kiểm toán:** các bản phát hành thuộc nhánh hỗ trợ dài hạn, bản đã cung cấp cho khách hàng hoặc bản phải lưu theo hợp đồng có thể cần thời hạn riêng.

**Giữ theo ngoại lệ:** một phiên bản đang được điều tra sự cố, phục vụ kiểm toán hoặc bị giữ lại theo yêu cầu pháp lý cần được gắn trạng thái hold để quy trình dọn dẹp tự động không xóa.

Một chính sách thực tế thường dùng phép kết hợp: giữ tất cả artifact đang được tham chiếu, giữ tối thiểu N bản phát hành ổn định, giữ các bản trong thời gian rollback đã định và áp dụng thời hạn dài hơn cho bản phát hành hỗ trợ dài hạn.

## 5. Thiết kế quy tắc retention theo vòng đời

Artifact có thể đi qua các trạng thái như mới build, đã kiểm thử, đã phê duyệt, đang triển khai, đang được sử dụng, hết thời hạn hỗ trợ và đủ điều kiện xóa. Quy tắc retention nên phản ánh vòng đời đó thay vì chỉ xóa theo tuổi của tệp.

```mermaid
flowchart TD
    A[Build artifact] --> B[Verify va test]
    B --> C{Dat dieu kien?}
    C -- Khong --> X[Quarantine hoac xoa theo policy]
    C -- Co --> D[Approved release]
    D --> E[Deploy va ghi nhan tham chieu]
    E --> F[Dang duoc su dung / rollback window]
    F --> G{Het han va khong con tham chieu?}
    G -- Chua --> F
    G -- Roi --> H[Eligible for cleanup]
    H --> I[Retention check va audit]
    I --> J[Delete artifact]
```

Một quy trình dọn dẹp an toàn cần thực hiện các kiểm tra trước khi xóa:

1. Xác định artifact có đang được bất kỳ môi trường nào tham chiếu hay không.
2. Kiểm tra artifact có nằm trong danh sách phiên bản cần giữ, cửa sổ rollback hoặc nhánh hỗ trợ dài hạn không.
3. Kiểm tra có yêu cầu legal hold, điều tra sự cố hoặc kiểm toán đang mở không.
4. Xác minh các artifact phụ thuộc và metadata cần lưu vẫn còn theo chính sách.
5. Tạo báo cáo các đối tượng dự kiến xóa và cho phép rà soát đối với thay đổi có phạm vi lớn.
6. Xóa theo batch có giới hạn, ghi audit log và có khả năng dừng khi phát hiện lỗi.

Một nguyên tắc quan trọng là không xóa artifact chỉ vì nó cũ. Artifact cũ nhưng đang chạy production hoặc là bản cuối cùng có thể rollback vẫn cần được bảo vệ. Ngược lại, một artifact mới build nhưng chưa bao giờ được phê duyệt có thể không cần lưu lâu nếu không có yêu cầu điều tra hay kiểm toán.

## 6. Ví dụ về một chính sách lưu phiên bản

Giả sử `orders-api` phát hành nhiều lần mỗi tuần và nhóm muốn có thể rollback trong vòng 30 ngày. Một chính sách minh họa có thể như sau:

| Nhóm artifact | Quy tắc giữ | Lý do |
|---|---|---|
| Artifact đang chạy ở bất kỳ môi trường nào | Giữ cho đến khi không còn được tham chiếu | Không xóa bản đang được sử dụng |
| Bản phát hành production ổn định | Giữ tối thiểu 10 phiên bản gần nhất và ít nhất 90 ngày | Hỗ trợ đối chiếu và rollback phát hiện muộn |
| Bản phát hành nằm trong cửa sổ rollback | Giữ ít nhất 30 ngày sau khi thay thế | Đáp ứng thời gian phục hồi đã cam kết |
| Artifact build thử chưa được promote | Giữ 14 ngày, trừ khi có hold | Giảm dung lượng registry |
| Bản phát hành hỗ trợ dài hạn | Giữ theo thời hạn hỗ trợ và yêu cầu hợp đồng | Hỗ trợ khách hàng và kiểm toán |
| Artifact bị phát hiện có rủi ro nghiêm trọng | Cách ly ngay; xóa hoặc giữ bằng chứng theo quy trình bảo mật | Ngăn triển khai lại artifact không an toàn |

Đây chỉ là ví dụ để minh họa cách kết hợp số lượng, thời gian và trạng thái. Nhóm cần điều chỉnh thời hạn theo tốc độ phát hành, mục tiêu phục hồi, yêu cầu tuân thủ và chi phí lưu trữ thực tế. Không nên sao chép nguyên các con số này mà chưa đánh giá hệ thống.

Giả sử phiên bản `2.3.1` đang chạy production, `2.3.0` là bản trước đó và `2.2.8` thuộc nhánh hỗ trợ. Dù `2.2.8` đã lâu không được triển khai, chính sách hỗ trợ có thể yêu cầu giữ artifact và metadata của nó. Một cleanup job chỉ dựa trên thời gian có thể xóa nhầm bản này; cleanup job có nhận biết trạng thái release sẽ giữ lại đúng đối tượng.

## 7. Liên hệ retention với rollback và tương thích dữ liệu

Rollback là đưa dịch vụ về một phiên bản trước hoặc chuyển lưu lượng khỏi phiên bản mới. Để thực hiện, nhóm cần artifact cũ, cấu hình tương thích, manifest cần thiết và thông tin về trạng thái dữ liệu. Giữ image cũ nhưng xóa migration script, chart hoặc metadata cấu hình có thể khiến quá trình phục hồi không đầy đủ.

Trước khi quyết định thời hạn lưu, cần trả lời:

- Thời gian tối đa từ lúc phát hành đến khi nhóm có thể phát hiện lỗi là bao lâu?
- Sau khi phát hiện lỗi, cần bao lâu để phê duyệt và thực hiện rollback?
- Phiên bản cũ có tương thích với schema và dữ liệu hiện tại không?
- Có thể tái tạo artifact từ mã nguồn hay phụ thuộc bên ngoài có thể biến mất hoặc thay đổi?
- Những phiên bản nào đang được môi trường staging, production hoặc khách hàng tự quản lý sử dụng?

Nếu ứng dụng và schema được cập nhật theo cách tương thích ngược, giữ artifact trước đó có thể đủ cho một số kịch bản rollback. Nếu migration đã xóa cột, đổi định dạng hoặc biến đổi dữ liệu không thể đảo ngược, việc triển khai lại binary cũ có thể không khôi phục được chức năng. Khi đó cần giữ cả phương án phục hồi dữ liệu, backup phù hợp hoặc kế hoạch roll-forward.

Thời hạn retention nên dài hơn cửa sổ rollback vận hành thực tế. Nếu chính sách cho phép rollback trong 30 ngày nhưng artifact bị xóa sau 7 ngày, quy trình và chính sách đang mâu thuẫn. Cần kiểm thử rollback định kỳ để xác nhận artifact, cấu hình, quyền truy cập và hướng dẫn phục hồi vẫn sử dụng được.

## 8. Bảo mật, toàn vẹn và quản trị kho artifact

Registry và kho artifact là một phần của chuỗi cung ứng phần mềm. Quyền ghi, đọc, promote và xóa cần được phân tách theo vai trò. Pipeline build có thể được phép đẩy artifact vào repository thử nghiệm; chỉ quy trình được phê duyệt mới được promote bản phát hành sang repository production. Tác vụ cleanup nên có quyền xóa trong phạm vi được chỉ định, không cần quyền quản trị toàn bộ registry.

Một số biện pháp cần cân nhắc:

- Bật xác thực và phân quyền tối thiểu cho registry; giới hạn danh tính của pipeline và người dùng.
- Bảo vệ tag release quan trọng khỏi bị ghi đè; dùng digest để xác định nội dung triển khai.
- Ký artifact và xác minh chữ ký trước khi triển khai nếu quy trình hỗ trợ.
- Lưu SBOM, provenance và kết quả scan gắn với digest tương ứng.
- Cách ly artifact có lỗ hổng nghiêm trọng hoặc nguồn gốc không xác minh được; ngăn chúng được promote.
- Mã hóa khi truyền và khi lưu; bảo vệ metadata có thể chứa thông tin nội bộ.
- Ghi audit log cho thao tác publish, promote, thay đổi tag, xóa và thay đổi chính sách retention.
- Theo dõi dung lượng, số lượng object, chi phí lưu trữ và lỗi của tác vụ cleanup.

Không phải mọi artifact bị phát hiện có lỗ hổng đều nên bị xóa ngay lập tức. Nếu nó đang được triển khai hoặc là bằng chứng cần thiết cho điều tra, cần cách ly khỏi luồng triển khai mới và áp dụng quy trình xử lý phù hợp. Việc giữ bằng chứng phải đi kèm quyền truy cập hạn chế và nhãn cảnh báo rõ ràng.

## 9. Kiểm tra và cải tiến chính sách

Chính sách retention chỉ có giá trị khi được thực thi và kiểm tra. Nhóm có thể theo dõi các chỉ số như:

- Số artifact và dung lượng theo repository, dự án, trạng thái và độ tuổi.
- Số phiên bản đang được môi trường tham chiếu và số phiên bản nằm trong cửa sổ rollback.
- Số artifact được giữ bởi ngoại lệ, legal hold hoặc nhánh hỗ trợ dài hạn.
- Số object đủ điều kiện xóa, số object đã xóa và số lần cleanup bị chặn do còn tham chiếu.
- Thời gian tìm và triển khai lại artifact trước đó trong một bài kiểm thử rollback.
- Tỷ lệ artifact có metadata, chữ ký, SBOM và provenance đầy đủ theo yêu cầu.

Nên thử nghiệm chính sách trên chế độ dry-run trước khi bật xóa tự động. Báo cáo dry-run cần cho biết artifact nào sẽ bị xóa và lý do đủ điều kiện. Sau khi đối chiếu với danh sách triển khai thực tế và các ngoại lệ, nhóm mới bật cleanup theo phạm vi nhỏ, quan sát kết quả rồi mở rộng.

Khi thay đổi thời hạn retention, cần đánh giá tác động đến chi phí, rollback, điều tra và tuân thủ. Việc rút ngắn thời hạn có thể tiết kiệm dung lượng nhưng làm mất khả năng phục hồi của các bản phát hành cũ; việc kéo dài thời hạn có thể làm tăng bề mặt lưu trữ artifact dễ bị lạm dụng. Chính sách nên được xem xét định kỳ cùng chủ sở hữu dịch vụ, đội bảo mật và nhóm vận hành.

Một chính sách lưu phiên bản tốt giữ được đúng artifact trong khoảng thời gian cần thiết, bảo vệ những bản đang được tham chiếu, duy trì bằng chứng để đối chiếu và cho phép dọn dẹp có kiểm soát. Khi chính sách này gắn với lịch sử triển khai, metadata build, tương thích dữ liệu và quy trình rollback đã kiểm thử, nhóm có thể phát hành thường xuyên mà vẫn biết mình có thể quay lại phiên bản nào và dựa trên bằng chứng nào để thực hiện.
