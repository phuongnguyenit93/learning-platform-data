# Thực hành lập các trường hợp được mua và không được mua một sản phẩm

> **Trọng tâm:** Chuyển điều kiện mở bán thành bộ ca có đầu vào, điểm quyết định và kết quả kiểm chứng được ở từng dòng mua. **Nguyên tắc cốt lõi:** Một phản hồi được mua chỉ đạt khi cam kết tồn, hạn mức và tiền đều đúng, kể cả lúc tranh chiếc cuối, gửi lại yêu cầu hoặc hủy một phần đơn.

## Mục tiêu học tập

- Lập bảng quyết định phân biệt được phép mua, không được phép mua và chưa xác minh được điều kiện bắt buộc.
- Thiết kế bộ ca riêng cho biên thời gian, số lượng gộp, hạn mức người mua và tồn tại điểm cam kết.
- Kiểm chứng tổng tác động của hai yêu cầu đồng thời và của một yêu cầu được gửi lại.
- Tính lại số tiền trước cam kết và tính hoàn từng phần theo phân bổ đã chấp nhận sau thanh toán.
- Bàn giao ca nghiệm thu có dữ kiện tự chứa, mã quy tắc và bằng chứng về đơn, giữ tồn, hạn mức và tiền.

Một sản phẩm đang hiện nút “Mua” chưa chắc được phép xuất hiện trong một đơn mới. Khách có thể giữ một giỏ cũ, đổi địa chỉ, tăng số lượng, dùng một kênh bán khác hoặc gửi yêu cầu đúng lúc đợt mở bán kết thúc. Bài thực hành này đi từ chính sách mở bán đến bộ trường hợp có thể giao cho nhóm phát triển và kiểm thử, với kết quả kiểm tra được ở **dòng giỏ hàng, dòng đơn, lượng giữ tồn và tiền của khách**.

Đích đến không phải một bảng chỉ ghi “được mua/không được mua”. Với mỗi trường hợp, người phân tích phải nói rõ **ai mua biến thể nào, bao nhiêu, ở đâu, qua kênh nào, tại điểm quyết định nào**, điều kiện nào được dùng và giao dịch có được tạo tác động hay không. Các chính sách trong tình huống dưới đây là dữ kiện giả lập đã được cửa hàng lựa chọn cho bài học, không phải yêu cầu pháp luật hay quy tắc chung của mọi nền tảng.

## 1. Đầu ra của buổi thực hành

Sau khi hoàn thành, người học có một gói bàn giao gồm:

- Danh sách quy tắc mở bán có mã, phạm vi và thời điểm áp dụng.
- Mô hình đầu vào tối thiểu và bảng quyết định phân biệt được phép, không được phép và chưa thể xác định.
- Bộ ca kiểm thử gồm trường hợp bình thường, biên, điều kiện kết hợp, giỏ cũ, tranh chiếc cuối và yêu cầu gửi lại.
- Kết quả mong đợi đủ để đối chiếu cả phản hồi cho khách và các tác động nghiệp vụ.
- Một số ca kiểm chứng việc loại dòng khỏi giỏ hoặc hủy một phần đơn không làm sai giá, ưu đãi và tiền hoàn.

Không cần thiết kế toàn bộ cổng thanh toán, hệ thống vận chuyển hay mô hình BA căn bản. Chỉ xét những điểm của chúng làm thay đổi khả năng chấp nhận dòng mua hoặc quyền lợi đã cam kết với khách.

## 2. Tình huống cửa hàng Mộc: chính sách phải chốt trước khi viết ca

### 2.1. Sản phẩm và dữ liệu mặc định

Cửa hàng Mộc mở bán bình giữ nhiệt theo đợt. Mỗi ca kiểm thử trong bài bắt đầu từ **bộ dữ liệu sạch riêng**, trừ khi đề nói rõ một chuỗi sự kiện liên tiếp. Không cộng dồn số lượng giữa các ca độc lập.

| Đối tượng | Dữ liệu mặc định |
|---|---|
| Sản phẩm P-BINH | Đang mở bán; cho phép bán trên website trực tiếp |
| Biến thể A = B600-XANH | Bình 600 ml màu xanh; đang được phép bán; giá 300.000đ/chiếc |
| Biến thể X = B600-XAM | Cùng sản phẩm, bình 600 ml màu xám; đang khóa bán ở cấp biến thể |
| Hàng B = TUI-400 | Túi giá 400.000đ; không bị hạn chế trong các ca dùng thêm B |
| Người mua K1 | Tài khoản đã xác minh, lượng A đang tính hạn mức đợt này bằng 0 |
| Kênh C-WEB | Website trực tiếp của Mộc; được mở bán A |
| Kênh C-MARKET | Kênh sàn; không được mở bán A trong đợt này |
| Địa chỉ D1 | Địa chỉ chuẩn hóa thuộc vùng HC-Q1; được phục vụ |
| Vùng được phục vụ | HC-Q1 và HC-Q3; các vùng khác không được đặt A |
| Thời gian mặc định | 10:00:00 ngày 18/12/2026, múi giờ UTC+07:00 |
| Tồn khả dụng A | 6 chiếc; đã trừ những lượng giữ còn hiệu lực của giao dịch khác |
| Dòng đang xét | A, số lượng 1; đây là toàn bộ số lượng A đã gộp trong cùng giỏ |
| Tiền tệ | VND; các số tiền đã bao gồm phần thuế cửa hàng thể hiện trong giá |

Bài không có phí giao hàng, phí thanh toán hoặc khoản thuế tách riêng. Khi xuất hiện B, giả định B đủ tồn và thỏa điều kiện mua. Việc B được mua không làm A tự động được mua theo.

### 2.2. Bộ quy tắc được chủ cửa hàng duyệt cho bài

| Mã | Quy tắc | Điểm cần quan sát |
|---|---|---|
| E-01 | Sản phẩm và biến thể đều phải được phép nhận đơn mới | Khóa biến thể X không khóa A; ngược lại, khóa sản phẩm chặn mọi biến thể nhận đơn mới |
| E-02 | A chỉ nhận đơn mới qua C-WEB | Cùng khách và địa chỉ nhưng chuyển kênh có thể đổi kết quả |
| E-03 | Người mua phải là tài khoản đã xác minh | Tài khoản chưa xác minh không được đặt; không suy từ tên hoặc số điện thoại nhập tự do |
| E-04 | Địa chỉ của lần đặt hàng phải thuộc HC-Q1 hoặc HC-Q3 | Địa chỉ cũ trong hồ sơ không thay địa chỉ khách vừa chọn cho lần đặt này |
| E-05 | Thời gian nhận đơn mới thuộc khoảng từ 09:00:00 ngày 18/12/2026, bao gồm mốc đầu, đến trước 21:00:00 ngày 20/12/2026 | Mốc cuối không được nhận đơn mới; dùng thời gian quyết định phía hệ thống |
| E-06 | Số lượng A phải là số nguyên dương, tổng sau gộp trong giỏ không quá 2 | Không được lách bằng hai dòng cùng biến thể hoặc sửa trực tiếp yêu cầu |
| E-07 | Tổng số lượng A của một người mua trong đợt không quá 2 | Tính lượng trong đơn đã hoàn tất và lượng thuộc đơn/giữ còn hiệu lực; không tính lại cùng một lượng hai lần |
| E-08 | Khi chấp nhận đơn phải có đủ tồn cho toàn bộ số lượng khách xác nhận | Không tự giảm số lượng; không giữ âm; không tự mua một phần mà khách chưa xác nhận |
| E-09 | Yêu cầu được chấp nhận tạo một đơn chờ thanh toán và giữ tồn trong 10 phút | Khoảng hiệu lực giữ là từ lúc chấp nhận đến trước mốc hết hạn; tại đúng mốc hết hạn quyền giữ đã hết |
| E-10 | Cùng mã yêu cầu và cùng nội dung trả lại kết quả đã ghi nhận | Không tạo lại đơn, giữ tồn hay thu tiền; cùng mã nhưng đổi nội dung bị từ chối do xung đột |
| E-11 | Khi không xác minh được một điều kiện bắt buộc, không được cam kết nhận đơn mới | Phân biệt “chưa kiểm tra được” với “không đủ điều kiện”; cả hai không tạo đơn/giữ/thu tiền mới |
| E-12 | Thay đổi giỏ hoặc tổng tiền phải được khách xác nhận trước cam kết mới | Không âm thầm bỏ A rồi thu tiền cho phần còn lại, hoặc giữ giá/ưu đãi không còn hợp lệ |

