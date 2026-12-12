# Xây dựng đường dẫn chứng chỉ đến điểm neo được chấp nhận

Khi một bên nhận chứng chỉ số, họ cần xác định chứng chỉ đó được phát hành qua những CA nào và có thể nối tới một điểm tin cậy mà bên nhận đã chấp nhận hay không. Quá trình tìm, chọn và sắp xếp các chứng chỉ phát hành thành đường dẫn tới điểm tin cậy được gọi là **xây dựng đường dẫn chứng chỉ** (certificate path building).

Đường dẫn thường bắt đầu ở chứng chỉ đích cần xác thực, đi qua một hoặc nhiều chứng chỉ CA trung gian và kết thúc tại một **điểm neo tin cậy** (trust anchor). Điểm neo được bên tin cậy cấu hình hoặc chấp nhận từ một quy trình quản trị độc lập. Chứng chỉ root do đối tác gửi kèm không tự trở thành điểm neo chỉ vì nó có chữ ký tự xác minh được.

Xây dựng đường dẫn là bước tìm dữ liệu và cấu trúc có thể kiểm tra. Sau đó, hệ thống còn phải xác minh đường dẫn theo quy tắc X.509, chính sách tin cậy, mục đích sử dụng, danh tính mong đợi và trạng thái thu hồi. Tìm được đường dẫn tới một CA đã biết là điều kiện cần, chưa đủ để chấp nhận chứng chỉ.

## 1. Đường dẫn chứng chỉ gồm những gì?

Một đường dẫn chứng thực (certification path) là chuỗi có thứ tự các chứng chỉ CA và chứng chỉ đích, trong đó mỗi chứng chỉ cấp dưới được phát hành và ký bởi CA ở cấp trên. Đường dẫn được tìm theo hướng từ chứng chỉ đích lên phía điểm neo tin cậy.

```text
Chứng chỉ đích
    │ chữ ký được xác minh bằng khóa công khai của
    ▼
CA trung gian A
    │ chữ ký được xác minh bằng khóa công khai của
    ▼
CA trung gian B
    │ được nối tới
    ▼
Trust anchor được bên tin cậy chấp nhận
```

Các thành phần có vai trò khác nhau:

| Thành phần | Vai trò trong quá trình xây dựng |
|---|---|
| Chứng chỉ đích (target/leaf) | Chứng chỉ mà bên tin cậy cần xác thực, ví dụ chứng chỉ máy chủ, người dùng hoặc thiết bị |
| Chứng chỉ CA trung gian | Cung cấp khóa công khai để xác minh chữ ký của chứng chỉ cấp dưới và nối đường dẫn lên CA cấp trên |
| Chứng chỉ CA gốc | Có thể cung cấp thông tin về một CA gốc, nhưng chỉ là điểm neo nếu bên tin cậy đã cấu hình hoặc chấp nhận nó một cách độc lập |
| Trust anchor | Điểm bắt đầu tin cậy do bên xác thực cung cấp cho quá trình kiểm tra đường dẫn; thường gồm khóa công khai và thông tin định danh của CA được tin cậy |
| Kho chứng chỉ | Nguồn chứa chứng chỉ ứng viên, chẳng hạn kho cục bộ, chứng chỉ được gửi trong phiên hoặc nguồn phân phối được cho phép |

Về mặt mô hình, trust anchor là đầu vào tin cậy của thuật toán xác thực đường dẫn. Nó không nhất thiết phải là một chứng chỉ root được gửi trong cùng chuỗi. Một hệ thống có thể biểu diễn trust anchor bằng chứng chỉ CA đã cài đặt, khóa công khai và các tham số tin cậy liên quan.

## 2. Vì sao phải xây dựng đường dẫn?

Chứng chỉ đích thường được ký bởi một CA trung gian thay vì trực tiếp bởi CA gốc. CA trung gian lại có thể được một CA cấp cao hơn ký. Vì thế, chỉ có chứng chỉ đích thường không đủ để bên nhận xác minh toàn bộ mối quan hệ tin cậy.

