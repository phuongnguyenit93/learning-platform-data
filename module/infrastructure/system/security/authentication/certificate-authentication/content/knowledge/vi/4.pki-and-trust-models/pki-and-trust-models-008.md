# Phân biệt xây dựng chuỗi chứng chỉ với kiểm tra tính hợp lệ của chuỗi

Trong xác thực bằng chứng chỉ số, bên tin cậy thường nhận được chứng chỉ của chủ thể cùng một số chứng chỉ CA trung gian. Để quyết định có chấp nhận danh tính hay không, hệ thống cần thực hiện hai công việc khác nhau: **xây dựng đường dẫn chứng chỉ** (certificate path building) và **kiểm tra tính hợp lệ của đường dẫn** (certificate path validation). Xây dựng đường dẫn tìm các chứng chỉ phát hành có thể nối chứng chỉ chủ thể tới một điểm tin cậy. Kiểm tra tính hợp lệ đánh giá đường dẫn đã chọn theo quy tắc X.509, trust anchor, mục đích sử dụng và chính sách của bên tin cậy.

Hai công việc có liên quan nhưng không thay thế nhau. Tìm được một chuỗi có quan hệ issuer/subject không có nghĩa chuỗi đó hợp lệ. Ngược lại, một chứng chỉ có thể đáp ứng các điều kiện mật mã và chính sách nhưng hệ thống chưa thể kiểm tra vì thiếu chứng chỉ trung gian để xây dựng đường dẫn. Phân biệt hai giai đoạn giúp chẩn đoán lỗi PKI chính xác và tránh chấp nhận chứng chỉ chỉ vì đã tìm thấy một chuỗi trông có vẻ hợp lý.

## 1. Các thuật ngữ cần phân biệt

Trong bài học này, “chuỗi chứng chỉ” thường được dùng theo cách nói thông dụng. Về mặt kỹ thuật, một đường dẫn chứng thực (certification path) là một chuỗi chứng chỉ có thứ tự, bắt đầu từ chứng chỉ chủ thể cần xác thực và nối qua các CA phát hành tới một trust anchor được bên tin cậy chấp nhận.

| Thuật ngữ | Ý nghĩa |
|---|---|
| Chứng chỉ đích (target certificate) | Chứng chỉ của chủ thể mà bên tin cậy đang muốn xác thực, thường là chứng chỉ người dùng, máy chủ, thiết bị hoặc dịch vụ |
| Chứng chỉ phát hành (issuer certificate) | Chứng chỉ CA có khóa công khai được dùng để xác minh chữ ký của chứng chỉ cấp dưới |
| Chứng chỉ trung gian (intermediate CA certificate) | Chứng chỉ của CA nằm giữa chứng chỉ đích và trust anchor |
| Đường dẫn chứng thực (certification path) | Chuỗi chứng chỉ được sắp xếp theo quan hệ phát hành để có thể kiểm tra từ chủ thể tới trust anchor |
| Trust anchor | Điểm tin cậy được cấu hình hoặc chấp nhận độc lập bởi bên tin cậy; thường gồm khóa công khai CA gốc và các tham số tin cậy liên quan |
| Path building | Quá trình tìm kiếm, chọn và sắp xếp các chứng chỉ ứng viên thành một hoặc nhiều đường dẫn có thể kiểm tra |
| Path validation | Quá trình đánh giá một đường dẫn cụ thể theo thuật toán và chính sách xác thực để quyết định đường dẫn có được chấp nhận hay không |

Trust anchor là đầu vào của quyết định xác thực, không đơn thuần là chứng chỉ cuối cùng mà đối tác gửi kèm. Một chứng chỉ tự ký chỉ trở thành điểm tin cậy khi được bên tin cậy đưa vào cấu hình trust anchor qua một quy trình quản trị đáng tin cậy. Chữ ký tự xác minh được không tự tạo ra sự tin cậy.

## 2. Xây dựng chuỗi chứng chỉ làm nhiệm vụ gì?

Path building tìm cách nối chứng chỉ đích với một trust anchor có thể chấp nhận. Hệ thống cần tìm các chứng chỉ CA có khả năng là bên phát hành của chứng chỉ hiện tại, rồi tiếp tục tìm bên phát hành của CA đó cho đến khi đạt trust anchor hoặc không còn ứng viên phù hợp.