Ở E-07, “lượng đang tính hạn mức” là một tập lượng mua có định danh, không phải phép cộng thô mọi trạng thái. Một chiếc chuyển từ giữ tạm sang đơn đã trả tiền vẫn chỉ tính một chiếc. Một đơn bị hủy và được giải phóng hợp lệ trước giao sẽ trả phần hạn mức tương ứng. Hàng đã giao rồi trả lại không làm tăng lại hạn mức đợt này, theo chính sách giả lập của Mộc. Người học không được tự thay quy tắc này bằng cách xử lý của một cửa hàng khác.

### 2.3. Chính sách cho đơn đã được chấp nhận

Mốc đóng đợt E-05 chỉ chặn **nhận đơn mới**. Đơn đã chấp nhận trước mốc đóng, còn thời hạn giữ, không gặp lệnh chặn thực hiện thì vẫn được thanh toán trong thời hạn đó. Ví dụ đơn chấp nhận lúc 20:59:00 ngày 20/12 được giữ đến trước 21:09:00 cùng ngày; việc đợt đóng lúc 21:00 không tự hủy quyền còn hiệu lực.
Khi đơn thanh toán thành công trong quyền hợp lệ, lượng giữ chờ thanh toán chuyển thành lượng phân bổ cho đơn đã trả tiền; tác vụ hết hạn chờ thanh toán không được giải phóng lại lượng này. Việc chuyển trạng thái không cộng lại hạn mức mua thêm một lần.

Lệnh “ngừng nhận đơn mới” khác với lệnh “chặn giao hàng”. Nếu cửa hàng phát hiện vấn đề chất lượng và ban hành lệnh chặn giao A, phần chưa giao bị ảnh hưởng phải có quyết định xử lý riêng; không lấy quyền giữ còn hạn làm lý do tiếp tục giao. Bài chỉ dùng nhánh này để kiểm chứng hủy/hoàn đúng phần, không thiết kế quy trình thu hồi hàng đầy đủ.

Tiền thanh toán đến sau khi quyền giữ hết hạn phải được ghi nhận và đối soát nhưng **không tự phục hồi đơn để bán vượt tồn**. Nếu khoản thu đã thành công và đơn không thể thực hiện, Mộc hoàn khoản đã thu tương ứng, theo dõi tới kết quả; gửi lại thông báo thanh toán không tạo thêm khoản hoàn. “Đã yêu cầu hoàn” và “đã hoàn thành công” là hai kết quả khác nhau.

## 3. Xác định đơn vị quyết định và điểm cam kết

### 3.1. Đừng chỉ hỏi “sản phẩm này có bán không?”

Một đầu vào quyết định đủ dùng cho bài là:

| Nhóm dữ liệu | Trường tối thiểu | Sai sót mà dữ liệu giúp phát hiện |
|---|---|---|
| Mặt hàng | Mã sản phẩm, mã biến thể, trạng thái và phiên bản chính sách | Dùng trạng thái của sản phẩm cha để cho mua nhầm biến thể đang khóa |
| Người mua | Mã người mua ổn định, trạng thái xác minh, lượng đang tính hạn mức | Khách chia đơn để vượt hạn mức hai chiếc |
| Lần mua | Kênh, địa chỉ/vùng chuẩn hóa, toàn bộ dòng giỏ và số lượng đã gộp | Tin địa chỉ mặc định hoặc chỉ kiểm một dòng trùng SKU |
| Thời gian | Thời gian quyết định, mốc hiệu lực và múi giờ của đợt | Trình duyệt hiển thị trước giờ đóng nhưng hệ thống chấp nhận sau giờ đóng |
| Nguồn lực | Tồn khả dụng, lượng đang giữ cho chính đơn, mốc hết hạn | Tự coi lượng đang giữ cho mình là nhu cầu mới rồi giữ hai lần |
| Yêu cầu | Mã yêu cầu, nội dung đã chuẩn hóa để nhận biết lần gửi lại | Tạo hai đơn do bấm nút hai lần hoặc gửi lại sau mất mạng |
| Cam kết cũ | Mã đơn, lượng đã chấp nhận, phiên bản điều kiện, trạng thái giữ/tiền | Áp quy tắc nhận đơn mới lên một lần đọc kết quả của đơn cũ |

Không yêu cầu khách cung cấp dữ liệu không liên quan. Kết quả trả cho khách cũng không nên tiết lộ lượng mua của người khác hoặc chi tiết kiểm soát nội bộ.

### 3.2. Ba điểm kiểm tra không có cùng ý nghĩa

1. **Xem sản phẩm hoặc xem giỏ:** Kiểm tra sớm để hướng dẫn khách. Kết quả “có thể mua” chỉ đúng với dữ kiện và thời điểm kiểm tra, không phải một lượng tồn đã giữ.
2. **Xác nhận đặt hàng:** Hệ thống đánh giá điều kiện hiện hành và quyết định cam kết. Kiểm tra hạn mức và giữ tồn phải có hiệu lực cùng quyết định chấp nhận, không chỉ dựa trên màn hình vừa xem.
3. **Tiếp tục đơn đã chấp nhận:** Trả kết quả cũ hoặc hoàn tất nghĩa vụ còn hiệu lực. Không coi mọi lần nhận lại yêu cầu là một lần đặt hàng mới; vẫn phải bảo vệ hạn giữ, lệnh chặn giao và tính duy nhất của tác động tiền.

Sơ đồ sau thể hiện logic nghiệp vụ, không áp đặt công nghệ khóa cơ sở dữ liệu:

```mermaid
flowchart TD
    A["Nhận yêu cầu đặt A"] --> B{"Mã yêu cầu đã có kết quả?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả cũ; không tạo tác động mới"]
    B -->|"Có, khác nội dung"| D["Báo xung đột; không tạo tác động mới"]
    B -->|"Chưa có"| E["Chuẩn hóa số lượng, người mua, kênh và địa chỉ"]
    E --> F{"Dữ liệu hợp lệ và xác minh đủ?"}
    F -->|"Không"| G["Từ chối hoặc báo chưa xác định; không cam kết"]
    F -->|"Có"| H{"Mọi điều kiện mở bán đều đạt?"}
    H -->|"Không"| I["Nêu lý do có thể xử lý; giữ giỏ cho khách sửa"]
    H -->|"Có"| J{"Chấp nhận hạn mức và đủ tồn tại điểm quyết định?"}
    J -->|"Không"| K["Không nhận đơn; không giữ một phần tự động"]
    J -->|"Có"| L["Ghi một kết quả; tạo một đơn và một lượng giữ"]
    L --> M["Trả mã đơn, tổng tiền và hạn thanh toán"]
```

Khi hai yêu cầu tranh cùng hạn mức hoặc cùng tồn, bài kiểm thử phải xét **kết quả chung của cả hai**, không chỉ phản hồi riêng từng yêu cầu. Hai phản hồi “thành công” đều có vẻ hợp lệ nếu nhìn tách biệt, nhưng có thể vi phạm tồn hoặc hạn mức toàn hệ thống.

## 4. Chuyển chính sách thành bảng quyết định

### 4.1. Ba loại kết quả

| Kết quả | Ý nghĩa | Tác động được phép của yêu cầu đặt mới |
|---|---|---|
| ALLOW | Mọi điều kiện đạt và cam kết nguồn lực thành công | Tạo đúng một đơn, giữ đúng lượng, ghi lượng tính hạn mức đúng một lần |
| DENY | Đã biết ít nhất một điều kiện bắt buộc không đạt | Không tạo đơn, giữ tồn hoặc thu tiền mới; nêu việc khách có thể làm tiếp |
| UNDETERMINED | Thiếu dữ liệu hoặc dịch vụ cần thiết chưa trả được kết luận đáng tin | Không cam kết; cho phép thử lại/hoàn thiện dữ liệu, không gắn nhãn khách vi phạm |

ALLOW ở bước xem giỏ không tương đương ALLOW ở bước cam kết. Trong bộ ca, luôn ghi rõ hành động đang kiểm thử. Một kết quả từ lần xem giỏ có thể cũ trước khi khách bấm đặt.

### 4.2. Bảng quyết định rút gọn cho đặt mới

“Đạt” dưới đây nghĩa là đã được kiểm tra bằng dữ liệu có thẩm quyền của lần đặt. Không dùng dấu gạch ngang để ngầm coi điều kiện chưa biết là đạt.