Ví dụ, một dịch vụ gửi chứng chỉ của nó và chứng chỉ CA trung gian A. Bên nhận cần biết CA trung gian A có được ký bởi một CA mà bên nhận tin cậy hay không. Nếu A được ký bởi CA trung gian B, bên nhận cần tiếp tục tìm chứng chỉ B. Quá trình tìm kiếm dừng khi đường dẫn nối tới một trust anchor phù hợp hoặc khi không còn ứng viên để mở rộng.

Xây dựng đường dẫn giúp:

- Tìm chứng chỉ CA còn thiếu để có thể kiểm tra chữ ký của chứng chỉ cấp dưới.
- Chọn đúng chứng chỉ phát hành khi có nhiều CA hoặc nhiều chứng chỉ ứng viên.
- Hỗ trợ các cấu trúc PKI phân cấp, nhiều cấp CA hoặc có cross-signing.
- Nối chứng chỉ đích tới một điểm tin cậy cụ thể trong kho tin cậy của bên nhận.
- Phân biệt lỗi thiếu dữ liệu chứng chỉ với lỗi một đường dẫn đã được tìm thấy nhưng không đáp ứng chính sách.

## 3. Các nguồn cung cấp chứng chỉ ứng viên

Path builder cần tìm các chứng chỉ có thể là bên phát hành của chứng chỉ hiện tại. Chứng chỉ ứng viên có thể đến từ nhiều nguồn, nhưng mọi nguồn đều phải được xem là dữ liệu đầu vào cần kiểm tra.

### 3.1. Chứng chỉ được gửi cùng chứng chỉ đích

Trong một số giao thức, bên trình chứng chỉ gửi kèm một hoặc nhiều chứng chỉ CA trung gian. Cách này giúp bên nhận có sẵn phần lớn dữ liệu để xây dựng đường dẫn mà không cần truy xuất thêm.

Tuy nhiên, chứng chỉ do đối tác gửi chỉ là ứng viên. Bên nhận phải kiểm tra quan hệ phát hành, chữ ký và các điều kiện liên quan. Không được tự động tin cậy mọi chứng chỉ trong gói hoặc thêm CA root được gửi kèm vào kho trust anchor.

### 3.2. Kho chứng chỉ cục bộ

Hệ điều hành, ứng dụng hoặc tổ chức có thể duy trì kho chứng chỉ trung gian và điểm neo tin cậy. Kho cục bộ giúp xây dựng đường dẫn nhanh, giảm phụ thuộc mạng và hỗ trợ các môi trường bị giới hạn truy cập Internet.

Kho này cần được quản lý và cập nhật có kiểm soát. Chứng chỉ cũ, chứng chỉ bị thay thế hoặc CA không còn được chấp nhận có thể tạo ra nhiều ứng viên gây mơ hồ. Kho trung gian và kho trust anchor cần có mục đích rõ ràng; không nên coi mọi chứng chỉ CA có trong kho trung gian là điểm neo tin cậy.

### 3.3. Authority Information Access (AIA)

Phần mở rộng Authority Information Access (AIA) trong chứng chỉ có thể chứa thông tin về nơi lấy chứng chỉ của CA phát hành, thường thông qua phương thức `caIssuers`. Path builder có thể sử dụng địa chỉ này để truy xuất chứng chỉ issuer còn thiếu nếu chính sách và môi trường cho phép.

AIA chỉ cung cấp gợi ý về nguồn dữ liệu. Nó không chứng minh chứng chỉ tải về là đáng tin. Chứng chỉ nhận được vẫn phải được kiểm tra quan hệ phát hành, chữ ký và các điều kiện xác thực. Việc truy xuất AIA cũng có thể thất bại do mạng, máy chủ không khả dụng, nội dung không đúng định dạng hoặc chính sách chặn truy cập.

Không phải mọi hệ thống đều tự động truy xuất AIA. Một số môi trường tắt truy xuất mạng để bảo đảm tính dự đoán, bảo vệ quyền riêng tư hoặc tránh phụ thuộc bên ngoài. Chính sách cần xác định rõ nguồn nào được phép truy vấn.

### 3.4. Bộ nhớ đệm và dịch vụ phân phối được quản lý

Hệ thống có thể lưu chứng chỉ trung gian đã dùng trước đó hoặc lấy chúng từ dịch vụ phân phối nội bộ. Bộ nhớ đệm giúp giảm độ trễ nhưng cần xử lý cập nhật và hết hạn. Dịch vụ nội bộ có thể cung cấp nguồn dữ liệu ổn định, có kiểm soát truy cập và kiểm toán.