Một đường dẫn đơn giản có thể được hình dung như sau:

```text
Chứng chỉ đích
    │ được phát hành bởi
    ▼
CA trung gian A
    │ được phát hành bởi
    ▼
CA trung gian B
    │ được phát hành bởi
    ▼
Trust anchor đã cấu hình
```

Các chứng chỉ trung gian có thể đến từ nhiều nguồn:

- Các chứng chỉ được gửi cùng chứng chỉ đích trong quá trình bắt tay hoặc trao đổi dữ liệu.
- Kho chứng chỉ cục bộ hoặc kho chứng chỉ của tổ chức.
- Bộ nhớ đệm từ những lần xác thực trước.
- Kho lưu trữ hoặc dịch vụ phân phối chứng chỉ được hệ thống cho phép truy vấn.
- Địa chỉ phân phối chứng chỉ được tham chiếu trong phần mở rộng Authority Information Access (AIA), nếu chính sách cho phép truy xuất.

Path builder thường xem xét tên issuer của chứng chỉ hiện tại, tên subject của chứng chỉ ứng viên và các thông tin hỗ trợ như Authority Key Identifier (AKI) và Subject Key Identifier (SKI). Chữ ký có thể được kiểm tra sớm để loại bỏ ứng viên không phù hợp. Tuy nhiên, những phép so khớp này chỉ giúp tìm đường dẫn; chúng không thay thế toàn bộ bước kiểm tra tính hợp lệ.

Việc xây dựng đường dẫn có thể trả về một đường dẫn ứng viên, nhiều đường dẫn ứng viên, đường dẫn chưa hoàn chỉnh hoặc không tìm thấy đường dẫn. Cách tìm kiếm, thứ tự ưu tiên và nguồn dữ liệu cụ thể có thể khác nhau giữa các hệ thống. Điều quan trọng là kết quả xây dựng phải được chuyển sang bước validation trước khi danh tính được chấp nhận.

## 3. Kiểm tra tính hợp lệ của chuỗi làm nhiệm vụ gì?

Path validation nhận một đường dẫn chứng thực và đánh giá xem đường dẫn đó có thể được tin cậy trong ngữ cảnh hiện tại hay không. Việc đánh giá cần một trust anchor, thời điểm xác thực, chính sách chứng chỉ và mục đích sử dụng. Thuật toán xác thực đường dẫn trong hồ sơ X.509 kiểm tra các chứng chỉ trên đường dẫn theo những điều kiện cụ thể, từ phía trust anchor tới chứng chỉ đích.

Các nhóm kiểm tra thường gồm:

1. **Chữ ký và quan hệ phát hành:** chữ ký của mỗi chứng chỉ cấp dưới phải xác minh được bằng khóa công khai của CA cấp trên tương ứng. Quan hệ issuer/subject và thông tin định danh khóa phải nhất quán.
2. **Thời hạn hiệu lực:** thời điểm xác thực phải nằm trong khoảng `notBefore` và `notAfter` của các chứng chỉ trên đường dẫn, theo quy tắc thời gian áp dụng.
3. **Quyền CA:** chứng chỉ được dùng để phát hành chứng chỉ khác phải có `Basic Constraints` phù hợp, đặc biệt `cA = TRUE`; mục đích khóa phải cho phép ký chứng chỉ theo `Key Usage`, nếu phần mở rộng đó hiện diện và được yêu cầu.
4. **Giới hạn đường dẫn:** `pathLenConstraint` giới hạn số CA trung gian được phép nằm dưới một CA nhất định theo quy tắc X.509.
5. **Ràng buộc tên:** `Name Constraints` có thể giới hạn miền tên mà CA trung gian được phép cấp, ví dụ chỉ cho phép một số miền DNS hoặc loại định danh nhất định.
6. **Chính sách chứng chỉ:** các chính sách và ràng buộc chính sách trên đường dẫn phải phù hợp với chính sách ban đầu mà bên tin cậy yêu cầu.
7. **Phần mở rộng critical:** bên xác thực phải xử lý các phần mở rộng được đánh dấu critical; nếu không hiểu hoặc không thể xử lý một phần mở rộng critical, không được âm thầm bỏ qua nó.
8. **Thuật toán và tham số mật mã:** thuật toán chữ ký, độ dài khóa và tham số phải đáp ứng chính sách bảo mật hiện hành.