| Hàng quyết định | Dữ liệu hợp lệ/đủ | Mặt hàng | Kênh | Người mua | Vùng | Giờ | Số lượng/hạn mức | Tồn tại cam kết | Kết quả |
|---|---|---|---|---|---|---|---|---|---|
| D-01 | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | ALLOW |
| D-02 | Đạt | Không đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | DENY |
| D-03 | Đạt | Đạt | Không đạt | Đạt | Đạt | Đạt | Đạt | Đạt | DENY |
| D-04 | Đạt | Đạt | Đạt | Không đạt | Đạt | Đạt | Đạt | Đạt | DENY |
| D-05 | Đạt | Đạt | Đạt | Đạt | Không đạt | Đạt | Đạt | Đạt | DENY |
| D-06 | Đạt | Đạt | Đạt | Đạt | Đạt | Không đạt | Đạt | Đạt | DENY |
| D-07 | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Không đạt | Đạt | DENY |
| D-08 | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Không đạt | DENY |
| D-09 | Chưa đủ để xác minh một điều kiện bắt buộc | Đạt ở phần đã biết | Đạt ở phần đã biết | Chưa xác định hoặc đạt | Chưa xác định hoặc đạt | Đạt ở phần đã biết | Chưa xác định hoặc đạt | Chưa xác định hoặc đạt | UNDETERMINED nếu chưa biết lỗi chắc chắn khác |

Bảng rút gọn không phải danh sách đầy đủ mọi tổ hợp. Cần thêm ca nhiều điều kiện cùng sai và quy tắc chọn lý do. Nếu đã biết sản phẩm ngừng bán nhưng đồng thời chưa truy xuất được hạn mức, không nên nói “có thể mua, hãy thử lại”: việc ngừng bán đã đủ để không nhận đơn mới. Ngược lại, khi tất cả điều kiện biết được đều đạt mà hạn mức chưa xác minh được, không được tự mặc định hạn mức bằng không.

### 4.3. Thứ tự phản hồi cho tình huống nhiều lỗi

Mộc chọn thứ tự thông báo chính như sau cho bài thực hành:

1. Nội dung yêu cầu không hợp lệ hoặc xung đột mã yêu cầu.
2. Sản phẩm/biến thể ngừng nhận đơn mới.
3. Kênh không được mở bán.
4. Người mua chưa đáp ứng yêu cầu xác minh.
5. Địa chỉ chưa hợp lệ hoặc ngoài vùng phục vụ.
6. Ngoài khoảng thời gian nhận đơn.
7. Số lượng/hạn mức không đáp ứng.
8. Không đủ tồn tại quyết định.

Đây là thứ tự **giải thích**, không phải giấy phép bỏ qua điều kiện an toàn. Nội bộ có thể lưu các kết luận đã xác minh được; giao diện chỉ cần lý do chính và một bước tiếp theo có ích. Không trả chi tiết hạn mức cá nhân khi chưa nhận biết đúng người mua. Nếu khách sửa lý do đầu, lần đặt sau vẫn kiểm tra tất cả điều kiện liên quan.

## 5. Lập bộ dữ liệu biên thay vì nhân mọi tổ hợp

Số lượng tổ hợp tăng rất nhanh nếu kết hợp mọi biến thể, vùng, người mua, số lượng, thời điểm và tồn. Cách làm hiệu quả là bắt đầu với một ca hợp lệ rồi đổi **một điều kiện một lần**, sau đó thêm các tổ hợp có rủi ro nghiệp vụ thật.

| Chiều kiểm tra | Nhóm cần có | Dữ liệu đại diện |
|---|---|---|
| Sản phẩm/biến thể | Cha mở + con mở; cha mở + con khóa; cha khóa + con mở | P-BINH/A; P-BINH/X; P-BINH khóa/A |
| Kênh | Cho phép; không cho phép; không nhận diện được | C-WEB; C-MARKET; mã kênh không hợp lệ |
| Người mua | Đã xác minh; chưa xác minh; không lấy được kết quả | K1; K2 chưa xác minh; lỗi tra cứu |
| Vùng | Trong vùng; ngoài vùng; thiếu dữ liệu chuẩn hóa | HC-Q1; HC-Q7; địa chỉ chưa chọn quận/vùng |
| Mốc giờ | Ngay trước đầu; đúng đầu; ngay trước cuối; đúng cuối | 08:59:59 và 09:00:00 ngày 18; 20:59:59 và 21:00:00 ngày 20 |
| Lượng yêu cầu | Sai kiểu; không dương; trong biên; vượt biên; dòng trùng | 1,5; 0; 1; 2; 3; hai dòng A mỗi dòng 1 |
| Hạn mức người mua | Chưa dùng; còn một; hết; hai yêu cầu tranh phần còn lại | Đang tính 0, 1, 2; hai lần mua mỗi lần 1 |
| Tồn | Đủ dư; đúng đủ; thiếu một; hết; hai khách tranh một | Tồn 6; tồn 2 với mua 2; tồn 1 với mua 2; tồn 0; tồn 1 với hai khách |
| Tuổi của giỏ | Mới; mở lại sau đổi chính sách; sửa địa chỉ/số lượng | Giỏ cũ trước giờ đóng, xác nhận sau giờ đóng |
| Yêu cầu gửi lại | Cùng mã cùng nội dung; cùng mã khác nội dung; mã mới | R1 gửi hai lần; R1 đổi lượng; R2 độc lập |

Với “ngay trước” và “đúng” một mốc, môi trường kiểm thử phải điều khiển được thời gian ở điểm quyết định. Không dùng việc người kiểm thử canh bấm nút bằng tay để chứng minh xử lý biên chính xác. Ví dụ dùng dữ liệu mô phỏng thời gian quyết định; đây là yêu cầu đối với môi trường thử, không phải lời hứa về đồng hồ trình duyệt.

## 6. Sản phẩm mẫu: bộ trường hợp có thể nghiệm thu

### 6.1. Quy ước đọc bộ ca

Mọi ca dưới đây là **đặt mới A** trên dữ liệu mặc định mục 2.1, trừ khi ghi khác. Với ca DENY hoặc UNDETERMINED, mặc định kỳ vọng không tạo đơn, không tăng giữ tồn, không tăng lượng tính hạn mức và không thu tiền mới. Với ca ALLOW mua một A, kỳ vọng một đơn chờ thanh toán 300.000đ, một chiếc giữ trong 10 phút và hạn mức tính một chiếc; chưa được ghi là đã thanh toán.

Mỗi ca cần một mã yêu cầu mới, ngoại trừ ca đang kiểm tra gửi lại. Đặt lại dữ liệu giữa các ca; việc ca T01 giữ một chiếc không làm ca T02 giảm tồn.

### 6.2. Các ca đơn điều kiện và biên