| Nguồn | Lợi ích | Điều cần kiểm soát |
|---|---|---|
| Chứng chỉ gửi trong phiên | Có sẵn ngay trong quá trình xác thực | Không tin mù quáng; kiểm tra mọi chứng chỉ ứng viên |
| Kho cục bộ | Nhanh, ít phụ thuộc mạng | Cập nhật, loại bỏ chứng chỉ cũ và phân tách kho trung gian với trust anchor |
| AIA `caIssuers` | Có thể tìm chứng chỉ issuer còn thiếu | Giới hạn truy xuất, xác minh nội dung nhận được và xử lý lỗi mạng |
| Bộ nhớ đệm | Giảm truy vấn lặp và độ trễ | Kiểm tra độ mới, nguồn gốc và chính sách xóa |
| Dịch vụ phân phối nội bộ | Quản trị tập trung và có thể kiểm toán | Bảo vệ dịch vụ, kiểm soát phiên bản và quyền truy cập |

## 4. Tìm ứng viên issuer bằng thông tin chứng chỉ

Khi cần mở rộng đường dẫn từ chứng chỉ hiện tại, path builder tìm chứng chỉ CA có thể đã phát hành chứng chỉ đó. Một số trường và phần mở rộng X.509 giúp thu hẹp tập ứng viên.

### 4.1. Issuer và Subject

Trường `Issuer` trong chứng chỉ cấp dưới mô tả tên của bên phát hành. Trường `Subject` trong chứng chỉ CA ứng viên mô tả tên chủ thể của CA. Việc `Issuer` của chứng chỉ cấp dưới khớp với `Subject` của chứng chỉ ứng viên là một dấu hiệu quan trọng để tìm quan hệ phát hành.

Tuy nhiên, tên giống nhau không đủ chứng minh hai chứng chỉ thuộc cùng một khóa CA. Có thể tồn tại nhiều CA hoặc nhiều chứng chỉ có cùng tên Subject nhưng dùng khóa khác nhau, chính sách khác nhau hoặc được phát hành trong những thời kỳ khác nhau.

### 4.2. Authority Key Identifier và Subject Key Identifier

`Authority Key Identifier` (AKI) trong chứng chỉ cấp dưới có thể giúp nhận diện khóa của CA đã ký chứng chỉ. `Subject Key Identifier` (SKI) trong chứng chỉ CA ứng viên có thể cung cấp định danh khóa tương ứng.

Khi AKI và SKI có mặt, chúng giúp path builder ưu tiên hoặc loại bỏ một số ứng viên không phù hợp. Tuy nhiên, đây là thông tin định danh hỗ trợ tìm kiếm; chúng không thay thế việc xác minh chữ ký bằng khóa công khai của ứng viên. Một kết quả khớp AKI/SKI không tự chứng minh chứng chỉ ứng viên đáng tin.

### 4.3. Xác minh chữ ký để kiểm tra quan hệ phát hành

Sau khi tìm được ứng viên có vẻ phù hợp, hệ thống có thể dùng khóa công khai trong chứng chỉ ứng viên để xác minh chữ ký trên chứng chỉ cấp dưới. Nếu chữ ký không hợp lệ, ứng viên đó không thể xác minh chứng chỉ cấp dưới theo quan hệ đang xét.

Việc xác minh chữ ký cần dùng đúng thuật toán và tham số được ghi trong chứng chỉ, đồng thời tuân theo chính sách mật mã của bên tin cậy. Chữ ký hợp lệ xác nhận mối quan hệ mật mã giữa chứng chỉ cấp dưới và khóa công khai của issuer; nó không tự chứng minh issuer là trust anchor được chấp nhận.

## 5. Quy trình xây dựng đường dẫn từng bước

Một path builder có thể thực hiện quy trình khái quát sau:

1. **Nhận chứng chỉ đích:** xác định chứng chỉ cần xác thực và danh tính mong đợi từ ngữ cảnh kết nối hoặc cấu hình tin cậy.
2. **Nạp tập trust anchor:** lấy các điểm neo được chấp nhận từ cấu hình do bên tin cậy quản lý.
3. **Kiểm tra chứng chỉ đích có phải điểm neo trực tiếp không:** nếu chính sách cho phép và chứng chỉ/khóa tương ứng nằm trong tập trust anchor, đường dẫn có thể kết thúc tại đó.
4. **Tìm issuer ứng viên:** tìm chứng chỉ CA có Subject phù hợp với Issuer của chứng chỉ hiện tại từ các nguồn được cho phép.
5. **Lọc và xếp hạng ứng viên:** dùng AKI/SKI, thuật toán, thông tin CA và nguồn dữ liệu để xác định ứng viên cần thử.
6. **Kiểm tra khả năng xác minh chữ ký:** dùng khóa công khai của ứng viên để xác minh chữ ký trên chứng chỉ cấp dưới.
7. **Mở rộng đường dẫn:** nếu ứng viên không phải trust anchor, tiếp tục tìm issuer của chính chứng chỉ CA ứng viên đó.
8. **Dừng khi đạt trust anchor:** khi đường dẫn nối tới một điểm neo được chấp nhận, ghi nhận đường dẫn ứng viên để chuyển sang validation.
9. **Thử đường dẫn khác nếu cần:** nếu một nhánh không hoàn chỉnh hoặc bị loại bỏ, thử ứng viên khác trong giới hạn tìm kiếm và chính sách.
10. **Báo kết quả rõ ràng:** phân biệt đường dẫn hoàn chỉnh, không tìm thấy issuer, thiếu dữ liệu, vòng lặp, vượt giới hạn hoặc không có trust anchor phù hợp.

Pseudocode khái quát:

```text
buildPath(target, trustAnchors, certificateSources):
    frontier = [target]
    visited = empty set

    while frontier is not empty:
        currentPath = takeNextCandidate(frontier)
        current = lastCertificate(currentPath)

        if current matches an accepted trust anchor:
            return currentPath

        if current is already visited in this path:
            record cycle and continue

        candidates = findIssuerCandidates(current, certificateSources)
        candidates = filterAndOrder(candidates, current)

        for issuer in candidates:
            if issuer can verify current's signature:
                add currentPath + issuer to frontier

    return no complete path found
```

Đây là mô hình giải thích, không phải thuật toán triển khai đầy đủ. Hệ thống thực tế cần xử lý nhiều đường dẫn, nhiều trust anchor, chứng chỉ cross-sign, giới hạn tài nguyên, chính sách truy xuất và trạng thái lỗi chi tiết.

## 6. Xác định điểm neo được chấp nhận

Điểm neo tin cậy là ranh giới quyết định quan trọng nhất của quá trình xây dựng đường dẫn. Bên tin cậy cần xác định trước những CA hoặc khóa công khai nào được chấp nhận làm điểm kết thúc.

Trust anchor thường được phân phối thông qua:

- Kho tin cậy của hệ điều hành hoặc thiết bị.
- Cấu hình do tổ chức quản trị và phân phối qua kênh được bảo vệ.
- Cơ chế đăng ký hoặc cài đặt có phê duyệt trong một miền quản trị.
- Cấu hình ứng dụng được kiểm soát, với quy trình cập nhật và thu hồi rõ ràng.

Không nên thêm một CA vào trust store chỉ vì chứng chỉ đích không xây dựng được đường dẫn. Trước khi tin cậy một CA mới, cần xác minh danh tính, khóa công khai, phạm vi phát hành, nguồn phân phối và phê duyệt của tổ chức.

Một số lưu ý:

- Root CA tự ký không tự động đáng tin; điểm tin cậy đến từ cấu hình của bên nhận.
- Chứng chỉ trung gian do đối tác gửi không tự động trở thành trust anchor.
- Trust anchor có thể bao gồm thông tin tin cậy bổ sung ngoài nội dung chứng chỉ, chẳng hạn giới hạn chính sách hoặc mục đích.
- Thay đổi kho trust anchor có thể làm thay đổi kết quả xác thực của nhiều chứng chỉ; cần quản lý như thay đổi bảo mật trọng yếu.
- Nếu có nhiều trust anchor cùng có thể kết thúc một đường dẫn, hệ thống phải áp dụng chính sách ưu tiên hoặc đánh giá riêng từng đường dẫn.