Ngoài thuật toán path validation, ứng dụng thường còn cần kiểm tra mục đích chứng chỉ và danh tính đích. Ví dụ, `Extended Key Usage` phải phù hợp với vai trò xác thực máy chủ hoặc máy khách; tên DNS hay địa chỉ IP cần khớp với danh tính dịch vụ mong đợi. Những kiểm tra theo mục đích ứng dụng này phải được áp dụng cùng kết quả xác thực đường dẫn, không thể bỏ qua chỉ vì đường dẫn X.509 đã hợp lệ.

Kiểm tra thu hồi cũng cần được thực hiện theo chính sách. CRL hoặc OCSP có thể cung cấp trạng thái thu hồi của chứng chỉ. Trong hồ sơ X.509, kiểm tra thu hồi được mô tả riêng với thuật toán xác thực đường dẫn; nhiều hệ thống triển khai nó như một phần của quy trình xác minh chứng chỉ tổng thể. Bên tin cậy cần quyết định cách xử lý khi không lấy được thông tin trạng thái hoặc trạng thái không xác định.

## 4. Vì sao xây dựng được chuỗi chưa có nghĩa là chuỗi hợp lệ?

Path building tập trung vào việc tìm các chứng chỉ có thể nối với nhau. Một chuỗi có thể trông đúng về tên issuer/subject nhưng vẫn không đáp ứng các điều kiện tin cậy. Ví dụ:

- CA trung gian có chữ ký hợp lệ nhưng chứng chỉ đã hết hạn.
- Chứng chỉ trung gian không có `Basic Constraints` cho phép làm CA.
- CA trung gian có `pathLenConstraint` không cho phép số cấp CA xuất hiện bên dưới.
- `Name Constraints` của CA không cho phép tên dịch vụ trong chứng chỉ đích.
- Chứng chỉ đích có mục đích sử dụng không phù hợp với phiên xác thực.
- Chữ ký có thể xác minh về mặt toán học nhưng thuật toán hoặc độ dài khóa không còn được chính sách chấp nhận.
- Đường dẫn kết thúc ở một CA không thuộc tập trust anchor của bên tin cậy.
- Một chứng chỉ trên đường dẫn đã bị thu hồi theo trạng thái được bên tin cậy kiểm tra.

Ví dụ, hệ thống tìm được chứng chỉ đích do `Intermediate-A` ký và chứng chỉ `Intermediate-A` do `Root-X` ký. Quan hệ phát hành và chữ ký có thể đúng. Nhưng nếu `Root-X` không nằm trong kho trust anchor được chấp nhận, hệ thống không có cơ sở để tin cậy đường dẫn đó. Đường dẫn đã được xây dựng nhưng chưa thể được chấp nhận.

Tương tự, một chuỗi có thể nối tới đúng root CA nhưng chứng chỉ trung gian đã hết hạn. Việc tìm thấy root không làm hết hạn biến mất. Path validation phải từ chối đường dẫn theo thời điểm xác thực và chính sách áp dụng.

## 5. Vì sao một chuỗi có thể hợp lệ nhưng hệ thống chưa xây dựng được?

Một đường dẫn có thể đáp ứng các điều kiện xác thực nếu có đủ chứng chỉ, nhưng path builder không tìm được đường dẫn vì thiếu dữ liệu hoặc không có quyền truy cập nguồn chứng chỉ cần thiết.

Các tình huống phổ biến:

- Máy chủ chỉ gửi chứng chỉ đích mà không gửi CA trung gian cần thiết.
- Chứng chỉ trung gian không có trong kho cục bộ và hệ thống không thể truy xuất nguồn được tham chiếu.
- Mạng bị gián đoạn hoặc nguồn phân phối chứng chỉ không khả dụng.
- Hệ thống có nhiều chứng chỉ CA cùng tên subject nhưng thiếu thông tin hoặc nguồn dữ liệu để chọn đúng ứng viên.
- Chứng chỉ trung gian được thay thế hoặc cross-sign, nhưng kho cục bộ vẫn giữ dữ liệu cũ hoặc không có đường dẫn thay thế.