| Mã ca | Thay đổi so với mặc định | Kết quả mong đợi | Điều cần đối chiếu thêm |
|---|---|---|---|
| T01 | Không thay đổi | ALLOW | Một A; giá 300.000đ; đúng K1, C-WEB và D1; hạn giữ 10:10:00 |
| T02 | Chọn X đang khóa, sản phẩm cha vẫn mở | DENY: biến thể ngừng bán | A khác màu vẫn có thể mua ở một ca độc lập; không thay X bằng A hộ khách |
| T03 | Sản phẩm P-BINH khóa, A vẫn mang cờ mở riêng | DENY: sản phẩm ngừng bán | Không cho cờ A vượt lệnh khóa sản phẩm cha |
| T04 | Kênh là C-MARKET | DENY: kênh không mở bán | Không nhận một mã kênh do khách tự sửa thành C-WEB nếu nguồn yêu cầu không hợp lệ |
| T05 | Người mua chưa xác minh | DENY: cần xác minh | Không tạo đơn giữ hộ trước khi hoàn tất xác minh |
| T06 | Địa chỉ thuộc HC-Q7 | DENY: ngoài vùng | Không âm thầm đổi về D1 trong hồ sơ |
| T07 | Địa chỉ thiếu thông tin nên chưa chuẩn hóa được vùng | UNDETERMINED: cần bổ sung địa chỉ | Không gắn HC-Q1 theo chữ tự do hoặc địa chỉ cũ |
| T08 | Thời gian quyết định 08:59:59 ngày 18/12 | DENY: chưa đến giờ mở | Không tạo giữ tồn trước để chờ mở |
| T09 | Thời gian quyết định đúng 09:00:00 ngày 18/12 | ALLOW | Mốc đầu thuộc khoảng được nhận đơn |
| T10 | Thời gian quyết định 20:59:59 ngày 20/12 | ALLOW | Hạn giữ là 21:09:59 ngày 20/12, không bị rút về 21:00 |
| T11 | Thời gian quyết định đúng 21:00:00 ngày 20/12 | DENY: đã đóng đợt | Mốc cuối không thuộc khoảng; không dựa giờ hiển thị ở giỏ |
| T12 | Số lượng A bằng 0 | DENY: số lượng không hợp lệ | Không tạo dòng đơn số lượng 0 |
| T13 | Số lượng A bằng 1,5 | DENY: yêu cầu số nguyên | Không làm tròn thành 1 hoặc 2 để mua hộ |
| T14 | Số lượng A bằng 2, hạn mức đang tính bằng 0 | ALLOW cho 2 A | Giữ 2; tiền hàng 600.000đ; hạn mức thành 2, không thành 4 |
| T15 | Số lượng A bằng 3 | DENY: vượt giới hạn | Không tự nhận 2 và bỏ 1 |
| T16 | Hai dòng A, mỗi dòng 1 | ALLOW tổng 2 A | Đánh giá sau gộp; tổng giữ 2, tổng tiền hàng 600.000đ |
| T17 | Hai dòng A với lượng 2 và 1 | DENY: tổng vượt giới hạn | Không kiểm mỗi dòng riêng rồi nhận tổng 3 |
| T18 | K1 đã có 1 A đang tính hạn mức, lần mới xin 1 | ALLOW | Tổng lượng tính của K1 thành 2; đơn cũ không bị tạo lại |
| T19 | K1 đã có 1 A đang tính hạn mức, lần mới xin 2 | DENY: vượt hạn mức đợt | Không tự giảm lần mới thành 1 |
| T20 | K1 đã có 2 A đang tính hạn mức, lần mới xin 1 | DENY: hết hạn mức đợt | Tồn 6 không làm mất quy tắc hạn mức |
| T21 | Tồn khả dụng 2, xin 2, hạn mức đang tính 0 | ALLOW | Tồn khả dụng còn 0 sau giữ; hai chiếc thuộc đúng đơn |
| T22 | Tồn khả dụng 1, xin 2 | DENY: không đủ tồn | Không giữ một chiếc rồi trả lỗi cho cả yêu cầu |
| T23 | Tồn khả dụng 0, xin 1 | DENY: hết tồn | Giỏ có thể lưu dòng, nhưng không có cam kết mới |
| T24 | Không truy xuất được lượng đang tính hạn mức, các điều kiện biết được đều đạt | UNDETERMINED: chưa xác minh được | Không mặc định lượng cũ bằng 0; thử lại không được tạo hai kết quả thành công |

T14 và T21 cho thấy cùng lượng mua nhưng mục tiêu chứng minh khác nhau: một ca bảo vệ biên số lượng, một ca bảo vệ biên tồn. Có thể chia sẻ dữ liệu nền nhưng không nên xóa một mục tiêu khỏi bản bàn giao vì nhìn hai dòng ca có vẻ giống nhau.

### 6.3. Giỏ cũ, điều kiện kết hợp và thay đổi trước cam kết

| Mã ca | Chuỗi sự kiện | Kết quả phải thấy |
|---|---|---|
| T25 | K1 xem giỏ lúc 20:59:50 ngày 20/12, chưa có đơn/giữ; đặt mới được quyết định lúc 21:00:01 | DENY do đóng đợt. Nhãn “có thể mua” trước đó không được xem là quyền đã chấp nhận |
| T26 | Giỏ xem ở D1 được mua; K1 đổi sang HC-Q7 rồi đặt | DENY theo địa chỉ mới. Không dùng vùng đã lưu ở lần xem giỏ |
| T27 | Giỏ xem có 1 A; K1 tăng thành 3 rồi đặt | DENY do lượng sau sửa. Không nhận 1 theo kết quả cũ hoặc 3 theo giao diện mới |
| T28 | X bị khóa, kênh C-MARKET, địa chỉ HC-Q7 | DENY; lý do chính là biến thể ngừng bán theo thứ tự đã duyệt. Không tạo tác động; sửa một lỗi chưa đủ để cam kết |
| T29 | A ngừng nhận đơn mới; đồng thời dịch vụ hạn mức không phản hồi | DENY do ngừng bán đã biết chắc. Không hứa chỉ cần thử lại dịch vụ là sẽ mua được |
| T30 | K1 đã có 2 A trong đơn đã giao rồi trả lại; lần mới xin 1 trong cùng đợt | DENY theo chính sách không khôi phục hạn mức sau trả hàng. Hàng quay về kho không tự làm K1 có quyền mua thêm |
| T31 | Đơn cũ của K1 giữ 1 A được hủy trước giao và giải phóng hợp lệ; lượng tính còn 0; K1 xin mới 2 | ALLOW nếu các điều kiện mặc định còn đạt. Không giữ hạn mức cũ vô thời hạn sau hủy |

Ở T31, phải kiểm chứng việc giải phóng đã có hiệu lực, không chỉ có yêu cầu hủy đang chờ. Nếu chưa rõ, lần đặt mới không được giả định hạn mức đã rảnh.

### 6.4. Tranh chấp và yêu cầu gửi lại

| Mã ca | Thiết lập và hành động | Kết quả chung bắt buộc |
|---|---|---|
| T32 | Tồn A khả dụng 1. K1 và K3 đều đủ điều kiện, mỗi người đồng thời xin 1 với mã khác nhau | Tối đa một yêu cầu ALLOW. Nếu cả hai hoàn tất xử lý trong điều kiện không lỗi, một ALLOW và một DENY do không còn tồn. Tổng giữ mới bằng 1, không âm tồn, không thu cho người thua |
| T33 | Tồn A khả dụng 6. K1 đã có 1 A tính hạn mức; hai yêu cầu mới khác mã đồng thời xin mỗi yêu cầu 1 | Tối đa một yêu cầu ALLOW. Tổng lượng tính K1 không quá 2; không được dùng tồn còn dư để bỏ qua cuộc đua hạn mức |
| T34 | R1 đã ALLOW mua 1 A thành D100. Phản hồi bị mất; khách gửi lại R1 cùng nội dung | Trả D100 và kết quả đã ghi; vẫn đúng một đơn, một chiếc giữ, một lượng tính hạn mức. Không giữ thêm, không thu thêm |
| T35 | R1 đã ALLOW mua 1 A; gửi lại R1 nhưng đổi thành 2 A | Báo xung đột nội dung. D100 không tự tăng lượng; không có đơn mới hay lượng giữ bổ sung |
| T36 | R1 đã ALLOW trước đóng đợt; cùng R1 cùng nội dung gửi lại sau đóng đợt | Trả kết quả D100, không tạo giao dịch mới. Đồng thời hiển thị trạng thái hiện tại và hạn giữ thật; việc đọc kết quả cũ không gia hạn giữ |
| T37 | R1 chấp nhận lúc 10:00:00, hết giữ 10:10:00. Thanh toán được quyết định đúng 10:10:00 | Không coi quyền giữ còn hiệu lực. Nếu tiền đã thu thành công thì ghi nhận để xử lý hoàn, không tự phục hồi đơn hoặc giữ lại hàng đã có thể thuộc khách khác |

Trong T36, “trả kết quả cũ” không có nghĩa giả vờ trạng thái hiện tại vẫn đang chờ thanh toán khi đơn đã hủy hoặc hết hạn. Định danh và quyết định đã chấp nhận là một sự kiện lịch sử; trạng thái vận hành hiện tại phải phản ánh diễn biến sau đó. Bài kiểm thử cần quan sát cả hai, tránh chấp nhận một phản hồi lặp làm khách tiếp tục thanh toán cho quyền đã hết.

### 6.5. Một hồ sơ chạy đầu-cuối và lý do thiết kế

Hồ sơ mẫu H-01 dùng dữ liệu mặc định mục 2.1 và E-01 đến E-12: K1 mua một A giá 300.000đ qua C-WEB, D1, tồn khả dụng ban đầu 6, lượng đang tính hạn mức bằng 0. Các bước dưới đây **thuộc cùng một chuỗi**, không đặt lại dữ liệu giữa bước. D100 chưa tồn tại trước bước đầu; R1 là mã duy nhất của lần đặt này.