## 7. Nhiều issuer ứng viên và chứng chỉ cross-sign

Một CA có thể có nhiều chứng chỉ CA đại diện cho cùng một danh tính hoặc khóa công khai, nhưng được ký bởi các CA cấp trên khác nhau. Đây là tình huống thường gặp trong quá trình chuyển đổi hạ tầng PKI hoặc duy trì khả năng tương thích giữa các miền tin cậy.

Ví dụ, cùng một CA trung gian có thể có hai chứng chỉ:

```text
                    ┌─ Intermediate-A, được Root-Old ký
Chứng chỉ đích ─────┤
                    └─ Intermediate-A, được Root-New ký

Đường dẫn A: Leaf → Intermediate-A → Root-Old
Đường dẫn B: Leaf → Intermediate-A → Root-New
```

Path builder có thể tìm thấy cả hai nhánh. Mỗi nhánh có thể khác nhau về thời hạn, thuật toán, chính sách và điểm neo cuối cùng. Bên tin cậy có thể chấp nhận `Root-New` nhưng không còn chấp nhận `Root-Old`, hoặc ngược lại tùy cấu hình và thời điểm.

Vì vậy, path builder không nên chỉ chọn chứng chỉ đầu tiên có tên Subject khớp. Nó cần xem xét AKI/SKI, chữ ký, nguồn chứng chỉ, khả năng nối tiếp và tập trust anchor. Nếu một nhánh không đạt, có thể thử nhánh khác trong giới hạn cho phép. Việc một đường dẫn thất bại không đồng nghĩa mọi đường dẫn từ chứng chỉ đích đều thất bại.

Tuy nhiên, không được nới lỏng trust store hoặc bỏ qua chính sách chỉ để một nhánh có thể kết thúc ở một root nào đó. Tập điểm neo được chấp nhận phải được xác định độc lập với quá trình tìm kiếm.

## 8. Vòng lặp, đường dẫn quá dài và giới hạn tìm kiếm

Nguồn chứng chỉ có thể chứa dữ liệu trùng lặp, sai cấu trúc hoặc các quan hệ phát hành tạo thành nhánh không thể kết thúc. Một path builder không có giới hạn có thể lặp vô hạn, tiêu tốn tài nguyên hoặc truy xuất mạng quá nhiều.

Các biện pháp kiểm soát thường cần có:

- **Phát hiện vòng lặp:** theo dõi chứng chỉ hoặc khóa đã xuất hiện trong nhánh hiện tại; không tiếp tục mở rộng một trạng thái đã gặp mà không có tiến triển.
- **Giới hạn độ sâu:** đặt giới hạn số cấp CA hoặc số bước tìm kiếm phù hợp với chính sách và cấu trúc PKI dự kiến.
- **Giới hạn số ứng viên:** tránh thử không giới hạn chứng chỉ có tên issuer giống nhau.
- **Giới hạn thời gian:** đặt thời gian tối đa cho việc tìm kiếm và truy xuất chứng chỉ từ nguồn ngoài.
- **Giới hạn kích thước:** giới hạn kích thước phản hồi và số chứng chỉ được nạp từ mỗi nguồn.
- **Giới hạn truy xuất mạng:** chỉ truy cập các nguồn được phép; tránh để dữ liệu AIA tùy ý khiến hệ thống truy cập địa chỉ nội bộ hoặc dịch vụ không mong muốn.
- **Bộ nhớ đệm có kiểm soát:** tránh truy xuất lặp, nhưng phải xử lý chứng chỉ cũ và dữ liệu bị thay thế.
- **Ghi nhận lý do dừng:** phân biệt không có issuer, vòng lặp, vượt giới hạn, lỗi mạng và không đạt trust anchor.

Giới hạn tìm kiếm là cơ chế bảo vệ tính sẵn sàng. Khi vượt giới hạn, hệ thống không nên tự động chấp nhận đường dẫn chưa hoàn chỉnh hoặc bỏ qua kiểm tra. Kết quả cần được xem là không thể xây dựng đường dẫn theo chính sách hiện tại.

## 9. Xây dựng đường dẫn không thay thế kiểm tra tính hợp lệ

