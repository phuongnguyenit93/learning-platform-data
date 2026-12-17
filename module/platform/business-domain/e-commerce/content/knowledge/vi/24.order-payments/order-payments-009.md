# Phân tích đổi phương thức trả tiền khi đã có giao dịch đang chờ

> **Trọng tâm bài học:** Phân tích việc đổi phương thức cho phần tiền còn thiếu của một đơn khi đường thanh toán trước vẫn có thể phát sinh kết quả, thay vì chỉ đổi lựa chọn trên màn hình. **Nguyên tắc cốt lõi:** Giữ nghĩa vụ bán, lần thử thanh toán và khoản thu thật thành các hồ sơ riêng; chỉ mở đường mới theo bằng chứng và chính sách đã chốt, đồng thời bảo toàn giá từng dòng, quyền hàng, ưu đãi và nguồn hoàn nếu thu thừa.

## Mục tiêu học tập

- Phân loại được ít nhất bốn tình trạng “đang chờ” theo bằng chứng và khả năng đường cũ còn thu tiền.
- Tính được phần được đổi từ nghĩa vụ đã chấp nhận và các khoản thu đã phân bổ, không thu lại phần khách đã trả.
- Thiết kế luồng chờ đối chiếu, chốt phiên kế hoạch và xử lý yêu cầu gửi lại hoặc hai tab cạnh tranh.
- Đối chiếu được tổng thu thật, phân bổ đáp ứng đơn, tiền thừa và hoàn một phần theo từng nguồn trong một ca có số liệu.
- Viết được tiêu chí nghiệm thu cho tiền đến muộn, đổi COD, hết quyền giữ hàng và hoàn đang chờ mà không làm phát sinh tác động lặp.

## 1. Đổi lựa chọn trên màn hình không có nghĩa giao dịch cũ đã dừng

Khách đặt một đơn, mở trang thanh toán thẻ rồi quay lại chọn chuyển khoản. Màn hình đã hiện mã chuyển khoản mới, nhưng vài phút sau ngân hàng vẫn xác nhận khoản thu thẻ cũ thành công. Nếu cửa hàng chỉ lưu `phương thức = chuyển khoản`, bộ phận hỗ trợ không biết khoản nào được dùng trả đơn, khoản nào là tiền thừa và có cần tiếp tục giao hàng hay không.

Vấn đề nghiệp vụ không phải là thay một nhãn. Đó là **chuyển quyền tiếp tục thanh toán một nghĩa vụ đang tồn tại, trong khi kết quả của đường thanh toán trước có thể chưa rõ**. Phân tích phải bảo vệ đồng thời:

- Khách không bị yêu cầu trả thêm cho phần đã trả đủ.
- Cửa hàng không coi tiền chưa rõ là đã thu, cũng không coi mất phản hồi là thất bại cuối cùng.
- Đơn, giữ tồn và quyền ưu đãi không bị tạo lại chỉ vì khách đổi cách trả tiền.
- Nếu hai khoản thu thật vẫn xảy ra, tiền thừa được nhận diện và xử lý có chứng từ, không bị xóa khỏi lịch sử.

Bài học dùng “đang chờ” theo nghĩa cần phân tích tiếp, không phải một trạng thái duy nhất của mọi nhà cung cấp. Mỗi ca phải xác định đối tượng đang chờ: khách chưa xác nhận, quyền thu chưa dùng, lệnh thu đang xử lý, khoản chuyển khoản chưa đến, hay khoản đã thu nhưng cửa hàng chưa nhận thông báo.

Các mã đơn, số tiền và chính sách dưới đây là dữ kiện giả định để xây dựng đặc tả nghiệp vụ. Chúng không mô tả chính sách chung của mọi ngân hàng hay nền tảng. Những bảo đảm như hủy được giao dịch, chặn được liên kết cũ hoặc thời gian có kết quả phải được xác minh trong hợp đồng của phương thức thực tế.

## 2. Phân biệt những đối tượng thường bị gộp thành “phương thức thanh toán”

### 2.1. Một nghĩa vụ, nhiều lựa chọn và nhiều lần thử

| Đối tượng | Câu hỏi được trả lời | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| Đơn và phiên bản nghĩa vụ | Khách đã cam kết trả bao nhiêu, cho hàng và phí nào? | O-2409, nghĩa vụ v1 là 750.000 đồng | Đổi thẻ sang chuyển khoản không tự tạo nghĩa vụ v2 |
| Kế hoạch thanh toán | Dùng nguồn nào để đáp ứng nghĩa vụ? | Số dư 100.000, còn lại 650.000 qua thẻ | Một kế hoạch chưa chứng minh đã có tiền |
| Yêu cầu đổi phương thức | Ai muốn đổi phần nào, từ bản kế hoạch nào? | SW-01 đổi phần 650.000 sang chuyển khoản | Tiếp nhận SW-01 không có nghĩa đã hoàn tất đổi |
| Lần thử thanh toán | Một quá trình cụ thể đã được khởi tạo và có vòng đời riêng | CARD-01, BANK-01 | Một lần thử lỗi không đại diện tiền của toàn đơn |
| Quyền thu hoặc hạn mức được chấp thuận | Có thể thu bao nhiêu theo điều kiện nào? | AUTH-01 được phép thu đến 650.000 | Được chấp thuận không đồng nghĩa đã thu |
| Khoản thu | Tiền đã thu thành công theo nguồn có thẩm quyền | CAP-01 thu 650.000 | Hai thông báo của CAP-01 không phải hai khoản thu |
| Phân bổ thu | Khoản thu nào đang đáp ứng phần nghĩa vụ nào? | BANK-PAY-01 đáp ứng phần còn thiếu | Mọi tiền nhận được đều mặc nhiên là doanh thu của đơn |
| Nghĩa vụ hoàn tiền thừa | Khoản nào cần trả lại vì đã thu vượt nhu cầu? | EX-01 cần hoàn 650.000 | Nghĩa vụ đã lập không chứng minh tiền đã về khách |

Phương thức ưu tiên cho **lần thanh toán tiếp theo** có thể là chuyển khoản, trong khi lịch sử đơn vẫn có lần thử thẻ, quyền thu thẻ đã giải tỏa, khoản thu số dư và khoản hoàn. Không ghi đè các đối tượng đó bằng một trường phương thức hiện hành.

### 2.2. Ba loại thay đổi khác nhau

1. **Đổi công cụ trong cùng phương thức:** dùng thẻ khác hoặc tài khoản khác. Lần thử cũ vẫn cần kết luận riêng; không có ngoại lệ an toàn chỉ vì cùng loại thẻ.
2. **Đổi phương thức cho phần chưa trả:** chuyển phần còn thiếu từ thẻ sang chuyển khoản hoặc COD. Cần xem phương thức mới có được phép dùng cho đơn và trạng thái thực hiện hiện tại không.
3. **Đổi nguồn cho phần đã thu:** khách đã trả đủ nhưng muốn “trả bằng thẻ khác”. Đây không còn là thao tác đổi lựa chọn đơn giản. Có thể liên quan hoàn tiền, thu mới và rủi ro mới; phải theo một chính sách riêng, không tự hoàn rồi thu lại khi người dùng chỉ bấm đổi phương thức.

Đặc tả phải nói rõ thao tác hỗ trợ loại nào. Trong ca chính, cửa hàng chỉ cho đổi **phần nghĩa vụ còn thiếu**, không cho khách tự chuyển khoản đã thu sang một nguồn hoàn tùy ý.

## 3. Phân loại trạng thái cũ trước khi quyết định có được đổi

### 3.1. “Pending” phải được giải nghĩa bằng bằng chứng