| Bước | Sự kiện tại điểm quyết định | Phản hồi và bằng chứng đầu ra |
|---|---|---|
| 1 | 10:00:00 ngày 18/12, nhận R1 xin một A | ALLOW; tạo D100 chờ thanh toán 300.000đ; giữ một A đến trước 10:10:00; tồn khả dụng còn 5; K1 tính hạn mức 1; chưa ghi thu thành công |
| 2 | Phản hồi mất trên đường về; 10:00:05 nhận lại R1 cùng nội dung | Trả D100, vẫn chờ thanh toán, cùng mốc 10:10:00; số đơn vẫn 1, lượng giữ vẫn 1, hạn mức vẫn 1, không thu mới |
| 3 | 10:04:00 nhận kết quả thanh toán thành công 300.000đ cho D100 | Ghi một khoản thu; chuyển một A từ giữ chờ thanh toán sang phân bổ cho đơn đã trả tiền; hạn mức vẫn 1; tồn khả dụng vẫn 5 |
| 4 | Nhận lại cùng thông báo thanh toán; sau đó tới mốc 10:10:00 | Không tăng khoản thu; tác vụ hết hạn không giải phóng lượng đã chuyển sang đơn trả tiền; không tự hủy D100 |
| 5 | Hoàn tất giao một A, không có lệnh chặn thực hiện | D100 đã giao một A, giữ tạm không còn, lượng mua tính hạn mức vẫn 1; tiền thu thành công tổng cộng 300.000đ, không phát sinh hoàn |

**Nhánh ngoại lệ độc lập H-01B:** Chạy lại từ dữ liệu sạch nhưng không có bước thanh toán 10:04. Quyền giữ hết tại 10:10; giả định việc hủy/giải phóng đã xác nhận, tồn khả dụng trở về 6 và hạn mức về 0. Một khoản thu 300.000đ đến lúc 10:11 phải được ghi nhận, không phục hồi D100 hay tự giành lại tồn. Theo chính sách Mộc, lập đúng một nghĩa vụ hoàn 300.000đ nếu đơn không thể thực hiện; chỉ báo đã hoàn khi nhận kết quả thành công. Thông báo tiền hoặc hoàn gửi lại không làm tổng thu/hoàn cho cùng giao dịch tăng thêm. Không cộng số liệu H-01 và H-01B thành một ca.

Ba quyết định thiết kế của hồ sơ này:

1. **Ghi cả phản hồi và tác động lượng/tiền:** Nếu chỉ so mã D100, ca gửi lại vẫn có thể lọt lỗi giữ thêm một chiếc. Vì vậy mỗi bước có các tổng cần đối chiếu.
2. **Tách lịch sử chấp nhận khỏi trạng thái hiện tại:** R1 giữ nguyên danh tính giao dịch nhưng lần đọc sau phải biết đơn đang chờ, đã trả hay đã giao; không trả một quyền giữ cũ như còn hiệu lực.
3. **Tách chuyển trạng thái khỏi cấp thêm quyền:** Một A đi từ giữ sang phân bổ rồi giao vẫn là một lượng mua. Điều này bảo vệ hạn mức, đồng thời ngăn tác vụ hết hạn giải phóng hàng đã được thanh toán.

## 7. Kiểm chứng quyền mua ở dòng giỏ và quyền lợi tiền

### 7.1. Giỏ nhiều dòng: từ chối một dòng không cho phép âm thầm thu phần còn lại

Mộc có chương trình giả lập giảm **100.000đ cho giỏ tiền hàng từ 900.000đ**, phân bổ theo tỷ trọng giá trị hàng. Với giỏ G gồm **2 A và 1 B**, tổng tiền hàng là:

- A: 2 × 300.000đ = 600.000đ.
- B: 1 × 400.000đ = 400.000đ.
- Tổng: 1.000.000đ; đủ ngưỡng.
- Giảm phân bổ cho dòng A: 60.000đ, tương ứng 30.000đ/chiếc.
- Giảm phân bổ cho B: 40.000đ.
- Thực trả A: 540.000đ, tương ứng 270.000đ/chiếc; thực trả B: 360.000đ.
- Tổng phải trả khi chấp nhận giỏ nguyên vẹn: 900.000đ.

Không có làm tròn lẻ trong dữ liệu này. Nếu xây ca với phân bổ ra số lẻ, phải bổ sung chính sách làm tròn và điều chỉnh chênh lệch, không để đáp án tự đoán.

**Ca T38 — A bị chặn trước khi có cam kết:** Khách có G nhưng chưa có đơn, A vừa bị ngừng nhận đơn mới. Cửa hàng không nhận A. Nếu khách chọn chỉ mua B thì giỏ mới có 400.000đ, không đạt ngưỡng 900.000đ; giá phải trả là **400.000đ**, không phải 360.000đ. Phải hiển thị thay đổi và nhận xác nhận của khách trước khi đặt B. Không được tự thu 900.000đ rồi tính hoàn cho một A chưa từng được chấp nhận.

Kết quả kiểm tra gồm: không có lượng A được giữ; chưa có khoản thu nếu khách chưa xác nhận giỏ mới; chỉ sau xác nhận mới tạo đơn B 400.000đ. Thông báo phải nói cả mặt hàng không được mua và ưu đãi thay đổi, thay vì chỉ nói “giỏ đã được cập nhật”.

### 7.2. Đã chấp nhận và đã trả tiền: không dùng giá hiện hành để tính hoàn

**Ca T39 — Chặn thực hiện một phần sau trả tiền:** D200 đã nhận đủ G và thu thành công 900.000đ khi còn đủ điều kiện. Một A đã giao; một A chưa giao. Sau đó có lệnh chặn giao A còn trong kho, B vẫn thực hiện bình thường. Chính sách riêng của Mộc trong ca này là **bảo lưu phần giảm giá đã phân bổ cho phần hàng được giữ**, không thu hồi ưu đãi vì cửa hàng hủy một phần.

Kết quả:

| Phần hàng | Lượng | Trạng thái sau quyết định | Thực trả gắn với phần này |
|---|---:|---|---:|
| A thứ nhất | 1 | Đã giao, giữ nguyên | 270.000đ |
| A thứ hai | 1 | Hủy trước giao; phát sinh nghĩa vụ hoàn | 270.000đ |
| B | 1 | Tiếp tục thực hiện | 360.000đ |
| Tổng phần giữ | 2 đơn vị hàng khác nhau | Không hủy toàn đơn | 630.000đ |
| Tổng hoàn tiền hàng | 1 A | Một nghĩa vụ hoàn | 270.000đ |

Đối chiếu: 630.000đ giữ lại + 270.000đ hoàn = 900.000đ đã thu. Không hoàn 300.000đ theo giá niêm yết; không hoàn 540.000đ vì nhầm cả dòng hai A; không tính lại B thành 400.000đ trong khi chính sách đã bảo lưu giảm phân bổ.

Tồn cho chiếc A bị hủy được giải phóng khỏi quyền của D200 nhưng vẫn bị chặn bán nếu lệnh chặn còn áp dụng. “Giải phóng giữ” không luôn đồng nghĩa “có thể bán ngay”. Nếu bên thanh toán gửi lại cùng kết quả hoàn hai lần, tổng tiền hoàn thành công cho nghĩa vụ này vẫn là 270.000đ, không phải 540.000đ.

### 7.3. Bộ tiêu chí nghiệm thu bằng Given–When–Then

Các ví dụ dưới đây diễn đạt kết quả nghiệp vụ, không yêu cầu dùng một framework tự động hóa cụ thể.

```text
AC-01 — Đủ điều kiện không đồng nghĩa đã thanh toán
Given A mở bán, K1 đã xác minh, C-WEB, D1, thời gian 10:00:00 ngày 18/12,
      lượng xin 1, hạn mức đang tính 0, tồn khả dụng 6
When yêu cầu R100 được chấp nhận
Then có một đơn chờ thanh toán tiền hàng 300.000đ
 And giữ đúng một A đến trước 10:10:00
 And lượng tính hạn mức của K1 là 1, không phải 2
 And chưa có khoản thu được ghi nhận là thành công chỉ vì đã tạo đơn.

AC-02 — Hai khách tranh chiếc cuối
Given tồn khả dụng A bằng 1 và K1, K3 đều đủ điều kiện
When hai yêu cầu khác mã cùng xin một A và đều hoàn tất xử lý không lỗi
Then một yêu cầu được chấp nhận, một yêu cầu không được chấp nhận do hết tồn
 And tổng lượng giữ mới bằng 1
 And không tạo khoản thu cho yêu cầu thua.

AC-03 — Mở giỏ trước, đặt sau giờ đóng
Given giỏ chưa có đơn hoặc quyền giữ, hiển thị có thể mua lúc 20:59:50 ngày 20/12
When quyết định nhận đơn mới xảy ra lúc 21:00:01
Then không chấp nhận A vì đã đóng đợt
 And không có đơn/giữ/thu tiền mới từ yêu cầu đó.

AC-04 — Gửi lại không làm tăng lượng
Given R100 cùng nội dung đã tạo D100 và giữ một A
When R100 cùng nội dung tới lại sau mất mạng
Then trả đúng D100 cùng trạng thái hiện tại
 And số đơn do R100 tạo vẫn bằng 1
 And lượng giữ, lượng tính hạn mức và số khoản thu không tăng do lần gửi lại.

AC-05 — Không âm thầm bỏ dòng và tính tiền khác
Given giỏ G gồm hai A và một B, giá sau giảm dự kiến 900.000đ, chưa có cam kết
 And A vừa ngừng nhận đơn mới
When khách chuyển sang chỉ mua B
Then hiển thị B giá 400.000đ và việc mất giảm giá vì không đạt ngưỡng
 And chỉ tạo cam kết cho giỏ mới sau xác nhận của khách.

AC-06 — Hoàn đúng phần đã trả
Given D200 thu thành công 900.000đ cho G, phân bổ A 540.000đ và B 360.000đ
 And một A đã giao, một A chưa giao, chính sách bảo lưu giảm cho phần giữ
When A chưa giao bị hủy theo lệnh chặn và khoản hoàn được xác nhận thành công
Then giữ nguyên A đã giao và B
 And tổng hoàn thành công cho phần hủy là 270.000đ
 And thông báo hoàn gửi lặp không tăng tổng hoàn cho cùng nghĩa vụ.
```