Path building trả lời câu hỏi “có thể nối chứng chỉ đích tới điểm neo nào?”. Path validation trả lời câu hỏi “đường dẫn đã chọn có đáp ứng các quy tắc và chính sách xác thực hay không?”. Sau khi xây dựng đường dẫn, hệ thống vẫn cần kiểm tra ít nhất:

- Chữ ký trên từng chứng chỉ có hợp lệ theo khóa công khai của issuer tương ứng không.
- Thời điểm xác thực có nằm trong thời hạn của các chứng chỉ trên đường dẫn không.
- Chứng chỉ CA có `Basic Constraints` và `Key Usage` phù hợp để phát hành chứng chỉ cấp dưới không.
- `pathLenConstraint`, `Name Constraints` và các chính sách chứng chỉ có được tuân thủ không.
- Các phần mở rộng critical có được hiểu và xử lý đúng không.
- Thuật toán, độ dài khóa và tham số có được chính sách cho phép không.
- Chứng chỉ có bị thu hồi theo cơ chế và chính sách đang áp dụng không.
- Chứng chỉ đích có phù hợp với mục đích sử dụng và danh tính mong đợi không.
- Chủ thể có chứng minh được quyền kiểm soát khóa riêng tương ứng trong phiên hiện tại không.

Một path builder có thể dùng một số điều kiện như `Basic Constraints`, `Key Usage` hoặc chữ ký để loại sớm ứng viên không phù hợp. Nhưng bước lọc trong quá trình tìm kiếm không thay thế việc validation đầy đủ theo thuật toán và chính sách.

## 10. Ví dụ: tìm chứng chỉ trung gian còn thiếu

Giả sử bên nhận có chứng chỉ đích `service.example.org`, nhưng bên gửi chỉ cung cấp chứng chỉ này. Chứng chỉ đích ghi `Issuer = Intermediate-A`. Bên nhận có trust anchor `Root-Org` trong kho tin cậy.

Quá trình có thể diễn ra như sau:

1. Path builder đọc Issuer của chứng chỉ đích và tìm chứng chỉ có Subject tương ứng với `Intermediate-A`.
2. Kho cục bộ không có ứng viên phù hợp.
3. Nếu chính sách cho phép, path builder đọc thông tin AIA `caIssuers` để tìm nguồn chứng chỉ phát hành.
4. Chứng chỉ CA nhận được được phân tích và kiểm tra Subject, AKI/SKI cùng chữ ký trên chứng chỉ đích.
5. Nếu ứng viên xác minh được chữ ký, path builder tiếp tục tìm issuer của `Intermediate-A`.
6. Chứng chỉ issuer tiếp theo nối tới `Root-Org` đã cấu hình.
7. Path builder trả về đường dẫn ứng viên `service.example.org → Intermediate-A → Root-Org`.
8. Path validation kiểm tra đầy đủ chữ ký, thời hạn, quyền CA, ràng buộc, chính sách và các điều kiện liên quan.
9. Ứng dụng tiếp tục kiểm tra danh tính dịch vụ, mục đích sử dụng, trạng thái thu hồi và bằng chứng sở hữu khóa.

Nếu bước truy xuất AIA không thành công, hệ thống không được tự coi chứng chỉ đích là hợp lệ. Kết quả là chưa xây dựng được đường dẫn hoàn chỉnh; cần kiểm tra cấu hình nguồn chứng chỉ hoặc yêu cầu bên gửi cung cấp intermediate phù hợp.

## 11. Ví dụ: có nhiều đường dẫn nhưng chỉ một điểm neo được chấp nhận

Giả sử một chứng chỉ đích có thể nối qua CA trung gian được cross-sign bởi hai root khác nhau. Kho trust anchor của tổ chức chỉ chấp nhận `Root-New`.

| Đường dẫn ứng viên | Kết quả tìm kiếm | Đánh giá điểm kết thúc |
|---|---|---|
| Leaf → Intermediate-A → Root-Old | Có thể xây dựng | Không được chấp nhận nếu `Root-Old` không thuộc tập trust anchor |
| Leaf → Intermediate-A → Root-New | Có thể xây dựng | Có thể tiếp tục validation vì `Root-New` được chấp nhận |