| Tình hình đường cũ | Bằng chứng cần có | Hành vi mặc định có thể đặc tả |
|---|---|---|
| Mới chọn phương thức, chưa tạo lần thử bên ngoài | Không có lệnh, phiên hay chỉ dẫn có thể thu tiền | Đổi kế hoạch cho phần còn thiếu, giữ lịch sử lựa chọn cần thiết |
| Có phiên hoặc liên kết chưa dùng | Nguồn xác nhận khả năng vô hiệu hóa và kết quả sau vô hiệu hóa | Ngừng phát hành cho khách; chỉ kết luận đã chặn thu khi có bảo đảm tương ứng |
| Chỉ có quyền thu, chưa thu | Quyền thu hiện hành, số được thu, lệnh thu nào đang chạy | Ngừng thu tiếp; giải tỏa phần chưa dùng nếu được phép; tách trường hợp lệnh thu đã gửi |
| Lệnh thu đã gửi, chưa rõ kết quả | Mã lần thử, mã thao tác, kết quả tra cứu và thông báo | Đưa yêu cầu đổi vào chờ đối chiếu, không mặc định tạo khoản thu mới |
| Đã thu thành công một phần | Giao dịch thành công và phần đã phân bổ | Chỉ chuyển phần chưa được đáp ứng; không thu lại toàn bộ |
| Thất bại hoặc hủy cuối cùng có bảo đảm không phát sinh khoản thu mới | Trạng thái cuối và ý nghĩa do nguồn xác nhận | Có thể mở đường mới sau khi kiểm tra số còn thiếu và điều kiện khác |
| Chuyển khoản chưa khớp | Mã tham chiếu, tài khoản nhận, sổ tiền đến, khả năng vẫn nhận tiền muộn | Không coi xóa mã hiển thị là chặn được chuyển khoản |
| COD đã giao việc cho đối tác | Phiên bản chỉ dẫn thu hộ và xác nhận đối tác tiếp nhận thay đổi | Chờ xác nhận bỏ thu hộ trước khi mời khách trả online cho cùng phần |

Đây là cách tổ chức câu hỏi, không phải lời khẳng định hệ thống nào cũng cho phép mọi hành vi ở cột cuối. Nếu nguồn không có thao tác hủy hoặc không bảo đảm hủy loại trừ khoản thu đang chạy, chính sách phải nêu giới hạn đó.

### 3.2. Ba kết luận cần giữ riêng

- **Đã dừng khởi tạo mới ở phía cửa hàng:** không gửi thêm lệnh thu trên đường cũ.
- **Đã yêu cầu nguồn cũ dừng:** lệnh hủy đã được tiếp nhận hoặc đang xử lý.
- **Đã có kết luận nguồn cũ không thể thu thêm trong phạm vi đã xác định:** có kết quả đủ thẩm quyền và ý nghĩa nghiệp vụ rõ.

Không rút gọn ba kết luận thành một nhãn “đã hủy”. Trường hợp hai chiều đang trao đổi mà mất kết nối phải ở trạng thái chưa rõ cho đến khi có căn cứ mới, hoặc đi vào một chính sách cho phép rủi ro được phê duyệt rõ ràng.

## 4. Chốt phạm vi đổi và những điều không được đổi theo

### 4.1. Phần tiền nào được chuyển?

Một yêu cầu đổi nên chỉ rõ:

- Đơn và phiên bản nghĩa vụ đang áp dụng.
- Phần thanh toán cần đổi, số tiền và tiền tệ.
- Phần đã thu chắc chắn và đang đáp ứng nghĩa vụ.
- Phần đang có khả năng thu nhưng chưa rõ, không nhập vào số đã thu.
- Phương thức đích và công cụ khách chọn nếu cần.
- Ai yêu cầu, quyền thao tác, căn cứ chính sách và bản kế hoạch nền.

Nếu đơn là 750.000 đồng và đã thu số dư 100.000 đồng, đường mới phục vụ phần còn thiếu 650.000 đồng, không phải 750.000 đồng. Nếu còn một khoản thu 650.000 đồng chưa rõ, không được vừa xem nó bằng 0 để thu mới vừa xem nó là tiền đã đủ để giao hàng.

### 4.2. Không tự tính lại giá và quyền đã chốt

Với đơn đã được chấp nhận, thay phương thức không tự:

- Lấy giá sản phẩm hiện tại thay giá chốt.
- Chia lại ưu đãi theo danh mục hôm nay.
- Tạo thêm đơn hoặc giữ lại cùng hàng một lần nữa.
- Đổi số lượng dòng hay phí vận chuyển.
- Xóa cam kết giao hoặc tự gia hạn quyền giữ tạm.

Nếu ưu đãi chỉ hợp lệ với một phương thức cụ thể, BA phải hỏi chính sách **đã áp dụng cho đơn** xử lý việc đổi ra sao. Có thể không cho đổi, có thể yêu cầu chấp thuận một điều chỉnh riêng, hoặc giữ quyền cũ theo điều kiện đã công bố. Không tự bịa lựa chọn. Mọi số tiền thay đổi cần có phiên nghĩa vụ hoặc chứng từ điều chỉnh, số chênh, căn cứ và sự đồng ý khi cần.

Đối với checkout chưa chấp nhận, phương thức mới có thể làm báo giá thay đổi. Khi đó phải tạo bản xác nhận mới và chốt lại số tiền trước khi khởi tạo lần thử mới; không âm thầm gắn bản xác nhận cũ vào giá mới.

### 4.3. Đổi phương thức không phải làm mới ý định mua

Gửi lại SW-01 sau mất phản hồi phải tìm đúng kết quả SW-01. Khách chỉ bấm lại không được nhận thêm phiên ngân hàng, lần thu hoặc lượt sử dụng mã. Nếu khách chủ động mua thêm, đó là một lần xác nhận mua mới, qua kiểm tra hàng và ưu đãi mới, không dùng chức năng đổi phương thức để tạo thêm đơn.

## 5. Thiết kế luồng đổi an toàn theo chính sách được chọn

### 5.1. Luồng mặc định khi đường cũ chưa rõ

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu trên bản kế hoạch nền"] --> B{"Quyền, phiên bản và phạm vi hợp lệ?"}
    B -->|Không| C["Trả lý do hoặc xung đột, không tạo đường mới"]
    B -->|Có| D["Ngừng phát hành lệnh mới từ đường cũ"]
    D --> E["Tra cứu hoặc yêu cầu kết luận đường cũ"]
    E --> F{"Đủ bằng chứng để quyết định?"}
    F -->|Chưa| G["Giữ yêu cầu đổi ở chờ đối chiếu"]
    G --> E
    F -->|Đủ| H["Tính lại phần còn thiếu từ phân bổ thu hợp lệ"]
    H --> I{"Còn thiếu tiền?"}
    I -->|Không| J["Chốt không cần trả tiếp, giữ lịch sử đổi"]
    I -->|Có| K{"Đơn, quyền hàng và phương thức đích còn hợp lệ?"}
    K -->|Không| L["Không mở đường mới, xử lý theo lý do thực tế"]
    K -->|Có| M["Chốt một phiên kế hoạch kế tiếp"]
    M --> N["Phát hành đúng một đường mới cho phần còn thiếu"]
    N --> O["Đối chiếu thu thật và phân bổ theo chính sách"]
    O --> P{"Hai nguồn đều đã thu thật?"}
    P -->|Có| Q["Lập nghĩa vụ tiền thừa đúng nguồn"]
    P -->|Không| R["Cập nhật điều kiện bàn giao theo tiền đã phân bổ"]
    Q --> R