Khi đó, lỗi có thể là “không xây dựng được đường dẫn” hoặc “thiếu chứng chỉ phát hành”, chứ chưa chắc chứng chỉ đích có nội dung không hợp lệ. Cần phân biệt lỗi dữ liệu đầu vào với kết quả validation thất bại.

Không nên khắc phục lỗi bằng cách tự động tin cậy chứng chỉ đích hoặc thêm CA bất kỳ vào kho trust anchor. Cách xử lý đúng là xác định chứng chỉ trung gian còn thiếu, kiểm tra nguồn phân phối và bảo đảm trust anchor đến từ quy trình quản trị độc lập.

## 6. Nhiều đường dẫn ứng viên và chứng chỉ cross-sign

Trong PKI thực tế, cùng một CA trung gian có thể có nhiều chứng chỉ phát hành khác nhau. Ví dụ, cùng một khóa công khai và danh tính CA có thể được một root CA mới và một root CA cũ ký trong các giai đoạn chuyển đổi. Các chứng chỉ này được gọi là cross-signed certificates trong nhiều mô hình triển khai.

Path builder có thể tìm được nhiều đường dẫn:

```text
                         ┌─ Intermediate-A (được Root-Old ký)
Chứng chỉ đích ──────────┤
                         └─ Intermediate-A (được Root-New ký)

Đường dẫn 1: Leaf → Intermediate-A → Root-Old
Đường dẫn 2: Leaf → Intermediate-A → Root-New
```

Hai đường dẫn có thể khác nhau về trust anchor, thời hạn chứng chỉ CA, chính sách, khả năng tương thích và trạng thái tin cậy trong từng môi trường. Một bên tin cậy có thể chấp nhận đường dẫn qua `Root-New` nhưng không còn chấp nhận `Root-Old`; bên khác có thể vẫn duy trì trust anchor cũ trong giai đoạn chuyển đổi.

Path builder thường cần thử nhiều ứng viên hoặc áp dụng quy tắc ưu tiên để tìm đường dẫn phù hợp. Path validation phải đánh giá từng đường dẫn ứng viên theo trust anchor và chính sách thực tế. Không nên kết luận rằng một chứng chỉ là không hợp lệ chỉ vì một đường dẫn ứng viên bị từ chối, nếu vẫn còn đường dẫn khác có thể được xây dựng và xác thực thành công.

Ngược lại, không được tiếp tục thử đường dẫn cho tới khi tìm thấy một root dễ chấp nhận bằng cách nới lỏng chính sách. Tập trust anchor và chính sách validation phải được xác định độc lập; builder chỉ tìm đường dẫn phù hợp với tập đó.

## 7. Thứ tự chứng chỉ và vai trò của trust anchor

Một đường dẫn thường được trình bày từ chứng chỉ đích đi lên CA phát hành và CA cấp trên. Khi thuật toán path validation xử lý đường dẫn, các quy tắc thường được áp dụng từ trust anchor tiến xuống chứng chỉ đích để tích lũy ràng buộc và chính sách.

Ví dụ một chuỗi được truyền theo thứ tự thông dụng:

| Vị trí | Chứng chỉ | Vai trò |
|---|---|---|
| 1 | Chứng chỉ máy chủ hoặc chủ thể | Đối tượng cần xác thực |
| 2 | CA trung gian phát hành | Xác minh chữ ký chứng chỉ đích và áp dụng ràng buộc CA |
| 3 | CA trung gian cấp trên (nếu có) | Nối đường dẫn lên cấp cao hơn |
| Điểm kết thúc tin cậy | Trust anchor | Điểm tin cậy được cấu hình độc lập bởi bên xác thực |

Chứng chỉ root thường không cần được gửi trong chuỗi do đối tác cung cấp vì bên tin cậy đã có trust anchor của mình. Việc đối tác gửi kèm một chứng chỉ root không buộc bên nhận phải tin root đó. Bên tin cậy phải lấy trust anchor từ kho hoặc cấu hình do chính mình quản lý.

Một chứng chỉ CA gốc tự ký có thể được kiểm tra tính nhất quán theo cách riêng, nhưng trust anchor được xử lý như đầu vào tin cậy của thuật toán. Không nên mô tả việc “chữ ký tự ký hợp lệ” là bằng chứng đủ để root đáng tin. Sự tin cậy đến từ quyết định quản trị và phân phối khóa công khai gốc an toàn.