## 8. Cách tổ chức thực hành và thu bằng chứng

### 8.1. Phiếu ca kiểm thử

Mỗi ca do nhóm học viên bổ sung phải có ít nhất các trường sau:

| Trường | Cách ghi đủ dùng |
|---|---|
| Mã và mục tiêu | T40 — kiểm tra thay đổi vùng sau khi mở giỏ |
| Quy tắc liên quan | E-04, E-11, E-12 |
| Dữ kiện đầu | Mã khách, biến thể, lượng, kênh, vùng, thời gian, tồn/hạn mức, đơn cũ nếu có |
| Hành động/chuỗi sự kiện | Ai gửi yêu cầu nào, thứ tự nào; mã yêu cầu có giữ nguyên không |
| Điểm quyết định | Xem giỏ, đặt mới, gửi lại hay tiếp tục đơn còn hiệu lực |
| Kết quả phản hồi | ALLOW/DENY/UNDETERMINED; lý do và bước tiếp theo |
| Tác động nghiệp vụ | Số đơn, giữ tồn, lượng tính hạn mức, số tiền dự kiến/đã thu/đã hoàn |
| Bằng chứng | Mã đơn/kết quả, mốc giữ, biến động lượng và bản ghi tiền liên quan |
| Điều kiện kết thúc | Kết quả cuối đã biết hay còn đang xử lý; không nhận “đang chờ” là đã thành công |

Không dùng ảnh chụp nút bị mờ làm bằng chứng duy nhất cho ca từ chối đặt hàng. Cần chứng minh yêu cầu gửi tới điểm cam kết cũng bị từ chối, vì giỏ cũ hoặc yêu cầu gửi lại có thể vượt qua trạng thái giao diện.

### 8.2. Ma trận truy vết nhỏ

| Quy tắc | Ca minh họa | Kết quả thiếu nếu bỏ nhóm này |
|---|---|---|
| E-01 | T02, T03, T28, T29 | Không phát hiện sự khác nhau giữa khóa cha, khóa con và nhiều lỗi |
| E-02, E-03, E-04 | T04–T07, T26 | Có thể cho sai kênh, sai người mua hoặc sai địa chỉ |
| E-05, E-09 | T08–T11, T25, T36, T37 | Không thấy khoảng thời gian bán khác khoảng giữ quyền |
| E-06, E-07 | T12–T20, T30, T31, T33 | Có thể lách bằng dòng trùng, chia đơn hoặc tranh hạn mức |
| E-08 | T21–T23, T32 | Màn hình đúng nhưng bán vượt chiếc cuối |
| E-10 | T34–T36 | Một lần mua trở thành nhiều đơn hoặc nhiều lượng giữ |
| E-11 | T07, T24, T29 | Lỗi dữ liệu bị diễn giải thành đủ điều kiện hoặc thành lỗi của khách |
| E-12 | T27, T38, AC-05 | Âm thầm đổi lượng, giá hoặc ưu đãi mà khách chưa chấp nhận |
| Quyền đã cam kết và tiền | T37, T39, AC-06 | Chặn bán mới làm mất quyền cũ, hoặc hoàn sai giá trị từng phần |

Ma trận truy vết là cách phát hiện lỗ hổng, không phải lời khẳng định rằng cứ có một mã ca là quy tắc đã được kiểm hết. Phải đọc phần dữ kiện và kết quả của ca để biết nó thật sự chạm điều kiện nào.

### 8.3. Trình tự chạy và đối chiếu

1. Chạy ca hợp lệ cơ sở T01 để xác nhận dữ liệu nền dùng được.
2. Chạy từng ca đơn điều kiện trên dữ liệu được đặt lại độc lập.
3. Chạy ca biên thời gian, lượng và tồn bằng điểm quyết định kiểm soát được.
4. Chạy ca nhiều lỗi và thay đổi giỏ; đối chiếu cả thông báo lẫn việc không tạo cam kết.
5. Chạy ca tranh chấp; thu kết quả của cả hai yêu cầu và tổng biến động, không chỉ log của một khách.
6. Chạy ca gửi lại; đếm theo mã nghiệp vụ của đơn, giữ và tiền, không đếm số lần gọi thành số giao dịch.
7. Chạy nhánh tiền/hoàn của ca đã trả tiền với dữ liệu độc lập; đối chiếu tổng và từng phần hàng.
8. Ghi rõ kết quả thực tế khác mong đợi, trạng thái còn chờ và dữ kiện cần làm rõ; không đổi đáp án để khớp hệ thống đang lỗi.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ chụp nút Mua bị vô hiệu hóa rồi kết luận ca từ chối đạt | Giỏ cũ hoặc yêu cầu gửi thẳng vẫn có thể tạo đơn | Gửi yêu cầu tới điểm cam kết; đối chiếu không có đơn, giữ, hạn mức hay khoản thu mới |
| Kiểm hai dòng A riêng, mỗi dòng lượng 2 đều hợp lệ | Tổng lượng 4 vượt giới hạn dù từng dòng trông đúng | Gộp theo đúng biến thể trước kiểm tra; thêm ca hai dòng 2 và 1 phải bị từ chối |
| Cho cả hai khách PASS vì mỗi người đều thấy tồn 1 | Không đối chiếu kết quả chung, dẫn tới giữ hai chiếc cuối | Chạy T32 và thu cả hai kết quả; tổng giữ mới chỉ bằng 1, không thu cho người thua |
| Gán hạn mức bằng 0 khi không truy xuất được | Mất dữ liệu bị coi thành đủ quyền mua, có thể nhận vượt hạn mức | Trả UNDETERMINED khi chưa biết lỗi chắc chắn khác; không cam kết và cho thử lại có kiểm soát |
| Dùng cờ đóng đợt để hủy mọi đơn chờ thanh toán | Đánh đồng nhận đơn mới với quyền đã được chấp nhận | Lưu mốc giữ riêng; kiểm ca đơn nhận 20:59 vẫn được thanh toán trước 21:09 nếu không bị chặn thực hiện |
| Lần gửi lại tạo mã đơn khác hoặc dời hạn giữ thêm 10 phút | Coi lỗi mạng là một lần mua mới hoặc cấp lại quyền không có căn cứ | Ràng buộc mã yêu cầu với nội dung và kết quả; trả đúng đơn, hạn giữ và trạng thái hiện tại; nội dung khác phải báo xung đột |
| Bỏ A khỏi giỏ nhưng thu B theo giá giảm cũ 360.000đ | Điều kiện ngưỡng chưa còn hợp lệ trước cam kết | Tính B còn 400.000đ ở nhánh T38, báo thay đổi ưu đãi và chờ khách xác nhận |
| Hoàn 300.000đ cho một A hoặc báo đã hoàn ngay khi gửi yêu cầu | Bỏ qua phân bổ giảm giá đã chấp nhận và kết quả tiền bất đồng bộ | Ở T39 hoàn 270.000đ, giữ 630.000đ; theo dõi nghĩa vụ tới thành công và kiểm thông báo gửi lặp |

## Bài thực hành

### Bài 1. Bổ sung bộ ca tối thiểu cho một đợt mở bán