Path builder nên tìm được nhánh nối tới `Root-New` nếu chứng chỉ cần thiết có sẵn. Sau đó validation đánh giá nhánh này. Không nên dừng ở nhánh đầu tiên chỉ vì nó nối được về mặt tên, cũng không nên chấp nhận `Root-Old` chỉ vì nhánh đó dễ tìm hơn.

## 12. Xử lý lỗi xây dựng đường dẫn

Thông báo lỗi cần mô tả đúng giai đoạn thất bại. Một số tình huống và hướng xử lý:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy issuer cho chứng chỉ hiện tại | Thiếu intermediate, kho chứng chỉ không đầy đủ hoặc tên issuer không khớp | Kiểm tra chứng chỉ được gửi, kho intermediate và nguồn phân phối được phép |
| Có nhiều issuer cùng Subject | Cross-sign hoặc nhiều CA dùng tên tương tự | So sánh AKI/SKI, khóa công khai, chữ ký và đường dẫn tới trust anchor |
| Tìm được intermediate nhưng không nối lên root | Thiếu chứng chỉ cấp trên hoặc trust anchor không có trong cấu hình | Kiểm tra nguồn issuer tiếp theo và tập trust anchor được quản trị |
| AIA không truy cập được | Mạng, DNS, máy chủ phân phối hoặc chính sách truy cập | Kiểm tra nguồn phân phối, quyền truy cập và phương án cung cấp intermediate đáng tin |
| Đường dẫn lặp hoặc vượt độ sâu | Dữ liệu chứng chỉ bất thường hoặc tìm kiếm không được giới hạn | Kiểm tra nhánh lặp, giới hạn tìm kiếm và dữ liệu trùng |
| Chỉ có đường dẫn tới CA không được chấp nhận | Chứng chỉ issuer nối tới root ngoài trust store | Xác minh chính sách tin cậy; không tự động thêm root |
| Đường dẫn được xây dựng nhưng validation thất bại | Hết hạn, chữ ký sai, ràng buộc CA, chính sách hoặc thu hồi | Chẩn đoán ở bước validation, không nhầm với thiếu issuer |

Khi xử lý lỗi, không nên tắt xác minh chứng chỉ, bỏ qua lỗi chữ ký hoặc tự động thêm mọi chứng chỉ CA vào kho tin cậy. Những cách làm này có thể biến lỗi cấu hình thành lỗ hổng xác thực.

## 13. An toàn khi truy xuất chứng chỉ từ nguồn ngoài

Truy xuất chứng chỉ qua AIA hoặc dịch vụ phân phối có thể giúp hoàn thiện đường dẫn, nhưng cũng mở ra rủi ro về tính sẵn sàng, quyền riêng tư và truy cập mạng.

Một path builder an toàn nên:

- Chỉ truy xuất từ nguồn và giao thức được chính sách cho phép.
- Áp dụng giới hạn thời gian, kích thước và số lần truy vấn.
- Kiểm tra định dạng và kích thước dữ liệu trước khi phân tích sâu.
- Không tin chứng chỉ chỉ vì nó được tải từ địa chỉ ghi trong chứng chỉ khác.
- Không để URL do dữ liệu không tin cậy cung cấp truy cập tùy ý vào mạng nội bộ hoặc dịch vụ quản trị.
- Cân nhắc việc truy xuất làm lộ cho bên ngoài biết thời điểm và loại chứng chỉ mà hệ thống đang kiểm tra.
- Lưu cache có thời hạn và có cơ chế làm mới, tránh sử dụng dữ liệu đã bị thay thế.
- Ghi nhận nguồn và kết quả truy xuất để hỗ trợ điều tra mà không lưu dữ liệu nhạy cảm không cần thiết.

Trong môi trường hạn chế mạng, có thể phân phối trước intermediate qua kênh quản trị được bảo vệ hoặc yêu cầu bên trình chứng chỉ gửi đầy đủ chuỗi cần thiết. Dù dùng cách nào, trust anchor vẫn phải đến từ cấu hình tin cậy độc lập.

## 14. Kiểm thử hành vi của path builder