## 8. Ví dụ phân biệt hai giai đoạn qua các tình huống

| Tình huống | Kết quả xây dựng đường dẫn | Kết quả kiểm tra tính hợp lệ |
|---|---|---|
| Có chứng chỉ đích, đủ intermediate và tìm được root được cấu hình | Xây dựng thành công | Có thể hợp lệ nếu tất cả chữ ký, thời hạn, ràng buộc, mục đích và chính sách đều đạt |
| Có đủ chứng chỉ nhưng root không thuộc trust store | Có thể xây dựng đường dẫn tới root đó | Không được chấp nhận vì không có trust anchor phù hợp |
| Thiếu intermediate và không truy cập được nguồn phân phối | Không xây dựng được đường dẫn hoàn chỉnh | Chưa thể đánh giá đường dẫn hoàn chỉnh; cần bổ sung chứng chỉ phát hành từ nguồn đáng tin |
| Intermediate hết hạn nhưng vẫn có mặt trong kho | Có thể xây dựng đường dẫn | Validation thất bại theo thời điểm xác thực |
| Intermediate không được phép phát hành CA con | Có thể tìm thấy quan hệ issuer | Validation thất bại do ràng buộc CA hoặc Key Usage không phù hợp |
| Có hai đường dẫn cross-sign, một đường dẫn bị từ chối và một đường dẫn đạt | Builder có thể tìm cả hai | Chỉ đường dẫn đáp ứng trust anchor và chính sách mới được chấp nhận |
| Chứng chỉ đích có SAN không khớp tên dịch vụ | Có thể xây dựng đường dẫn đầy đủ | Path có thể hợp lệ, nhưng xác thực danh tính dịch vụ thất bại ở bước kiểm tra tên |
| Chứng chỉ bị thu hồi | Có thể xây dựng đường dẫn | Bị từ chối nếu chính sách kiểm tra trạng thái xác định chứng chỉ đã thu hồi |

Bảng cho thấy kết quả xây dựng và kết quả xác thực cần được ghi nhận riêng. Một hệ thống có thể báo “không tìm thấy đường dẫn”, “đường dẫn không hợp lệ” hoặc “đường dẫn hợp lệ nhưng danh tính không khớp”. Các trạng thái này dẫn tới cách xử lý khác nhau.

## 9. Thu hồi chứng chỉ là một bước kiểm tra liên quan

Chứng chỉ có thể bị thu hồi trước khi hết hạn nếu khóa riêng bị lộ, danh tính thay đổi, chứng chỉ được cấp sai hoặc CA không còn tin cậy chủ thể. Bên tin cậy có thể kiểm tra trạng thái qua:

- **CRL (Certificate Revocation List):** danh sách chứng chỉ bị thu hồi do CA ký và công bố. Bên xác thực cần kiểm tra chữ ký, phạm vi, thời gian cập nhật và khả năng áp dụng của danh sách.
- **OCSP (Online Certificate Status Protocol):** truy vấn trạng thái của một chứng chỉ qua dịch vụ phản hồi. Bên xác thực cần kiểm tra chữ ký phản hồi, thời điểm hiệu lực và danh tính bên trả lời.
- **Cơ chế trạng thái khác:** một số hệ thống có thể dùng cơ chế trạng thái ngắn hạn, danh sách trạng thái hoặc chính sách nội bộ phù hợp với môi trường.

Việc xây dựng đường dẫn không tự xác định chứng chỉ có bị thu hồi hay không. Path validation theo hồ sơ và chính sách được cấu hình có thể được triển khai cùng các bước kiểm tra thu hồi, nhưng cần phân biệt kết quả: đường dẫn có cấu trúc và chữ ký phù hợp chưa đủ nếu trạng thái thu hồi bắt buộc không đạt.

Nếu không lấy được CRL hoặc OCSP, cách xử lý phụ thuộc chính sách và mức độ rủi ro. Một hệ thống có thể từ chối theo chế độ fail-closed; hệ thống khác có thể có quy tắc tạm thời, giới hạn và giám sát. Không nên âm thầm coi “không kiểm tra được” là “chưa bị thu hồi”.