Dữ kiện nền riêng cho bài: A mở bán giá 300.000đ, X cùng sản phẩm nhưng khóa bán; K1 đã xác minh, chưa dùng hạn mức; chỉ C-WEB và vùng HC-Q1/HC-Q3 hợp lệ; thời gian mặc định 10:00 ngày 18/12/2026, UTC+07:00; tồn A bằng 6. Mặc định khách xin một A qua C-WEB tại HC-Q1. Khoảng nhận đơn là từ 09:00 ngày 18/12, bao gồm mốc đầu, đến trước 21:00 ngày 20/12. Số lượng gộp và hạn mức mỗi người trong đợt đều tối đa 2; cần số nguyên dương và đủ toàn bộ tồn; chấp nhận giữ 10 phút, chưa tự thu tiền. Mỗi ca đặt lại dữ liệu, dùng mã yêu cầu mới. Chưa xác minh được hạn mức thì không cam kết; nhiều yêu cầu không được giữ vượt tồn. Không tự giảm lượng để nhận đơn.

Chọn tối thiểu tám ca để chứng minh: mốc đầu bao gồm; mốc cuối loại trừ; khóa biến thể không khóa toàn sản phẩm; tổng dòng trùng không vượt 2; không đủ tồn không tự mua một phần; địa chỉ mới có hiệu lực; chưa biết hạn mức không được cam kết; hai khách không cùng giành được chiếc cuối. Ở ca địa chỉ mới, khách đổi từ HC-Q1 sang HC-Q7; ở ca cuối, tồn chỉ còn 1 và hai khách đủ điều kiện cùng xin mỗi người 1.

Với mỗi ca, viết đầu vào khác mặc định, hành động và ít nhất hai tác động nghiệp vụ phải đối chiếu. Không chỉ chép câu “không được mua”.

<details>
<summary>Đáp án gợi ý bài 1</summary>

**Bài 1:** Một tập phù hợp gồm T09, T11, T02 kèm đối chứng A, T17, T22, T26, T24, T32. T09 phải tạo một đơn và giữ một chiếc; T11 không tạo cả hai. T02 từ chối X nhưng ca đối chứng A vẫn nhận được. T17 và T22 không giữ một phần. T26 dùng HC-Q7 mới chọn. T24 không ghi khách đã dùng hết hạn mức. T32 cần tổng giữ bằng một và không có khoản thu cho yêu cầu thua. Có thể chọn mã khác nếu vẫn chứng minh đủ tám mục tiêu và không thay chính sách.

| Mục tiêu / ca | Dữ kiện thay đổi và hành động | Ít nhất hai tác động cần đối chiếu |
|---|---|---|
| Mốc đầu / T09 | Đặt một A tại đúng 09:00 ngày 18/12 | Một đơn chờ 300.000đ; giữ một A đến trước 09:10; chưa thu thành công |
| Mốc cuối / T11 | Đặt một A tại đúng 21:00 ngày 20/12 | Không tạo đơn; không tăng giữ hay khoản thu vì đã ngoài khoảng nhận đơn |
| Khóa biến thể / T02 | Đặt X; đối chứng độc lập đặt A trong giờ hợp lệ | X không tạo đơn/giữ; A tạo một đơn và giữ một, chứng minh không khóa nhầm cả sản phẩm |
| Gộp lượng / T17 | Đặt hai dòng A, lượng 2 và 1 | Tổng 3 bị từ chối; không tạo đơn hoặc giữ một phần vì vượt giới hạn 2 |
| Thiếu tồn / T22 | Tồn 1, khách xác nhận mua 2 A | Không tạo đơn; không giữ chiếc còn lại vì chưa có xác nhận mua một phần |
| Địa chỉ mới / T26 | Xem giỏ ở HC-Q1 rồi đổi sang HC-Q7 trước đặt | Từ chối theo vùng mới; không có giữ/thu mới, không dùng địa chỉ cũ |
| Chưa rõ hạn mức / T24 | Các điều kiện khác đạt nhưng không lấy được hạn mức | UNDETERMINED, không cam kết; không tăng giữ và không kết luận khách đã hết hạn mức |
| Chiếc cuối / T32 | Tồn 1, hai khách đủ quyền đồng thời xin mỗi người 1, xử lý không lỗi | Một ALLOW và một DENY; tổng giữ 1; không có khoản thu cho người thua |

</details>

### Bài 2. Lỗi hạn mức trong hai yêu cầu song song

Dữ kiện độc lập: thời gian 10:00 ngày 18/12, A đang mở, K1 đã xác minh, C-WEB và D1 hợp lệ. Tồn khả dụng 6; hạn mức mỗi người trong đợt tối đa 2 A. K1 có một A thuộc đơn đã trả tiền, đang tính hạn mức. Hai yêu cầu R201 và R202 khác mã cùng xin một A, xử lý song song. Bản chạy thử trả hai đơn mới thành công; mỗi đơn giữ một chiếc. Hệ thống báo tổng lượng tính hạn mức của K1 bằng 3.

Hãy nêu quy tắc vi phạm, kết quả đúng, bằng chứng cần bổ sung và vì sao “không âm tồn” chưa đủ để cho ca PASS.

<details>
<summary>Đáp án gợi ý bài 2</summary>

**Bài 2:** Vi phạm E-07, không phải E-08. K1 chỉ còn quyền thêm một A. Tối đa một yêu cầu mới được chấp nhận, tổng lượng tính không vượt 2; nếu cả hai xử lý bình thường thì một thành công và một bị từ chối vì hạn mức. Cần định danh hai yêu cầu, mã đơn, lượng tính trước/sau và lượng giữ gắn với từng đơn. Tồn 6 đủ cho cả hai nhưng không trao quyền vượt giới hạn người mua. Không tự động chọn hủy ngẫu nhiên một đơn đã được báo thành công để coi như ca vốn đã đúng; kết quả sai cần được ghi nhận và có xử lý quyền lợi riêng.

</details>

### Bài 3. Giỏ cũ qua mốc đóng và một quyền đã có

Dữ kiện độc lập ngày 20/12/2026, UTC+07:00: K1 mở giỏ lúc 20:58, chưa đặt. K2 đã được chấp nhận một A thành D301 lúc 20:59:00 và được giữ đến trước 21:09:00. Cả hai đáp ứng các điều kiện khác; không có lệnh chặn giao. Lúc 21:01:00, K1 đặt mới R301; K2 tiếp tục thanh toán D301. Sau đó K2 gửi lại mã yêu cầu đặt ban đầu, cùng nội dung, lúc 21:02:00.

Chính sách đầu vào của bài: ngừng nhận đơn mới tại đúng 21:00; quyền giữ đã chấp nhận vẫn dùng được trước mốc hết hạn; gửi lại cùng mã và nội dung trả cùng đơn với trạng thái hiện tại, không tạo tác động mới hoặc gia hạn giữ.

Hãy ghi riêng ba kết quả và giải thích vì sao không được dùng duy nhất cờ “đợt đã đóng” để trả cho cả ba.

<details>
<summary>Đáp án gợi ý bài 3</summary>

**Bài 3:** K1 bị từ chối vì chưa có cam kết trước 21:00; không có đơn/giữ/thu mới. K2 được tiếp tục thanh toán trong quyền giữ còn hiệu lực đến trước 21:09; thanh toán thành công không được tạo thêm một lượng tính hạn mức ngoài chiếc đã chấp nhận. Lần gửi lại trả D301 với trạng thái hiện tại, không tạo thêm đơn, lượng giữ hay khoản thu và không gia hạn tới 21:12. Cờ nhận đơn mới không xóa quyền hợp lệ đã cam kết; mã cũ không mở một lần mua mới.

</details>

### Bài 4. Từ chối trước cam kết khác hủy sau trả tiền

Dữ kiện độc lập: A 300.000đ/chiếc, B 400.000đ. Giỏ gồm hai A và một B, không phí hay thuế tách riêng. Giảm 100.000đ khi tiền hàng ít nhất 900.000đ, phân bổ theo tỷ trọng. Xét hai nhánh **độc lập**, không cộng tiền giữa hai nhánh:

- Nhánh I: giỏ chưa có đơn; A ngừng nhận đơn mới; khách chọn chỉ mua B.
- Nhánh II: đơn đã nhận nguyên giỏ và thu 900.000đ; một A đã giao, một A bị chặn giao rồi hủy, B tiếp tục. Chính sách bảo lưu giảm phân bổ cho phần giữ; khoản hoàn chưa có trước đó.

Tính tổng phải trả ở nhánh I sau khi khách xác nhận giỏ mới; tính số tiền hoàn và số tiền giữ lại ở nhánh II. Viết thêm một ca gửi lại kết quả hoàn.

<details>
<summary>Đáp án gợi ý bài 4</summary>