```

“Ngừng phát hành lệnh mới” không đảo ngược lệnh đã gửi. Đây là lý do cần bước đối chiếu trước khi mở đường mới trong chính sách thận trọng.

Sơ đồ thể hiện các quyết định nghiệp vụ, không cam kết các bước ở hai nhà cung cấp là một thao tác nguyên khối. Tại điểm chốt kế hoạch vẫn phải kiểm lại phiên bản và tiền đã phân bổ như các ca cạnh tranh ở mục 7; bản gửi lại cùng yêu cầu được trả về hồ sơ hiện hữu, không chạy lại các tác động phát hành.

| Trạng thái yêu cầu đổi | Ý nghĩa | Khách nên thấy gì? |
|---|---|---|
| Đã tiếp nhận | Có yêu cầu hợp lệ, chưa xác nhận đổi xong | Đang kiểm tra khoản thanh toán trước |
| Chờ kết luận đường cũ | Chưa đủ căn cứ để cho trả bằng đường mới | Không trả lại; có cách kiểm tra hoặc nhận hỗ trợ |
| Có thể tiếp tục bằng đường mới | Đã chốt phạm vi còn thiếu và kế hoạch mới | Phương thức mới, số tiền, hạn và điều kiện thực tế |
| Không cần đổi vì đã đủ tiền | Khoản thu cũ đã đáp ứng nghĩa vụ | Đã ghi nhận tiền, không mời trả tiếp |
| Không thể áp dụng | Phương thức đích hoặc trạng thái đơn không cho phép | Lý do và phương án hợp lệ, không khẳng định tiền cũ đã mất |
| Ngoại lệ tiền thừa | Có nhiều khoản thu thật hoặc tiền đến sau khi đã đủ | Khoản thừa đang được xử lý theo hồ sơ, không ghi đã hoàn khi mới yêu cầu |

### 5.2. Nếu doanh nghiệp cho mở đường mới trước khi kết luận đường cũ

Một số hành trình chấp nhận mở đường mới để giảm thời gian chờ. BA không được viết rằng cách này tuyệt đối ngăn hai khoản thu ở hai bên độc lập. Cần chỉ rõ:

1. Ai phê duyệt điều kiện cho phép, phương thức nào được áp dụng và mức rủi ro nào bị loại.
2. Cửa hàng ngừng những tác động nào trên đường cũ, tác động nào vẫn có thể đến.
3. Cả hai đường đều gắn cùng nghĩa vụ và có quy tắc phân bổ tiền nhất quán.
4. Trước mỗi lệnh thu do cửa hàng chủ động, kiểm lại phần còn thiếu cùng khoản đang xử lý.
5. Khi hai khoản thu vẫn thành công, có hồ sơ tiền thừa, nguồn hoàn, người xử lý và thông báo đúng tiến độ.
6. Không để lệnh hoàn tiền thừa cạnh tranh với việc phân bổ chính khoản đó vào nghĩa vụ khác.

Đặc tả an toàn phải nói được cả đường bình thường lẫn cách đối soát tác động đã xảy ra. Một điều kiện kiểm tra trên màn hình không phải bảo đảm xuyên mọi ngân hàng và đối tác.

## 6. Dữ liệu và bất biến để đối chiếu được sau khi đổi

### 6.1. Bộ thông tin bàn giao tối thiểu

| Nhóm thông tin | Trường hoặc ý nghĩa cần giữ | Lý do |
|---|---|---|
| Căn cứ nghĩa vụ | Mã đơn, phiên nghĩa vụ, tiền tệ, tổng đã chấp nhận | Không thu theo phiên giỏ khác |
| Phần thanh toán | Mã phần, giá trị, nguồn đã đáp ứng, số còn thiếu | Không tạo đường mới cho cả phần đã trả |
| Yêu cầu đổi | Mã thao tác, người yêu cầu, bản nền, phương thức cũ/đích | Phát hiện lặp và xung đột |
| Kế hoạch | Phiên cũ/mới, phần áp dụng, thời điểm có hiệu lực | Không cho tác vụ cũ khởi tạo thêm lệnh |
| Lần thử cũ | Tham chiếu nguồn, trạng thái, điều chưa rõ, thời điểm bằng chứng | Tra cứu và phân biệt hết thời gian chờ với kết quả cuối |
| Dừng/hủy cũ | Mã yêu cầu, phạm vi, kết quả và ý nghĩa bảo đảm | Không nhầm đã gửi với đã dừng được |
| Lần thử mới | Tham chiếu, số tiền, quan hệ thay thế và trạng thái | Không giấu lịch sử chuyển đường |
| Khoản thu thật | Định danh nguồn, số tiền, trạng thái thành công, phân bổ | Chống đếm lại khi thông báo lặp |
| Ngoại lệ | Lý do tiền thừa, số đã xử lý, phần đang xử lý, căn cứ nguồn hoàn | Không hoàn lặp hoặc lấy sai tiền của khách |
| Hàng và ưu đãi | Quyền hiện hành, hạn, kết quả chấp nhận, ràng buộc phương thức | Không tự khôi phục nguồn đã thuộc người khác |

Không đưa số thẻ đầy đủ, mã bảo mật hoặc thông tin đăng nhập vào ghi chú đổi phương thức. Chỉ giữ tham chiếu được phép dùng để truy vết; màn hình hỗ trợ hiển thị dữ liệu phù hợp quyền.

### 6.2. Các số tiền phải đặt tên rõ

Trong phạm vi một đơn và một tiền tệ, đặt:

```text
N = nghĩa vụ hiện hành phải được đáp ứng
S = tổng khoản thu thành công thực tế đã nhận diện
P = phần trong S được phân bổ hợp lệ để đáp ứng N
U = phần nghĩa vụ còn thiếu = max(0, N - P)
X = tiền thu chưa được phân bổ hoặc tiền thừa phải xử lý
R = tổng hoàn đã thành công
Q = tổng hoàn đang xử lý, đã chiếm hạn mức hoàn
```

`S`, `P` và `N` không phải cùng một số. Khi có tiền thừa, tổng thu thực tế lớn hơn phần cần để đáp ứng đơn. Khi hoàn hàng sau bán, cách cập nhật `N` hoặc nghĩa vụ hoàn riêng phụ thuộc mô hình đã khai báo; không trộn mô hình giữa chừng để ép số cân.

Trong ca chính, giữ tổng gốc 750.000 đồng và theo dõi nghĩa vụ hoàn hậu mãi riêng. Tiền thừa được tách khỏi phần đáp ứng đơn, rồi tiền hoàn hậu mãi cũng được tách khỏi tiền hoàn thừa. Báo cáo thu ròng dùng thu thật trừ hoàn thành công, không trừ quyền thu chưa dùng hoặc tự coi hoàn chờ là đã xong.

### 6.3. Bất biến cần nghiệm thu

- Phần mới được mời trả không bao gồm phần đã thu và đã phân bổ chắc chắn.
- Cùng yêu cầu đổi và cùng nội dung không tạo thêm tác động nghiệp vụ.
- Cùng mã yêu cầu nhưng khác nội dung có kết quả xung đột, không tự ghi đè bản đầu.
- Mỗi khoản thu thật chỉ được ghi nhận một lần dù nhiều thông báo hoặc nhiều lần tra cứu.
- Một khoản thu không đồng thời được phân bổ đầy đủ cho hai nghĩa vụ.
- Tiền đã dành cho hoàn đang xử lý không được dùng để tạo một khoản hoàn độc lập khác vượt hạn mức.
- Mỗi nghĩa vụ hoàn giữ quan hệ nguồn thu và không được hoàn qua một tài khoản tùy ý do ghi chú chỉ định.
- Đổi kế hoạch không tạo đơn mới, giữ tồn mới hoặc lượt ưu đãi mới cho cùng cam kết.
- Tác vụ theo bản kế hoạch cũ không tự phục hồi quyền thu chỉ vì thông báo đến muộn.
- Khi bằng chứng mâu thuẫn, vẫn giữ lịch sử và mở đối chiếu; không xóa giao dịch thật để dữ liệu nhìn đơn giản hơn.

## 7. Phân xử gửi lại và các thao tác cạnh tranh

### 7.1. Hai tab cùng đổi phương thức

Khách mở hai tab trên kế hoạch v1. Tab A yêu cầu chuyển khoản; tab B yêu cầu COD. Nếu cả hai cùng thành công mà không có thứ tự quyết định rõ, đơn có thể vừa có mã chuyển khoản đang dùng vừa giao việc thu hộ.

Đặc tả nên yêu cầu mỗi thay đổi dựa trên phiên bản nền và chốt đúng một phiên kế tiếp có hiệu lực cho cùng phần tiền. Yêu cầu còn lại nhận xung đột hoặc trạng thái hiện tại để khách xác nhận lại, không âm thầm biến thành một lệnh đổi từ v2 mà khách chưa xem.

### 7.2. Khoản thu cũ thành công trong lúc chốt đường mới

| Mốc được xác nhận | Cách xử lý nghiệp vụ |
|---|---|
| Thu cũ đủ tiền trước khi phát hành đường mới | Chốt đã đủ, không mời khách trả thêm |
| Đường mới đã phát hành nhưng chưa có lệnh thu chắc chắn | Ngừng các thao tác mới còn kiểm soát được; kiểm tra khả năng tiền vẫn đến |
| Đường mới đang xử lý, chưa rõ | Không tự kết luận một trong hai thất bại; tra cứu cả hai, giữ hồ sơ chờ đối chiếu |
| Cả hai thu thật | Ghi nhận cả hai; phân bổ theo chính sách đã chốt; lập nghĩa vụ tiền thừa |
| Một nguồn báo thất bại cuối còn nguồn kia thành công | Giữ kết quả từng nguồn; đơn đủ hay thiếu dựa trên phần phân bổ, không lấy lỗi nguồn này phủ lên nguồn kia |

### 7.3. Đổi phương thức cạnh tranh với hủy đơn hoặc hết quyền giữ

Đổi cách trả không tự thắng một quyết định hủy hoặc hết hạn đã chốt. Trước khi cho tiếp tục, phải kiểm tra đơn còn nhận tiền được không, phần hàng nào còn có thể thực hiện và người mua đã đồng ý phương án nào.

Nếu đơn đã dừng mà tiền đến muộn, tạo nghĩa vụ xử lý tiền đã nhận theo chính sách. Không lấy sản phẩm cuối đã được khách khác giữ để “cứu” đơn cũ. Nếu muốn phục hồi, phải có một quy trình được phép, kiểm lại nguồn và có căn cứ chấp nhận mới; không suy phục hồi từ một giao dịch tiền đơn lẻ.

## 8. Ví dụ hoàn chỉnh: đổi phần thẻ đang chờ sang chuyển khoản

### 8.1. Dữ kiện và chính sách ca

Đơn O-2409 đã được chấp nhận, gồm:

| Dòng | Số lượng | Đơn giá trước giảm | Thành tiền trước giảm | Giảm đã phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| L1 — Áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 — Bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | — | 800.000 | 80.000 | 720.000 |

Phí giao một lần cho toàn đơn là 30.000 đồng, tổng nghĩa vụ gốc 750.000 đồng. Mỗi áo có giá trị thực trả 270.000 đồng. Khi trả một áo đủ điều kiện, ca này hoàn 270.000 đồng, không hoàn phí và không xét lại mã trên phần còn giữ.

Kế hoạch v1: số dư tiền đã nạp thu thành công 100.000 đồng qua WAL-01; phần còn lại 650.000 đồng qua CARD-01. Số dư được coi là nguồn thanh toán trong ca, không phải giảm giá bán. CARD-01 đã gửi yêu cầu thu nhưng mất phản hồi, chưa có kết luận thành công hay thất bại.

Các chính sách khác:

- Mặc định không mở lệnh thu mới khi phần cũ còn chưa rõ.
- Nếu nguồn cũ xác nhận thất bại cuối đủ nghĩa không thể phát sinh thu mới, cho phép chuyển phần thiếu sang chuyển khoản.
- Đơn chỉ được bàn giao khi đã đáp ứng điều kiện thu đã chốt; trong ca này là đủ 750.000 đồng đã phân bổ.
- Đổi phương thức không gia hạn hàng hoặc tạo lại ưu đãi.
- Tiền thừa hoàn về nguồn gốc sau khi xác minh; nghĩa vụ hoàn và lần thử hoàn theo dõi riêng.

### 8.2. Nhánh chính: kết luận được đường cũ rồi mới mở đường mới

| Mốc | Sự kiện hoặc quyết định | Hồ sơ tiền | Kế hoạch và quyền thực hiện |
|---|---|---|---|
| T0 | O-2409 đã chấp nhận; WAL-01 thu thành công | Đã phân bổ 100.000; thiếu 650.000 | v1, hàng theo quyền của đơn |
| T1 | CARD-01 gửi thu 650.000, mất phản hồi | Chưa được cộng vào tiền đã thu | Không được khởi tạo thêm cùng khoản chỉ vì hết thời gian chờ |
| T2 | Khách gửi SW-01 từ v1 sang chuyển khoản | Không đổi số đã thu | SW-01 chờ đối chiếu; cửa hàng ngừng gửi lệnh thẻ mới |
| T3 | Khách gửi lại SW-01 cùng nội dung | Không thêm lần thu hay phiên mới | Trả đúng SW-01 và trạng thái đang chờ |
| T4 | Tra cứu nguồn cũ có kết luận thất bại cuối theo giả định ca | CARD-01 không có khoản thu thành công | Đủ căn cứ xét phương thức mới |
| T5 | Chốt v2 cho phần 650.000, tạo BANK-01 đúng một lần | Nghĩa vụ còn thiếu vẫn 650.000 | Không thu lại 100.000 từ số dư |
| T6 | BANK-PAY-01 thu 650.000 thành công | Tổng thu 750.000, phân bổ đủ 750.000 | Đủ cửa bàn giao; v2 không tạo thêm giữ hàng |
| T7 | Thông báo BANK-PAY-01 gửi lại | Tổng thu vẫn 750.000 | Không giao hoặc ghi nhận tiền lần hai |
| T8 | Giao hai áo ở F1 và bình ở F2 | Phí khách trả vẫn 30.000 | Hai lần giao không nhân phí theo ca |
| T9 | Nhận trả một áo, duyệt và hoàn RF-RET-01 270.000 thành công | Thu ròng 750.000 − 270.000 = 480.000 | Nhập lại tồn chỉ theo kiểm tra chất lượng, không phục hồi quyền giữ cũ |

Hồ sơ cuối giải thích được:

- CARD-01 thuộc v1, thất bại cuối; không có tiền để hoàn từ CARD-01 trong nhánh này.
- WAL-01 và BANK-PAY-01 là hai nguồn thu thật, tổng 750.000 đồng.
- SW-01 thay kế hoạch cho 650.000 đồng, không tạo đơn thứ hai.
- Khách giữ một áo 270.000 và một bình 180.000; cộng phí không hoàn 30.000 bằng thu ròng 480.000 đồng.
- RF-RET-01 là hoàn do trả hàng, không phải hoàn do đổi phương thức.

### 8.3. Nhánh ngoại lệ độc lập: hai đường đều thu thật

Nhánh này **không nối tiếp kết luận thất bại cuối ở T4**. Giả sử cửa hàng áp dụng một chính sách ngoại lệ cho mở BANK-01 khi CARD-01 còn chưa rõ. Hai nguồn sau đó đều có khoản thu thật 650.000 đồng.

| Nguồn | Thu thành công | Phân bổ đáp ứng đơn | Xử lý ngoài nghĩa vụ gốc |
|---|---:|---:|---|
| WAL-01 | 100.000 | 100.000 | Không có tiền thừa |
| BANK-PAY-01 | 650.000 | 650.000 | Đang được dùng trả phần còn thiếu |
| CARD-CAP-01 | 650.000 | 0 | Tiền thừa được lập EX-01 |
| Tổng | 1.400.000 | 750.000 | Tiền thừa 650.000 |

Chính sách phân bổ của nhánh chọn khoản BANK-PAY-01 đã được dùng hoàn tất kế hoạch v2; không phân bổ lại sau mỗi thông báo đến. Nếu doanh nghiệp chọn quy tắc khác, phải chốt rõ và vẫn bảo toàn nguồn tiền cùng nghĩa vụ.

EX-01 chỉ có một nghĩa vụ 650.000 đồng liên kết CARD-CAP-01. Khi RF-EX-01 đang xử lý, yêu cầu đổi gửi lại không được tạo RF-EX-02 độc lập cho cùng nghĩa vụ. Nếu mất phản hồi hoàn, tra cứu đúng RF-EX-01; chỉ tạo lần thử thay thế sau căn cứ kết luận phù hợp, không tăng nghĩa vụ phải hoàn.

Sau khi hoàn tiền thừa thành công:

```text
Thu thực tế:                           1.400.000
Hoàn tiền thừa CARD-CAP-01:              650.000
Thu ròng trước hậu mãi:                  750.000
Hoàn trả một áo từ BANK-PAY-01:          270.000
Thu ròng cuối:                          480.000
```

Tổng hoàn 920.000 đồng gồm hai nguyên nhân khác nhau: 650.000 tiền thừa và 270.000 hậu mãi. Không ghi một khoản hoàn 920.000 lên khoản thu 650.000. Mỗi khoản phải có đúng nguồn và hạn mức tương ứng. Trong khi tiền thừa chưa hoàn xong, giao diện không được báo khách “đã hoàn đủ”; báo cáo cũng không được trình bày 750.000 là tổng thu thực tế của cả ba nguồn.

### 8.4. Vì sao chọn cách tách hồ sơ này?

1. **Giữ nghĩa vụ gốc độc lập với kế hoạch:** 750.000 vẫn giải thích được từ hàng, giảm và phí, dù dùng hai hoặc ba đường tiền.
2. **Giữ lần thử cũ thay vì ghi đè:** khi CARD-CAP-01 đến muộn, có đường liên kết về đúng phần đã đổi; không tạo một giao dịch vô chủ hoặc phủ nhận tiền thật.
3. **Tách tiền thừa khỏi phân bổ đáp ứng đơn:** cửa hàng biết đơn đủ tiền mà vẫn nhìn thấy nghĩa vụ trả lại 650.000, thay vì coi mọi khoản thu là nhu cầu bán mới.
4. **Tách hai lý do hoàn:** đổi phương thức không làm sai giá trị áo được trả; hoàn thừa không chiếm nhầm quyền hoàn hậu mãi của nguồn khác.

## 9. Những nhánh phương thức cần đặc tả riêng

### 9.1. Từ thẻ có quyền thu sang phương thức khác

Nếu chỉ có quyền thu chưa dùng, cần xác định có lệnh thu nào đã gửi chưa. Một quyền được giải tỏa không phải một khoản hoàn tiền đã thu. Nếu đã thu một phần, số còn có thể giải tỏa và số có thể hoàn là hai phạm vi khác nhau.

Ví dụ quyền 750.000, đã thu 300.000, phần 450.000 còn lại chưa dùng. Không viết “hủy thẻ 750.000 rồi chuyển khoản 750.000”. Cần xác định 300.000 đang đáp ứng đơn hay có một quy trình hoàn được duyệt; nếu giữ khoản đã thu thì đường mới chỉ phục vụ 450.000 đồng.

### 9.2. Từ chuyển khoản sang thẻ

Ngừng hiển thị mã chuyển khoản không bảo đảm khách không dùng ảnh đã lưu hoặc một khoản chuyển đang đi. Cần lưu tham chiếu đường cũ và nhận diện tiền đến muộn. Nếu tài khoản nhận dùng chung, tiền thiếu tham chiếu phải vào đối chiếu, không gán ngay cho đơn gần nhất cùng số tiền.

Nếu khách trả thiếu, không tạo lần thu mới cho toàn đơn. Nếu khách trả thừa, tách phần đáp ứng nghĩa vụ và phần tiền thừa, cùng căn cứ xác định chủ thể nhận hoàn. Đổi phương thức không phải quyền tự do yêu cầu hoàn vào một tài khoản bất kỳ.

### 9.3. Từ COD sang online

Cần phân biệt ba mốc: cửa hàng đổi kế hoạch, đối tác nhận chỉ dẫn bỏ thu hộ, và nhân viên giao có thể thực hiện theo chỉ dẫn đó. Khi kiện đã bàn giao mà chưa có bảo đảm bỏ thu hộ, mời khách trả online có thể khiến khách trả hai lần.

Đặc tả phải có cửa chặn hoặc luồng xử lý ngoại lệ được phê duyệt. Khi đối tác đã xác nhận **thu hộ thật**, tiền đối tác chuyển về cửa hàng là bước đối soát cùng khoản thu, không phải lần khách trả mới. Không cộng cả thu hộ và chuyển tiền đối tác thành hai khoản khách trả để tạo “tiền thừa” giả.

### 9.4. Từ online sang COD

Không ghi COD để “né” một khoản thu online chưa rõ. Cần đối chiếu nguồn cũ, số tiền còn phải thu và khả năng đổi chỉ dẫn của từng kiện. Nếu đơn đã được thu một phần, số COD không mặc định bằng tổng đơn. Phí COD bổ sung nếu có cần căn cứ và chấp thuận phù hợp; không tự cộng vào đơn đã chốt.

### 9.5. Nhiều kiện hoặc nhiều nguồn thanh toán

Một khách có thể chỉ muốn đổi phần tiền chưa thu của kiện F2, còn F1 đã thu và giao. BA phải xác định phạm vi thu thuộc toàn đơn, từng kỳ hay nhóm hàng. Không tự giả định mỗi kiện là một nghĩa vụ độc lập.

Nguồn số dư, thẻ, tài khoản ngân hàng hoặc thu hộ có vòng đời khác nhau. “Đổi phần còn lại” cần biết phần nào còn thiếu, khoản nào đang được xử lý và quy tắc hoàn khi trả từng dòng. Không chia theo một tỷ lệ mới tại thời điểm hoàn nếu chính sách đã chốt yêu cầu giữ phân bổ lịch sử.

## 10. Trải nghiệm khách hàng, hỗ trợ và đối chiếu

### 10.1. Khách cần biết đang chờ việc gì

Một thông báo hữu ích nên nói được kết quả đã chắc và việc chưa chắc. Ví dụ: “Đang kiểm tra lần trả thẻ trước. Chưa mở thanh toán mới để tránh thu hai lần. Bạn có thể quay lại trang đơn để xem kết quả.” Không hứa thời điểm hoặc trạng thái ngân hàng chưa được xác nhận.

Khi đường mới đã sẵn sàng, hiển thị số **còn cần trả**, phương thức mới và trạng thái phần đã trả. Không xóa dấu vết khoản cũ khỏi trang theo dõi chỉ vì nó không còn là lựa chọn ưu tiên.

Nếu đã đủ tiền, bỏ lời mời “thử lại” có thể tạo một lần thu mới. Nếu còn tiền thừa, báo rõ đang xử lý khoản nào, số tiền và trạng thái theo bằng chứng; không viết “tiền sẽ tự quay lại” thay cho một nghĩa vụ chưa có người theo dõi.

### 10.2. Màn hình hỗ trợ cần tách bốn góc nhìn

| Góc nhìn | Nội dung cần trả lời |
|---|---|
| Cam kết bán | Đơn còn hiệu lực không, nghĩa vụ gốc và điều chỉnh nào đang áp dụng? |
| Kế hoạch hiện hành | Phần còn thiếu có được tiếp tục trả không, bằng nguồn nào? |
| Lịch sử tiền | Lần thử nào chưa rõ, khoản nào thu thật, khoản nào chỉ là quyền thu? |
| Nghĩa vụ xử lý | Tiền thừa/hoàn hậu mãi nào còn mở, ai phụ trách và bằng chứng nào đang thiếu? |

Nhân viên không nên có một nút “đánh dấu thanh toán thành công” chỉ dựa vào ảnh chuyển khoản để vượt cửa giao hàng. Nếu có can thiệp, phải có quyền, lý do, chứng từ và đường đối soát theo chính sách, không sửa trực tiếp giao dịch nguồn thành một sự thật chưa được xác nhận.

### 10.3. Bộ ca đối chiếu vận hành

Đội vận hành cần tìm được các hồ sơ như: yêu cầu đổi chờ kết luận quá ngưỡng đã định; hai nguồn cùng thu; đường cũ còn hoạt động sau khi kế hoạch đổi; hoàn tiền thừa chưa kết thúc; COD chưa bỏ thu nhưng đã mời online; phần còn thiếu bị tính sai sau một khoản thu muộn. Ngưỡng thời gian và người xử lý do doanh nghiệp xác định, không dùng một số phút chung cho mọi phương thức.

## 11. Tiêu chí nghiệm thu theo dữ kiện và tác động

1. **Cho trước** đơn 750.000 đã thu số dư 100.000, **khi** được phép đổi phần thẻ còn thiếu, **thì** đường mới là 650.000, không thu lại toàn đơn.
2. **Cho trước** CARD-01 mất phản hồi, **khi** khách bấm đổi theo chính sách thận trọng, **thì** SW-01 chờ đối chiếu; không kết luận thẻ thất bại hoặc đã đủ tiền.
3. **Cho trước** SW-01 đang chờ, **khi** gửi lại cùng nội dung, **thì** trả cùng hồ sơ và không thêm lần thử thanh toán.
4. **Cho trước** SW-01 đã nhận để đổi sang chuyển khoản, **khi** cùng mã được gửi với đích COD, **thì** báo xung đột, không ghi đè nội dung gốc.
5. **Cho trước** nguồn cũ chỉ xác nhận đã nhận yêu cầu hủy, **khi** chưa có kết luận đủ bảo đảm, **thì** không hiển thị đã chặn hoàn toàn khả năng thu.
6. **Cho trước** nguồn cũ có kết luận cuối cho phép đổi, **khi** chốt kế hoạch v2, **thì** kiểm lại số còn thiếu, trạng thái đơn và quyền thao tác tại điểm chốt.
7. **Cho trước** hai tab đều dựa v1, **khi** yêu cầu hai phương thức đích khác nhau, **thì** không tạo hai kế hoạch v2 cùng có hiệu lực cho một phần tiền.
8. **Cho trước** khoản thu cũ thành công đủ nghĩa vụ trước khi mở đường mới, **khi** xử lý SW-01, **thì** báo không cần trả tiếp và giữ lịch sử yêu cầu đổi.
9. **Cho trước** cả thẻ và chuyển khoản cùng thu thật, **khi** đối chiếu, **thì** giữ cả hai khoản, phân bổ hợp lệ một lần và lập hồ sơ tiền thừa đúng nguồn.
10. **Cho trước** cùng giao dịch ngân hàng được báo hai lần, **khi** cập nhật đơn, **thì** tổng thu chỉ tăng một lần; hai giao dịch thật khác nhau không bị gộp chỉ vì cùng số tiền.
11. **Cho trước** RF-EX-01 650.000 đang chờ, **khi** SW-01 hoặc thông báo thu được gửi lại, **thì** không tạo một nghĩa vụ hoàn thừa thứ hai.
12. **Cho trước** đơn đã hủy hoặc quyền hàng đã hết, **khi** tiền cũ đến, **thì** ghi nhận và xử lý tiền theo luồng ngoại lệ; không lấy hàng đã thuộc người khác để phục hồi ngầm.
13. **Cho trước** kiện COD đã bàn giao, **khi** chưa rõ đối tác bỏ thu hộ, **thì** không coi việc đổi trên cửa hàng là đủ bảo đảm cho khách trả online an toàn.
14. **Cho trước** giá và ưu đãi đã chốt, **khi** đổi phương thức cho phần chưa trả, **thì** không tự định giá lại đơn hoặc dùng thêm lượt mã; điều chỉnh nếu cần phải có căn cứ riêng.
15. **Cho trước** ca chính trả một áo sau khi đã đủ tiền, **khi** hoàn hậu mãi thành công, **thì** hoàn 270.000, thu ròng 480.000; không lấy giá hiện tại hoặc hoàn quyền thu chưa dùng.
16. **Cho trước** nhân viên không thuộc phạm vi đơn, **khi** tra cứu hoặc yêu cầu đổi, **thì** không lộ dữ liệu nguồn và không cho can thiệp; nhật ký người có quyền không chứa thông tin thẻ nhạy cảm.

## 12. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi một field từ thẻ sang COD | Mất dấu lần thử cũ và có thể thu cả hai đường | Giữ lịch sử lần thử, phiên kế hoạch và yêu cầu đổi |
| Coi hết thời gian chờ là thất bại | Thu mới khi tiền cũ thực ra đã bị thu | Có trạng thái chưa rõ, tra cứu và chính sách mở đường mới rõ ràng |
| Coi gửi lệnh hủy là hủy xong | Cam kết an toàn vượt bằng chứng của nguồn | Tách gửi, nhận yêu cầu, kết quả cuối và phạm vi bảo đảm |
| Mời trả mới toàn bộ số tiền đầu đơn | Thu lại phần số dư hoặc khoản đã thu một phần | Tính phần còn thiếu từ nghĩa vụ và phân bổ thu hợp lệ |
| Chỉ chặn trên giao diện | Tác vụ cũ hoặc liên kết đã lưu vẫn có thể phát sinh tiền | Kiểm quyền tại điểm tác động và theo dõi đường cũ còn khả năng thu |
| Đổi phương thức là tạo đơn mới | Giữ tồn và dùng mã hai lần cho cùng ý định | Gắn thay đổi với đơn/phần tiền hiện có; mua mới là luồng khác |
| Lấy phương thức đến sau làm bên thắng tuyệt đối | Xóa hoặc bỏ quên khoản thu thật đến muộn | Có quy tắc phân bổ và hồ sơ tiền thừa, không bỏ bằng chứng |
| Gộp mọi tiền vào tổng đã trả mà không phân bổ | Không biết tiền thừa thuộc nguồn nào để hoàn | Theo dõi thu thật, phần đáp ứng đơn, tiền chưa gán và tiền thừa riêng |
| Đổi nguồn là cho hoàn về bất kỳ tài khoản nào | Sai người nhận tiền hoặc sai hạn mức nguồn | Ràng buộc hoàn về giao dịch gốc và luồng xác minh được phép |
| Xem chuyển tiền COD về cửa hàng là khách trả thêm | Tạo tiền thừa giả và hoàn nhầm | Liên kết thu hộ và đối soát chuyển tiền vào cùng lịch sử khoản thu |
| Giữ trạng thái tiền “đã hoàn” ngay khi gửi lệnh | Khách và hỗ trợ tưởng nghĩa vụ đã kết thúc | Giữ nghĩa vụ, lần thử, khoản đang chờ và kết quả thành công riêng |
| Tự gia hạn hàng hoặc giữ ưu đãi sau đổi | Vượt nguồn hoặc dùng quyền đã hết | Kiểm riêng hạn hàng, hạn ưu đãi, điều kiện phương thức và sự chấp thuận |

## 13. Bài thực hành

Bốn ca dưới đây độc lập với O-2409 và độc lập với nhau. Tự lập bảng trước khi mở đáp án. Tất cả số tiền là đồng, không thêm thuế hoặc phí ngoài dữ kiện.

### Bài 1. Phần đã trả không được thu lại

Đơn A-09 có nghĩa vụ 560.000. Số dư tiền đã nạp đã thu và phân bổ thành công 160.000. Lần thử thẻ CARD-A cho 400.000 chưa gửi lệnh thu và được nguồn xác nhận đã đóng theo điều kiện không thể thu thêm. Khách đổi phần còn thiếu sang chuyển khoản. Giá đơn đã chấp nhận không đổi; không có ưu đãi gắn phương thức.

**Đầu ra:** số tiền đường mới; trạng thái và quan hệ cần giữ cho CARD-A; tác động khi cùng yêu cầu đổi gửi ba lần; ba điều kiện phải kiểm trước khi phát hành đường mới.

<details>
<summary>Tự đối chiếu bài 1</summary>

Đường mới phục vụ 560.000 − 160.000 = **400.000 đồng**, không phải 560.000. Giữ CARD-A cùng kết luận đóng, bằng chứng và quan hệ với kế hoạch cũ; không xóa để trang đơn chỉ còn chuyển khoản.

Ba bản truyền cùng danh tính và cùng nội dung chỉ là một yêu cầu đổi, một phiên kế hoạch mới và một đường thanh toán nghiệp vụ. Phát lại kết quả đã có thay vì tạo ba mã thu độc lập.

Ba điều kiện tối thiểu: người yêu cầu có quyền trên đơn/phần tiền; nghĩa vụ và số còn thiếu chưa thay đổi; phương thức chuyển khoản được phép ở trạng thái đơn hiện tại và kết luận nguồn cũ thực sự có ý nghĩa loại trừ thu tiếp trong phạm vi ca. Quyền hàng, hạn và các ràng buộc khác vẫn kiểm theo chính sách, không được coi tự gia hạn vì đang đổi.

</details>

### Bài 2. Chờ kết quả không phải thất bại

Đơn B-09 cần 800.000, chưa có khoản thu được xác nhận. CARD-B đã gửi lệnh thu 800.000 và mất phản hồi. Khách gửi SW-B muốn chuyển khoản; chính sách ca không cho mở đường mới khi khoản cũ chưa rõ. Sau đó nguồn xác nhận CARD-B đã thu thành công. Cùng giao dịch được thông báo hai lần.

**Đầu ra:** diễn tiến SW-B trước/sau bằng chứng; số tiền còn mời khách trả; tác động của thông báo thứ hai; xử lý nếu nhân viên đề nghị “tạo mã mới cho nhanh”.

<details>
<summary>Tự đối chiếu bài 2</summary>

Trước bằng chứng, SW-B ở chờ đối chiếu và không phát hành một lệnh thanh toán mới. Không ghi thẻ thất bại, cũng chưa coi đơn đủ tiền chỉ vì đã gửi lệnh.

Sau xác nhận thành công, khoản CARD-B đáp ứng 800.000; số còn thiếu bằng **0**. SW-B kết thúc với kết quả không cần trả tiếp, lịch sử đổi vẫn được giữ. Thông báo thứ hai của cùng giao dịch không làm tổng thành 1.600.000.

Đề nghị nhân viên tạo mã mới trái cửa kiểm của ca, nên không thực hiện chỉ để giảm chờ. Nếu cần một chính sách ngoại lệ, phải được xác lập riêng cùng kiểm soát tiền thừa; nhân viên không tự thay đổi chính sách và không xóa CARD-B để hợp thức hóa thao tác.

</details>

### Bài 3. Hai khoản thu thật và hai lý do hoàn

Đơn C-09 gồm hai cốc thực trả 180.000 mỗi cốc và phí giao 20.000, tổng 380.000. Trong một luồng đổi được phép có rủi ro, cả thẻ và chuyển khoản đều thu thật 380.000. Theo chính sách ca, chuyển khoản đã được chọn đáp ứng đơn; khoản thẻ là tiền thừa. Hoàn thừa thẻ 380.000 đang xử lý. Sau giao, khách trả một cốc đủ điều kiện; hoàn hàng 180.000 từ khoản chuyển khoản, phí không hoàn. Khách gửi lại yêu cầu đổi và yêu cầu hoàn thừa khi cả hai lệnh đang chờ.

**Đầu ra:** tổng thu thật; phân bổ đáp ứng đơn; hai nghĩa vụ hoàn, nguồn và số tiền; số thu ròng khi chưa hoàn nào thành công, khi chỉ hoàn thừa xong, và khi cả hai xong; cách chặn hoàn lặp.

<details>
<summary>Tự đối chiếu bài 3</summary>

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng thu thật | 760.000 |
| Phần đáp ứng đơn gốc | 380.000 từ chuyển khoản |
| Nghĩa vụ hoàn thừa | 380.000 từ khoản thẻ |
| Nghĩa vụ hoàn hàng | 180.000 từ khoản chuyển khoản |
| Thu ròng khi chưa hoàn thành công | 760.000 |
| Thu ròng khi chỉ hoàn thừa thành công | 380.000 |
| Thu ròng khi cả hai thành công | 200.000 |

Thu ròng cuối 200.000 khớp một cốc còn giữ 180.000 cộng phí 20.000. Thu ròng tạm thời 760.000 không có nghĩa cửa hàng được giữ toàn bộ; còn 560.000 nghĩa vụ đang xử lý phải hiển thị riêng.

Hai khoản hoàn gắn hai lý do và hai nguồn, không tạo một khoản 560.000 lên nguồn 380.000. Khi các lệnh đang chờ, hạn mức hoàn tương ứng đã được dành; bản gửi lại trả lại đúng hồ sơ. Nếu chưa rõ kết quả, tra cứu lần thử hiện hữu; không tự tạo nghĩa vụ hoặc lệnh hoàn độc lập mới vì người dùng nhấn lại.

</details>

### Bài 4. Đổi COD khi kiện đã rời kho

Đơn D-09 trị giá 620.000, chưa thu trước. F1 cần thu hộ 400.000, F2 cần thu hộ 220.000 theo phân bổ đã chốt. F1 đã bàn giao và đối tác chưa xác nhận bỏ thu hộ; F2 chưa bàn giao. Khách muốn đổi toàn bộ sang online. Chính sách ca chỉ cho mở online cho phạm vi đã được xác nhận không còn thu hộ; không thay phí và không hủy nghĩa vụ bán chỉ vì yêu cầu đổi.

Sau khi kiểm tra, cửa hàng thu online thành công 220.000 cho F2 và có bằng chứng F2 không còn thu hộ. Đối tác sau đó xác nhận đã thu hộ thật 400.000 ở F1; một ngày sau chuyển lại 400.000 đó cho cửa hàng.

**Đầu ra:** phương án đổi ban đầu; số tiền online được mở theo dữ kiện; bảng tiền cuối; kết quả khi khách gửi lại SW-D từ bản kế hoạch cũ; bốn ca Given–When–Then bảo vệ không thu đôi.

<details>
<summary>Tự đối chiếu bài 4</summary>

Không tuyên bố đổi toàn bộ xong khi F1 còn chưa rõ chỉ dẫn thu hộ. Theo chính sách ca, có thể xử lý phần F2 **220.000 đồng** vì phạm vi này đã được bảo đảm không thu hộ; F1 vẫn theo đối chiếu riêng. Nếu khách không chấp thuận đổi một phần, phải giữ yêu cầu chờ hoặc trả phương án theo chính sách, không coi đồng ý toàn bộ là tự động đồng ý một phần.

Tiền khách trả cuối: online F2 220.000 + thu hộ F1 400.000 = **620.000 đồng**. Đối tác chuyển 400.000 là đối soát cùng khoản thu hộ, không làm tổng khách trả thành 1.020.000. Không có căn cứ tiền thừa chỉ từ lần đối tác chuyển tiền.

SW-D gửi lại với cùng danh tính/nội dung phải trả đúng kết quả đã quyết định và tình hình hiện tại, không thu lại F2. Nếu bản cũ yêu cầu một thay đổi mới khác nội dung, phải kiểm phiên bản, phạm vi và xác nhận lại, không tự ghi đè kế hoạch đã thực hiện.

Bốn tiêu chí mẫu:

1. **Cho trước** F1 chưa rõ bỏ thu hộ, **khi** xử lý đổi toàn bộ, **thì** không mở online cho 400.000 của F1 chỉ dựa trên việc cửa hàng đã đổi nhãn.
2. **Cho trước** F2 được xác nhận bỏ thu hộ, **khi** khách chấp thuận phần đổi hợp lệ, **thì** chỉ thu online 220.000 và không phát hành chỉ dẫn thu hộ mới cho F2.
3. **Cho trước** F2 đã thu online, **khi** SW-D gửi lại, **thì** khoản thu, chỉ dẫn và nghĩa vụ không tăng lần hai; kết quả chỉ rõ F1 và F2 có phương thức khác nhau.
4. **Cho trước** thu hộ F1 400.000 đã được ghi nhận, **khi** nhận báo cáo chuyển tiền cùng khoản đó, **thì** cập nhật đối soát thay vì ghi khách trả thêm 400.000 hoặc tự tạo khoản hoàn thừa.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một trường “phương thức hiện tại” không đủ để quyết định đơn đã thanh toán hay chưa?
2. “Cửa hàng đã ngừng gửi lệnh”, “nguồn đã nhận yêu cầu hủy” và “nguồn đã kết luận không thể thu thêm” khác nhau thế nào?
3. Tại sao số còn thiếu phải dựa trên phần thu được phân bổ hợp lệ, không dựa trực tiếp trên mọi khoản thu thật?
4. Khi cùng mã yêu cầu đổi được gửi lại nhưng phương thức đích khác, vì sao không áp dụng nội dung đến sau?
5. Một thông báo thu đến muộn có được tự phục hồi đơn và giữ sản phẩm cuối đã chuyển cho người khác không?
6. Giải tỏa quyền thu chưa dùng khác gì hoàn một khoản đã thu, và khác gì kết luận một khoản hoàn đang chờ đã xong?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. Trường đó chỉ phản ánh lựa chọn cho bước tiếp theo, không thể hiện các lần thử cũ, khoản thu đã phân bổ hay tiền thừa. Phải đọc các hồ sơ tiền riêng để tránh bỏ quên thu muộn hoặc yêu cầu khách trả lại phần đã đủ.
2. Kết luận thứ nhất chỉ chặn tác động mới ở cửa hàng; thứ hai mới là tiến độ xử lý yêu cầu ở nguồn; thứ ba cần bằng chứng và phạm vi bảo đảm đủ thẩm quyền. Chỉ gọi cả ba là “đã hủy” sẽ khiến luồng mới mở sớm hơn điều kiện chính sách cho phép.
3. Tiền thật có thể là tiền thừa hoặc chưa xác định đúng nghĩa vụ nên chưa được coi đáp ứng đơn. Với cùng một nghĩa vụ, tính `U = max(0, N − P)` và quản lý phần chưa phân bổ/tiền thừa riêng, không tùy tiện dùng tiền thuộc hồ sơ khác.
4. Đó là xung đột nội dung, không phải bản truyền lại của cùng quyết định. Cần trả lý do, giữ nội dung đã nhận và yêu cầu một thay đổi hợp lệ dựa trên phiên hiện tại để không tạo hai đường thu ngoài ý định đã xác nhận.
5. Không. Ghi nhận tiền đến và nghĩa vụ xử lý theo chính sách; phục hồi phải qua kiểm quyền hàng và căn cứ chấp nhận mới. Tiền đến muộn không tước quyền của khách đã giữ hợp lệ sản phẩm cuối.
6. Giải tỏa chấm dứt quyền dùng phần chưa thu, còn hoàn trả lại tiền đã thu theo nguồn và hạn mức tương ứng. Hoàn đang chờ vẫn là nghĩa vụ chưa kết thúc; chỉ bằng chứng thành công phù hợp mới cho phép cập nhật tiến độ và số hoàn thành công.

</details>

## 15. Checklist nghiệm thu và bản bàn giao

Đối với một yêu cầu đổi phương thức có giao dịch đang chờ, BA nên bàn giao được một gói nhất quán:

- [ ] Liệt kê trạng thái của đường cũ, bằng chứng đủ thẩm quyền và khả năng còn phát sinh thu cho từng trạng thái.
- [ ] Chỉ rõ phạm vi tiền được đổi, phiên nghĩa vụ, phiên kế hoạch nền và phép tính phần còn thiếu loại trừ khoản đã phân bổ.
- [ ] Chốt chính sách chờ kết luận hoặc điều kiện được phê duyệt cho mở đường mới có rủi ro, cùng trách nhiệm xử lý tiền thừa.
- [ ] Có quyết định và kết quả kiểm thử cho thu cũ–mở mới, đổi–hủy, đổi–hết hạn và hai yêu cầu đổi cạnh tranh.
- [ ] Chứng minh đổi phương thức không tự tính lại giá từng dòng, nhân lượt mã, giữ tồn mới hoặc gia hạn quyền đã hết.
- [ ] Đối chiếu được bảng thu thật, phân bổ, tiền thừa, hoàn chờ/thành công và hạn mức hoàn theo từng nguồn.
- [ ] Kiểm tra nội dung khách thấy, quyền nhân viên và danh sách hồ sơ vận hành cần đối chiếu, không lộ dữ liệu thẻ nhạy cảm.
- [ ] Bàn giao bộ tình huống có số liệu và điều kiện nghiệm thu theo tác động thực tế, không chỉ theo nhãn phương thức cuối.
- [ ] Kiểm thử gửi lại cùng yêu cầu/cùng nội dung không tăng tác động; cùng mã/khác nội dung trả xung đột và giữ lịch sử gốc.
- [ ] Xác nhận thu hộ và đối soát chuyển tiền của đối tác không bị cộng thành hai lần khách trả; đổi COD chờ đúng phạm vi xác nhận bỏ thu hộ.
- [ ] Đối chiếu một ca trả từng dòng để tiền hoàn theo giá thực trả đã chốt, không trộn hoàn hàng với hoàn tiền thừa.
- [ ] Kiểm thử tiền đến sau khi mất quyền hàng: ghi nhận tiền và hồ sơ xử lý nhưng không lấy lại sản phẩm cuối đã thuộc khách khác.

Đích cuối không phải một trang đơn chỉ còn một tên phương thức. Đích cuối là mỗi nghĩa vụ chỉ được đáp ứng đúng mức, mọi khoản thu thật vẫn truy được nguồn, và mọi phần còn phải xử lý không bị che đi khi khách đổi cách trả tiền.

## 16. Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu một triển khai cụ thể của nhà cung cấp, không thay cho chính sách của doanh nghiệp hoặc hợp đồng phương thức đang dùng. Bài học không yêu cầu sử dụng Stripe; khi dùng nguồn khác cần đối chiếu lại ý nghĩa trạng thái, phạm vi hủy, gửi lại và hoàn.

1. [Stripe Docs — How Payment Intents and Setup Intents work](https://docs.stripe.com/payments/paymentintents/lifecycle). Tra vòng đời lần thử và phân biệt trạng thái cần hành động, đang xử lý, chờ thu, thành công hoặc đã hủy.
2. [Stripe API Reference — Cancel a PaymentIntent](https://docs.stripe.com/api/payment_intents/cancel). Tra điều kiện được hủy và kết quả trả về để không đồng nhất yêu cầu hủy với bằng chứng hủy thành công.
3. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra hành vi khi gửi lại, xung đột tham số và phạm vi lưu kết quả; dùng khi đặt câu hỏi về cam kết chống tác động lặp của nguồn.
4. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Tra sự khác nhau giữa hủy và hoàn, hoàn một phần, giới hạn theo khoản thu, nguồn hoàn và các kết quả hoàn chưa thành công.