## 10. Chẩn đoán lỗi theo đúng giai đoạn

Khi xác thực thất bại, cần xác định lỗi xuất hiện ở path building, path validation hay bước kiểm tra ứng dụng sau validation.

| Dấu hiệu | Giai đoạn có khả năng liên quan | Hướng điều tra |
|---|---|---|
| Không tìm thấy issuer cho chứng chỉ đích | Xây dựng đường dẫn | Kiểm tra intermediate có được gửi hoặc có trong nguồn chứng chỉ được phép không |
| Tìm được nhiều issuer ứng viên | Xây dựng đường dẫn | So sánh Subject, Issuer, AKI/SKI, khóa công khai, chữ ký và nguồn gốc ứng viên |
| Không nối được tới trust anchor đã cấu hình | Xây dựng đường dẫn hoặc cấu hình trust | Kiểm tra kho trust anchor và đường dẫn cross-sign; không tự thêm root chưa được phê duyệt |
| Chữ ký chứng chỉ không xác minh được | Validation | Kiểm tra đúng chứng chỉ issuer, tính toàn vẹn dữ liệu, thuật toán và khóa phát hành |
| Chứng chỉ CA không có quyền phát hành | Validation | Kiểm tra Basic Constraints, Key Usage và path length |
| Lỗi thời hạn hoặc thuật toán yếu | Validation | Kiểm tra thời điểm hệ thống, trường validity và chính sách thuật toán |
| Lỗi Name Constraints hoặc certificate policy | Validation | Kiểm tra ràng buộc từ CA cấp trên và chính sách ban đầu |
| Lỗi trạng thái thu hồi | Kiểm tra thu hồi | Kiểm tra CRL/OCSP, chữ ký phản hồi, độ mới và chính sách khi nguồn không khả dụng |
| Tên dịch vụ không khớp SAN | Kiểm tra danh tính ứng dụng | So sánh tên tham chiếu với SAN đúng loại; không dùng CN fallback trái chính sách |
| Chứng chỉ hợp lệ nhưng quyền truy cập bị từ chối | Cấp quyền | Kiểm tra ánh xạ danh tính sang vai trò, tài nguyên và chính sách authorization |

Thông báo lỗi nên giữ đủ thông tin để phân biệt các giai đoạn nhưng không tiết lộ dữ liệu nhạy cảm. Ví dụ, log quản trị có thể ghi thiếu chứng chỉ trung gian hoặc lỗi ràng buộc CA; thông báo gửi cho người dùng có thể ngắn gọn hơn. Không ghi khóa riêng, mật khẩu hoặc nội dung bí mật vào log để hỗ trợ chẩn đoán.

## 11. Quy trình kiểm tra một đường dẫn chứng chỉ

Một quy trình vận hành có thể tổ chức theo các bước sau:

1. **Xác định mục tiêu:** lấy chứng chỉ đích và danh tính mong đợi từ phiên hoặc cấu hình đáng tin cậy.
2. **Thu thập ứng viên:** lấy các chứng chỉ issuer có thể liên quan từ dữ liệu được gửi, kho cục bộ hoặc nguồn phân phối được cho phép.
3. **Xây dựng đường dẫn:** sắp xếp các chứng chỉ ứng viên theo quan hệ phát hành và tìm đường dẫn tới trust anchor đã cấu hình.
4. **Chọn đường dẫn ứng viên:** nếu có nhiều đường dẫn, đánh giá chúng theo tập trust anchor và chính sách đã xác định; không tự thay đổi tập tin cậy để làm cho một đường dẫn đạt.
5. **Xác thực đường dẫn:** kiểm tra chữ ký, thời hạn, quyền CA, path length, name constraints, certificate policies, phần mở rộng critical và chính sách thuật toán.
6. **Kiểm tra trạng thái và mục đích:** áp dụng chính sách thu hồi, EKU, Key Usage và các yêu cầu của ứng dụng.
7. **Xác minh danh tính đích:** đối chiếu SAN hoặc định danh phù hợp với danh tính mong đợi.
8. **Xác minh quyền kiểm soát khóa:** hoàn tất bằng chứng sở hữu khóa riêng theo giao thức, gắn với phiên hiện tại.
9. **Ra quyết định và ghi nhận:** chỉ chấp nhận khi tất cả điều kiện bắt buộc đạt; ghi nhận giai đoạn thất bại nếu bị từ chối.