**Bài 4:** Nhánh I còn B 400.000đ, không đủ ngưỡng nên không có giảm; chỉ thu sau xác nhận mới, không có khoản hoàn cho A chưa được chấp nhận. Nhánh II giảm A 60.000đ và B 40.000đ; mỗi A thực trả 270.000đ. Hoàn một A là 270.000đ; giữ lại 270.000đ cho A đã giao cộng 360.000đ cho B bằng 630.000đ. Tổng 270.000đ + 630.000đ = 900.000đ. Gửi lại cùng kết quả hoàn phải giữ tổng hoàn thành công cho cùng nghĩa vụ ở 270.000đ; nếu mới nhận yêu cầu hoàn thì hiển thị đang xử lý, không báo đã hoàn. Không lấy B 400.000đ của nhánh I để sửa giá B đã cam kết ở nhánh II.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ALLOW ở lần xem giỏ chưa đủ để kết luận có thể chấp nhận đơn?
2. DENY và UNDETERMINED giống và khác nhau ở điểm nào khi nhận đơn mới?
3. Một chiếc chuyển từ giữ chờ thanh toán sang phân bổ cho đơn đã trả tiền có làm hạn mức tăng thêm một không? Vì sao?
4. Vì sao một ca tranh chiếc cuối cần bằng chứng của cả hai yêu cầu, thay vì chỉ một phản hồi thành công?
5. Cùng mã yêu cầu nhưng đổi số lượng có còn là gửi lại cùng giao dịch không?
6. Vì sao tính lại ưu đãi khi bỏ dòng trước cam kết khác với tính hoàn phần hàng sau thanh toán?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Kết quả xem giỏ chỉ phản ánh dữ kiện tại lúc xem; tồn, hạn mức, thời gian hoặc địa chỉ có thể đổi. Cần đánh giá và cam kết nguồn lực ở điểm nhận đơn.
2. Cả hai đều không tạo cam kết mới. DENY đã có điều kiện chắc chắn không đạt; UNDETERMINED chưa đủ kết luận, nên hướng dẫn bổ sung hoặc thử lại, không quy lỗi vi phạm cho khách.
3. Không. Đây là cùng một lượng mua đã có định danh, chỉ chuyển trạng thái; cộng thêm sẽ làm khách mất hạn mức oan và có thể ngăn lần mua hợp lệ tiếp theo.
4. Một phản hồi đúng không loại trừ việc yêu cầu kia cũng được nhận sai. Tổng giữ và kết quả chung mới chứng minh chỉ một chiếc được cấp, không có khoản thu cho người thua.
5. Không. Nội dung khác với nội dung gắn mã cũ là xung đột, không phải quyền tăng lượng; phải từ chối tác động mới và để khách xác nhận một yêu cầu mới phù hợp.
6. Trước cam kết, giỏ mới phải xét lại ngưỡng ưu đãi và được khách xác nhận. Sau thanh toán, hoàn bám giá thực trả đã phân bổ và chính sách cho phần giữ; không tự thay bằng giá hiện hành.

</details>

## 9. Tự rà soát gói bàn giao trước nghiệm thu

Đọc lại một ca bất kỳ mà không hỏi người viết. Nếu chưa thể xác định lượng đang tính hạn mức, thời điểm quyết định, đơn đã tồn tại hay chưa hoặc tổng tiền đang nói là dự kiến hay đã thu, ca đó chưa tự chứa.

Một gói đủ dùng phải cho phép người đọc trả lời các câu hỏi thực tế sau:

- Sản phẩm cha và biến thể con có được kiểm riêng đúng phạm vi không?
- Dữ liệu đã gộp các dòng cùng biến thể trước khi xét số lượng chưa?
- Địa chỉ, kênh và người mua có đúng của lần đặt hiện tại không?
- Mốc đầu, mốc cuối và múi giờ đã ghi cụ thể, kể cả quyền giữ vượt giờ đóng chưa?
- Thiếu dữ liệu có được tách khỏi chắc chắn không đạt không?
- Kết quả xem giỏ có đang bị dùng như một cam kết tồn không?
- Ca tranh chấp có tổng hợp cả hai kết quả và các biến động nguồn lực không?
- Gửi lại yêu cầu có trả đúng định danh và trạng thái hiện tại mà không tạo thêm tác động không?
- Loại dòng trước cam kết có tính lại ưu đãi, tổng tiền và cần xác nhận mới không?
- Hủy một phần sau trả tiền có bám phân bổ đã chấp nhận và đúng phần số lượng không?

Khi đáp án là “tùy hệ thống”, hãy xác định đó là dữ kiện kỹ thuật có thể linh hoạt hay **quyết định nghiệp vụ còn thiếu**. Có thể dùng nhiều cách kỹ thuật khác nhau để bảo đảm chỉ một người mua được chiếc cuối; nhưng việc được nhận đơn tại đúng 21:00 hay không phải được chốt rõ trước khi giao kiểm thử.

## Checklist nghiệm thu

- [ ] Mỗi ca nêu rõ dữ liệu độc lập hay chuỗi tiếp nối, không cộng dồn lượng hoặc tiền giữa các nhánh.
- [ ] Có ca hợp lệ cơ sở và đối chứng khóa sản phẩm cha/biến thể con đúng phạm vi.
- [ ] Có đầu vào kênh, người mua và địa chỉ của lần đặt hiện tại, gồm ca đổi địa chỉ sau xem giỏ.
- [ ] Mốc đầu, mốc cuối, múi giờ và dấu bằng có dữ liệu biên kiểm soát được tại điểm quyết định.
- [ ] Số lượng đã gộp cùng biến thể; ca sai kiểu, không dương và vượt giới hạn không tự bị sửa hộ khách.
- [ ] Hạn mức tính cả lượng còn hiệu lực, không tính trùng lúc chuyển từ giữ sang đơn trả tiền.
- [ ] DENY và UNDETERMINED có lý do khác nhau nhưng đều được chứng minh không tạo cam kết mới.
- [ ] Ca tranh tồn và tranh hạn mức có cả hai kết quả, tổng lượng và bằng chứng không thu cho yêu cầu thua.
- [ ] Ca gửi lại kiểm đúng mã đơn, nội dung, trạng thái hiện tại và hạn giữ không tự gia hạn.
- [ ] Ca giữ hết hạn tách khỏi quyền đã thanh toán; tiền đến muộn không tự phục hồi đơn hay giữ tồn lại.
- [ ] Ca bỏ dòng trước cam kết tính lại tổng/ưu đãi và chỉ tạo đơn sau xác nhận mới.
- [ ] Ca hủy một phần đối chiếu lượng, phân bổ tiền, tổng giữ cộng tổng hoàn và kết quả hoàn gửi lặp.

## Kết luận

Bộ trường hợp được mua và không được mua chỉ có giá trị khi bảo vệ được cam kết thật: **đúng người, đúng mặt hàng, đúng lượng, đúng nơi, đúng thời điểm và đúng một lần**. Bắt đầu bằng một ca hợp lệ, tách từng điều kiện để chứng minh nguyên nhân, rồi thêm các cuộc đua và những thay đổi từ giỏ đến đơn. Cuối cùng, đối chiếu cả lượng giữ, hạn mức và tiền theo từng phần hàng. Nhờ vậy, một kết quả từ chối không âm thầm tạo giao dịch, một lần gửi lại không biến thành hai lần mua, và một dòng bị hủy không làm mất quyền lợi của phần đơn còn tiếp tục.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm và đối chiếu ranh giới ca kiểm thử; không thay thế bộ chính sách giả lập E-01 đến E-12 của Mộc.

1. [Shopify Help Center — Product status and availability](https://help.shopify.com/en/manual/products/product-status): Tra cứu sự khác nhau giữa trạng thái sản phẩm và phạm vi được bán theo kênh/thị trường; hỗ trợ tách ca khóa hàng với ca sai kênh.
2. [Shopify Storefront API — Cart](https://shopify.dev/docs/api/storefront/latest/objects/Cart): Tra cứu dòng giỏ, danh tính người mua và chi phí ước tính có thể thay đổi tại thanh toán; hỗ trợ ca giỏ cũ và xác nhận tổng mới.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cứu nhận diện yêu cầu gửi lại và kiểm nội dung gắn cùng khóa; dùng đối chiếu nguyên tắc không tạo tác động hai lần, không suy mọi nền tảng có cùng thời hạn lưu khóa.
4. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hủy so với hoàn sau thu thành công, hoàn từng phần và trạng thái xử lý; hỗ trợ kiểm số tiền hoàn và phân biệt yêu cầu hoàn với hoàn thành công.