Kiểm thử nên bao gồm cả đường dẫn đơn giản và các tình huống có nhiều ứng viên. Mục tiêu là xác minh path builder tìm đúng đường dẫn tới trust anchor được chấp nhận, báo lỗi rõ ràng khi thiếu dữ liệu và không mở rộng niềm tin ngoài chính sách.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Leaf có một intermediate và một trust anchor phù hợp | Tìm được đường dẫn hoàn chỉnh |
| Thiếu intermediate trong kho nhưng có trong nguồn được phép | Tìm và bổ sung được chứng chỉ issuer |
| Thiếu intermediate và không có nguồn hợp lệ | Báo không xây dựng được đường dẫn; không tự chấp nhận leaf |
| Có hai intermediate cùng Subject nhưng khác khóa | Chọn ứng viên dựa trên thông tin khóa và xác minh chữ ký, không chỉ dựa vào tên |
| Có hai đường dẫn cross-sign | Đánh giá từng nhánh theo tập trust anchor; không tin root ngoài cấu hình |
| Chứng chỉ ứng viên có tên issuer phù hợp nhưng chữ ký không hợp lệ | Loại ứng viên đó |
| Dữ liệu tạo thành vòng lặp | Dừng nhánh và báo lỗi phù hợp, không lặp vô hạn |
| Nguồn AIA chậm hoặc không khả dụng | Dừng theo giới hạn thời gian; báo thiếu dữ liệu hoặc nguồn không khả dụng |
| Có nhiều ứng viên bất thường | Áp dụng giới hạn tìm kiếm và ghi nhận kết quả |
| Root do đối tác gửi nhưng không nằm trong trust store | Không tự thêm root làm trust anchor |
| Đường dẫn xây dựng thành công nhưng chứng chỉ hết hạn | Path validation từ chối theo thời điểm kiểm tra |

Kiểm thử cần tách kết quả xây dựng khỏi kết quả validation. Ví dụ, khi intermediate hết hạn, path builder vẫn có thể tìm và nối được đường dẫn; validation mới là bước từ chối vì thời hạn. Cách phân biệt này giúp xác định đúng thành phần cần sửa.

## 15. Danh sách rà soát trước khi chấp nhận đường dẫn

Trước khi dùng đường dẫn chứng chỉ trong quyết định xác thực, hãy xác nhận:

- Chứng chỉ đích và danh tính mong đợi được lấy từ ngữ cảnh đáng tin cậy.
- Tập trust anchor được cấu hình độc lập và được quản trị có kiểm soát.
- Các nguồn chứng chỉ issuer được xác định rõ; chứng chỉ gửi kèm và chứng chỉ tải về chỉ là ứng viên.
- Path builder kiểm tra Subject/Issuer, AKI/SKI và xác minh chữ ký khi chọn issuer.
- Có thể xử lý nhiều issuer, cross-sign và nhiều đường dẫn ứng viên.
- Có giới hạn độ sâu, vòng lặp, số ứng viên, kích thước và thời gian truy xuất.
- AIA hoặc nguồn ngoài chỉ được truy cập theo chính sách, không tạo đường truy cập mạng tùy ý.
- Đường dẫn được xây dựng kết thúc tại trust anchor được chấp nhận.
- Path validation kiểm tra đầy đủ chữ ký, thời hạn, quyền CA, ràng buộc và chính sách.
- Kiểm tra thu hồi, mục đích sử dụng, danh tính SAN và bằng chứng sở hữu khóa được thực hiện theo yêu cầu.
- Lỗi thiếu dữ liệu được phân biệt với lỗi validation và lỗi chính sách.
- Không có thao tác tự động thêm root hoặc bỏ qua xác minh để làm cho đường dẫn thành công.

Xây dựng đường dẫn chứng chỉ là quá trình tìm các chứng chỉ issuer, nối chúng theo quan hệ mật mã và xác định đường dẫn có thể kết thúc tại một trust anchor đã được bên tin cậy chấp nhận. Nguồn chứng chỉ, AKI/SKI, chữ ký, cross-sign và giới hạn tìm kiếm đều ảnh hưởng đến kết quả. Sau khi tìm được đường dẫn, hệ thống vẫn phải thực hiện validation và các kiểm tra theo ngữ cảnh trước khi chấp nhận danh tính. Giữ rõ ranh giới này giúp PKI vừa linh hoạt trong việc tìm chứng chỉ vừa chặt chẽ trong quyết định tin cậy.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 4158 — Internet X.509 Public Key Infrastructure: Certification Path Building.