Trong thực tế, một thư viện hoặc thiết bị có thể kết hợp nhiều bước trong cùng một lời gọi. Ranh giới khái niệm vẫn hữu ích: tìm đường dẫn là công việc chọn dữ liệu và thứ tự; validation là công việc đánh giá đường dẫn theo điểm tin cậy và chính sách; các kiểm tra mục đích, danh tính, thu hồi và quyền truy cập bổ sung quyết định kết quả cuối cùng của phiên.

## 12. Những hiểu lầm thường gặp

- **“Có chuỗi là đáng tin”:** một chuỗi có thể nối được nhưng vẫn vi phạm thời hạn, ràng buộc CA, chính sách hoặc trust anchor.
- **“Chỉ cần chữ ký CA hợp lệ”:** chữ ký là một điều kiện; còn phải xác minh đường dẫn tới trust anchor được chấp nhận và kiểm tra các ràng buộc.
- **“Root do đối tác gửi là root tin cậy”:** bên tin cậy tự quản lý trust anchor; dữ liệu do đối tác gửi không tự thay đổi cấu hình tin cậy.
- **“Thiếu intermediate nghĩa là chứng chỉ đích chắc chắn sai”:** có thể chỉ là thiếu dữ liệu để xây dựng đường dẫn; cần phân biệt với validation failure.
- **“Một đường dẫn bị từ chối nghĩa là mọi đường dẫn đều bị từ chối”:** chứng chỉ cross-sign có thể tạo ra nhiều đường dẫn; mỗi đường dẫn cần được đánh giá theo chính sách.
- **“Path validation tự động kiểm tra mọi điều kiện ứng dụng”:** tên dịch vụ, EKU, trạng thái thu hồi, proof of possession và authorization có thể là các bước riêng trong quy trình tổng thể.
- **“Không lấy được trạng thái thu hồi nghĩa là chứng chỉ chưa bị thu hồi”:** trạng thái không xác định cần được xử lý theo chính sách rõ ràng.
- **“Có thể nới lỏng trust store để sửa lỗi”:** thêm trust anchor tùy tiện làm thay đổi ranh giới tin cậy và có thể mở đường cho chứng chỉ giả mạo.

## 13. Danh sách rà soát

Khi thiết kế hoặc vận hành xác thực chứng chỉ, hãy xác nhận:

- Chứng chỉ đích và danh tính mong đợi được xác định rõ.
- Nguồn chứng chỉ trung gian được kiểm soát và có thể truy xuất khi cần.
- Path builder có thể xử lý nhiều ứng viên và đường dẫn cross-sign.
- Trust anchor đến từ cấu hình quản trị độc lập, không được tin chỉ vì đối tác gửi kèm.
- Path validation kiểm tra chữ ký, thời hạn, quyền CA, path length, name constraints, chính sách và phần mở rộng critical.
- Chính sách thuật toán, mục đích sử dụng và trạng thái thu hồi được áp dụng.
- Danh tính dịch vụ được đối chiếu với SAN hoặc định danh phù hợp.
- Bằng chứng sở hữu khóa riêng được ràng buộc với phiên xác thực.
- Lỗi xây dựng đường dẫn được phân biệt với lỗi validation, lỗi thu hồi và lỗi cấp quyền.
- Log phục vụ chẩn đoán không làm lộ khóa riêng, mật khẩu hoặc dữ liệu bí mật.

Xây dựng chuỗi chứng chỉ trả lời câu hỏi “có thể nối các chứng chỉ nào để đi tới một điểm tin cậy?”. Kiểm tra tính hợp lệ trả lời câu hỏi “đường dẫn đó có đáp ứng quy tắc X.509 và chính sách của bên tin cậy hay không?”. Chỉ khi phân biệt và thực hiện đầy đủ cả hai, hệ thống mới có cơ sở đáng tin cậy để dùng chứng chỉ trong xác thực.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile, đặc biệt phần xây dựng và xác thực đường dẫn chứng thực.
- RFC 4158 — Internet X.509 Public Key Infrastructure: Certification Path Building.
