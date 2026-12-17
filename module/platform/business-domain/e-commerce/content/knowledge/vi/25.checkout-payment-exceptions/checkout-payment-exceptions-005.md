# Xử lý hai giao dịch cùng thu thành công cho một khoản phải trả

> **Trọng tâm bài học:** Phân biệt hai khoản thu thật với tin báo lặp, rồi xác định phần đáp ứng đơn và phần phải trả lại theo từng nguồn. **Nguyên tắc cốt lõi:** Giữ đủ sự thật tiền nhưng chỉ thực hiện một nghĩa vụ mua; hoàn thừa không nhân quyền hàng và không xóa quyền hoàn do hủy hoặc trả từng dòng.

## Mục tiêu học tập

- Phân loại tin lặp, giữ tiền, thu bổ sung và hai khoản thu thật bằng bằng chứng cùng phạm vi nghĩa vụ.
- Tính phân bổ, phần vượt, nghĩa vụ hoàn còn mở và thu ròng từ giá từng dòng đã chốt.
- Thiết kế một kế hoạch giữ nguồn và hoàn đúng nguồn khi kết quả đến đồng thời hoặc yêu cầu hoàn chưa rõ.
- Kiểm chứng quyền tồn, giao và trả một phần không bị nhân đôi bởi khoản thu thứ hai hoặc sự kiện gửi lại.
- Viết tiêu chí nghiệm thu và hồ sơ hỗ trợ giải thích được từng khoản tiền, trạng thái hoàn và trách nhiệm còn lại.

## 1. Hai lần thu thật là một ngoại lệ tiền, không phải hai lần mua

Khách đặt một đơn, bấm trả bằng thẻ rồi thấy kết quả chưa rõ. Khách chuyển sang chuyển khoản; cả lần trả bằng thẻ lẫn lần chuyển khoản sau đó đều được xác minh đã thu. Nếu cửa hàng chỉ nhìn trạng thái “đã thanh toán” của đơn, khoản thu thứ hai có thể biến mất khỏi hồ sơ. Nếu cứ có thu thành công là tạo đơn hoặc lệnh giao, khách có thể bị giao hai lần và tồn kho bị sử dụng ngoài ý định mua.

Vấn đề của bài không phải tìm cách làm cho báo cáo chỉ còn một giao dịch. Cần giữ nguyên sự thật có hai khoản thu, xác định khoản nào đáp ứng nghĩa vụ bán, khoản nào phải xử lý ngoài nghĩa vụ ấy và bảo vệ đúng quyền lợi của khách cho đến khi hoàn tất.

Một lần mua có thể có nhiều lần thử thanh toán; một lần thử có thể có nhiều thông báo. Hai giao dịch khác nhau cũng có thể cùng góp tiền hợp lệ cho một khoản phải trả. Vì vậy, không thể kết luận thu trùng chỉ từ số lượng giao dịch, cùng mã đơn hay hai số tiền bằng nhau.

Trong phạm vi bài:

- “Thu thành công” là bằng chứng đã đủ điều kiện ghi nhận thu theo hợp đồng của phương thức đang xét, không chỉ giữ hạn mức, tạo phiên hoặc tiếp nhận lệnh.
- “Khoản phải trả” là nghĩa vụ tiền đã được chấp nhận của đúng phiên bản đơn, phần đơn hoặc kỳ thu; không phải giá của giỏ hiện tại.
- “Thu vượt nghĩa vụ” là tiền thật không còn được phân bổ để đáp ứng nghĩa vụ ấy sau khi đã áp dụng chính sách và điều chỉnh hợp lệ.
- “Hoàn tiền thừa” là trả lại phần không được giữ, khác nguyên nhân với hoàn do hủy hoặc trả hàng.

Các mã, chính sách và số liệu dưới đây là dữ kiện giả định dùng để học. Khả năng hủy, giải tỏa, hoàn từng phần, hoàn về nguồn và thời hạn thực hiện phải được xác nhận riêng với từng phương thức; bài không đặt ra một cam kết chung cho mọi nhà cung cấp.

## 2. Phân loại đúng trước khi sửa trạng thái

### 2.1. Bốn hiện tượng dễ bị gọi chung là “thanh toán trùng”

| Hiện tượng | Sự thật tiền cần xác minh | Quyết định phù hợp |
|---|---|---|
| Một giao dịch được thông báo nhiều lần | Chỉ có một khoản thu, nhiều bản tin hoặc nhiều lần truy vấn nhìn thấy nó | Hợp nhất bằng chứng vào cùng khoản thu; không hoàn thêm vì số bản tin |
| Hai giao dịch mới chỉ được chấp thuận giữ tiền | Có hai quyền giữ/thu chưa chứng minh đã thu | Theo dõi giữ tiền, xác định khả năng dừng/giải tỏa; chưa ghi hai khoản đã thu |
| Hai khoản thu cùng góp tiền có chủ đích | Ví dụ nghĩa vụ 725.000 đã được trả 200.000 rồi trả tiếp 525.000 | Phân bổ cả hai theo chính sách; không coi khoản thứ hai là tiền thừa |
| Hai khoản thu thật làm tổng vượt nghĩa vụ | Ví dụ hai nguồn đều thu 725.000 cho cùng nghĩa vụ 725.000 | Ghi cả hai, phân bổ đủ một lần, lập hồ sơ xử lý phần vượt đúng nguồn |

Hai giao dịch có cùng số tiền nhưng thuộc hai đơn khách đã xác nhận mua riêng không tự trở thành thu thừa. Ngược lại, hai giao dịch khác số tiền vẫn có thể làm tổng vượt nghĩa vụ. Câu hỏi là mỗi khoản tiền thuộc nghĩa vụ nào và phần nào đã được đáp ứng, không chỉ là “mã giao dịch có khác nhau không?”.

### 2.2. Bằng chứng tối thiểu để gọi là hai khoản thu thật

Với mỗi khoản, hồ sơ cần làm rõ:

1. Nguồn thông tin có thẩm quyền và môi trường/tài khoản cửa hàng nhận tiền.
2. Định danh nghiệp vụ thu trong phạm vi mà nguồn cam kết duy nhất; không lấy riêng mã giao bản tin làm mã khoản thu.
3. Liên kết đến lần thử thanh toán, khoản phải trả và phiên bản đơn đã được chấp nhận.
4. Số tiền, tiền tệ và ý nghĩa trạng thái xác nhận đã thu.
5. Quan hệ với các nghiệp vụ giữ tiền, thu, đảo thu, hoàn hoặc điều chỉnh đã có.
6. Dấu vết phát hiện qua thông báo, truy vấn hoặc đối chiếu, cùng thời điểm áp dụng quyết định tại cửa hàng.

Nếu một nhà cung cấp biểu diễn nhiều đối tượng cho cùng luồng tiền, hai mã đối tượng khác nhau chưa đủ chứng minh có hai khoản thu độc lập. Phải tra quan hệ của chúng theo hợp đồng tích hợp. Cũng không được suy hai khoản là một chỉ vì chúng cùng mã đơn: khách có thể thực sự đã bị trừ tiền hai lần.

Khi bằng chứng còn mâu thuẫn, giữ hồ sơ chờ xác minh có người phụ trách, câu hỏi cần kết luận và lần kiểm tra tiếp theo. Không xóa khoản đang nghi ngờ, không báo đã hoàn và không yêu cầu khách trả thêm chỉ để đưa đơn về một nhãn thuận mắt.

## 3. Neo quyết định vào nghĩa vụ bán và ảnh chụp từng dòng

### 3.1. Một đơn cần nhiều hồ sơ liên kết, không phải một trường “đã trả”

| Hồ sơ | Câu hỏi nó trả lời | Không được dùng để thay thế |
|---|---|---|
| Đơn/phiên bản nghĩa vụ | Khách đã chấp nhận mua gì, bao nhiêu, theo giá và quyền nào? | Không chứng minh tiền đã thu |
| Lần thử thanh toán | Đã yêu cầu thu bằng cách nào, cho phần còn thiếu nào? | Không phải cứ được tạo là có tiền |
| Khoản thu thật | Đã thu bao nhiêu từ nguồn nào, thuộc nghiệp vụ nào? | Không tự cấp thêm quyền hàng |
| Phân bổ khoản thu | Bao nhiêu của khoản này được dùng đáp ứng nghĩa vụ nào? | Không làm biến mất phần chưa phân bổ |
| Nghĩa vụ hoàn | Vì sao phải trả lại bao nhiêu, cho ai, từ nguồn nào? | Không chứng minh đã trả lại tiền |
| Lần thực hiện hoàn | Đã yêu cầu, đang chờ, thất bại hay hoàn thành bao nhiêu? | Không được tạo thêm quyền hoàn khi thử lại |
| Quyền thực hiện hàng | Dòng/số lượng nào còn hợp lệ để giữ, giao, hủy hoặc trả? | Không tăng vì thêm khoản thu |

Một hồ sơ hỗ trợ tốt cho phép đi từ lời khách “tôi bị trừ hai lần” đến hai khoản thu, đúng nghĩa vụ, quyết định phân bổ, nghĩa vụ trả lại và các lần thực hiện. Chỉ ghi “payment_status = paid” không giải thích được số tiền nào cửa hàng có quyền giữ.

### 3.2. Ảnh chụp giá dùng cả khi thu và khi hoàn

Khi đơn được chấp nhận, cần giữ căn cứ tính tiền từng dòng: đơn giá, số lượng, giảm giá trực tiếp, phần ưu đãi toàn đơn được phân bổ, phí, thuế nếu có và quy tắc làm tròn. Chính sách hủy/trả quyết định điều chỉnh quyền lợi sau đó.

Hai khoản thu không phải lý do tính lại đơn theo giỏ hàng hoặc bảng giá mới. Nếu khách chỉ trả một dòng, số tiền hoàn phải dựa trên quyền tiền của dòng đã chốt và chính sách áp dụng, không dựa trên việc nguồn nào đến sau hoặc khách đã từng bị thu thừa.

Không trộn một yêu cầu thay đổi giỏ với một yêu cầu trả lại tiền thừa. Mua thêm hàng là một quyết định mới có xác nhận, giá, ưu đãi và quyền tồn tương ứng; cửa hàng không tự “bù” khoản thu thứ hai bằng cách thêm hàng vào đơn cũ.

## 4. Bộ số liệu xuyên suốt: cùng một nghĩa vụ 725.000 đồng

Cửa hàng Nắng có đơn `DH-205`, phiên nghĩa vụ `NV-205-v1`. Đơn được chấp nhận với chính sách cố định sau:

- Một lần mua, một đơn; chưa có yêu cầu mua thêm.
- Giảm giá 100.000 phân bổ theo tỷ trọng tiền hàng trước giảm; phân bổ này được giữ khi hủy hoặc trả một phần.
- Phí giao 25.000 không hoàn nếu vẫn thực hiện một phần đơn; hủy toàn bộ trước giao được hoàn phí.
- Trả trước chỉ được thực hiện khi đủ tiền đã phân bổ và quyền hàng còn hợp lệ.
- Hoàn về khoản thu gốc theo hồ sơ được kiểm chứng; ví dụ không có phí hoàn, chênh lệch tiền tệ, đảo thu hoặc tranh chấp.

| Thành phần | Số lượng | Giá niêm yết | Trước giảm | Phân bổ giảm | Thực trả theo đơn |
|---|---:|---:|---:|---:|---:|
| L1: áo | 2 | 300.000/áo | 600.000 | 75.000 | 525.000, tức 262.500/áo |
| L2: cốc | 1 | 200.000/cốc | 200.000 | 25.000 | 175.000 |
| Phí giao | Không áp dụng | 25.000 | 25.000 | 0 | 25.000 |
| Tổng | 3 sản phẩm | Không áp dụng | 825.000 | 100.000 | **725.000** |

Hai lần thử cùng liên kết `NV-205-v1`:

| Lần thử | Nguyên nhân xuất hiện | Khoản thu được xác minh | Số tiền |
|---|---|---|---:|
| `TRY-A` qua thẻ | Khách trả lần đầu, trang kết quả chưa rõ | `CAP-A` | 725.000 |
| `TRY-B` qua chuyển khoản | Khách trả lại vì chưa thấy kết luận lần đầu | `BANK-B` | 725.000 |

`CAP-A` và `BANK-B` được xác minh là hai khoản thu thật độc lập; không phải hai đối tượng mô tả cùng một khoản. Cả hai cùng VND và đúng tài khoản nhận của cửa hàng. Không có đơn thứ hai. Tổng đã thu là 1.450.000, trong khi nghĩa vụ bán hiện tại chỉ 725.000.

Phần sau chọn `CAP-A` làm khoản được phân bổ đáp ứng đơn, vì trong nhánh mẫu nó đã được cửa hàng chấp nhận phân bổ hợp lệ trước. `BANK-B` là nguồn của 725.000 tiền thừa. Đây là chính sách của ca, không phải quy tắc phổ quát rằng thẻ, nguồn đến trước hay nguồn đến sau luôn được ưu tiên.

## 5. Xác định phần thu thừa mà không che tiền chưa rõ

### 5.1. Tính từ nghĩa vụ và phân bổ, không từ số lượng giao dịch

Tại một ảnh chụp, đặt:

- `N`: giá trị nghĩa vụ bán hiện tại sau các điều chỉnh đã được chấp nhận.
- `P`: tổng tiền đã được phân bổ hợp lệ để đáp ứng `N`.
- `D = max(0, N − P)`: phần nghĩa vụ còn thiếu.
- `X`: phần tiền đã xác định không cần để đáp ứng nghĩa vụ và phải xử lý theo nguyên nhân, ví dụ thu vượt.

Các đại lượng phải cùng tiền tệ và cùng phạm vi. Không cộng USD với VND hoặc coi hai kỳ thu khác nhau là một nghĩa vụ chỉ vì cùng số đơn gốc.

Trong ca trước khi hủy/trả: `N = 725.000`, phân bổ `CAP-A = 725.000`, nên `P = 725.000`, `D = 0`. `BANK-B = 725.000` không được phân bổ lần nữa cho cùng nhu cầu; phần thu vượt `X = 725.000`.

Nếu hai khoản là 200.000 và 525.000 cho cùng `N = 725.000`, cả hai có thể được phân bổ hợp lệ; `X = 0`. Nếu hai khoản là 500.000 và 400.000, chính sách cho phân bổ một phần và đã chốt dùng 500.000 từ khoản thứ nhất, thì chỉ cần 225.000 của khoản thứ hai; phần vượt của khoản thứ hai là 175.000. Phân bổ một phần phải được phương thức và mô hình nghiệp vụ cho phép, không tự giả định mọi nền tảng đều hỗ trợ như nhau.

### 5.2. Bảng nguồn phải giải thích được từng đồng

| Nguồn thu trong `DH-205` | Thu thật | Đáp ứng đơn | Tiền thừa phải trả lại | Hoàn hoàn tất lúc mới phát hiện |
|---|---:|---:|---:|---:|
| `CAP-A` | 725.000 | 725.000 | 0 | 0 |
| `BANK-B` | 725.000 | 0 | 725.000 | 0 |
| Tổng | 1.450.000 | 725.000 | 725.000 | 0 |

Không đổi tổng thu thành 725.000 để “loại giao dịch trùng”. 1.450.000 là sự thật thu trong ca; 725.000 còn lại là nghĩa vụ tiền phải trả khách, chưa phải doanh thu hay quyền mua thêm.

Khi chưa biết một khoản thuộc đơn nào, đưa vào hồ sơ tiền chưa xác định và xử lý tra soát. Không tự phân bổ chỉ vì số tiền vừa khớp một đơn đang thiếu. Khi đã xác minh thuộc đúng nghĩa vụ, mới đưa vào quyết định phân bổ và xác định phần vượt.

## 6. Chốt chính sách nguồn giữ lại và nguồn hoàn

### 6.1. Vì sao cần quy tắc trước khi có hai kết quả cùng đến?

Hai thông báo thu có thể được xử lý gần nhau. Nếu mỗi bên cùng thấy “đơn chưa đủ tiền” rồi tự phân bổ đủ, hệ thống có thể ghi `P = 1.450.000` cho nghĩa vụ 725.000. Nếu mỗi bên cùng xem khoản kia là nguồn phải hoàn, cả hai khoản có thể bị hoàn trong khi đơn vẫn đang giao.

Đặc tả cần một điểm quyết định nhất quán cho cùng phạm vi nghĩa vụ. Kết quả phải có phiên hoặc căn cứ so sánh để tác vụ dựa dữ liệu cũ không chốt một kế hoạch mâu thuẫn. Đây là yêu cầu nghiệp vụ về hiệu lực duy nhất; BA không cần mặc định một kỹ thuật lưu trữ cụ thể.

### 6.2. Các lựa chọn cần được doanh nghiệp chốt

| Câu hỏi chính sách | Một lựa chọn có thể dùng | Điều phải nghiệm thu |
|---|---|---|
| Khoản nào được giữ để đáp ứng đơn? | Giữ phân bổ hợp lệ đã chốt, không đảo lại theo thứ tự thông báo | Phân bổ ổn định, giải thích được; sự kiện cũ không làm đổi nguồn hoàn |
| Khi hai khoản chưa khoản nào được phân bổ? | Dùng quy tắc ưu tiên có căn cứ và cơ chế phân xử nhất quán | Chỉ một kết quả cuối được áp dụng cho nhu cầu tiền ấy |
| Có cho chia nghĩa vụ qua nhiều nguồn không? | Có, nếu sản phẩm và phương thức hỗ trợ | Tổng phân bổ không vượt nghĩa vụ; nguồn của phần vượt vẫn truy được |
| Có cho khách chọn nguồn muốn giữ không? | Chỉ qua quy trình có xác minh và kiểm tra trạng thái hiện hành | Không ghi đè khoản hoàn đã bắt đầu hoặc chuyển tiền tới người khác tùy ý |
| Nguồn gốc không hoàn tự động được thì sao? | Hồ sơ ngoại lệ có chủ sở hữu và luồng xử lý được phê duyệt | Không tự coi đã trả xong, không yêu cầu dữ liệu nhạy cảm không cần thiết |

Không chọn nguồn để hoàn chỉ vì đó là nguồn dễ gọi nhất. Nếu `BANK-B` là tiền thừa nhưng dùng `CAP-A` để hoàn mà không chuyển phân bổ và căn cứ hợp lệ, hồ sơ có thể vừa nói đơn được bảo đảm bởi thẻ vừa đã trả lại toàn bộ tiền thẻ. Nếu doanh nghiệp cho phép chuyển nguồn, phải biểu diễn sự thay đổi, kiểm tra hạn mức còn lại, liên kết quyết định và thông tin khách đã được chấp nhận, không sửa âm thầm.

## 7. Luồng xử lý từ phát hiện đến đóng hồ sơ

Một luồng nghiệp vụ có thể đặc tả theo tám bước:

1. **Tiếp nhận bằng chứng:** liên kết sự kiện vào đúng khoản thu hoặc tạo hồ sơ khoản thu mới khi đã xác minh có nghiệp vụ mới.
2. **Xác minh phạm vi:** đúng cửa hàng, tiền tệ, nghĩa vụ, phiên đơn và trạng thái có nghĩa đã thu; kiểm tra quan hệ với khoản đã biết.
3. **Đọc trạng thái hiện hành:** nghĩa vụ sau hủy/trả, các khoản đã phân bổ, nghĩa vụ hoàn đã lập, hoàn đang xử lý và quyền hàng.
4. **Chốt phân bổ nhất quán:** xác định phần cần giữ, phần vượt và chính sách nguồn; không cho hai quyết định cùng tiêu thụ một phần còn thiếu.
5. **Lập nghĩa vụ trả lại:** một nghĩa vụ có nguyên nhân rõ, đúng nguồn, đúng hạn mức và danh tính ổn định.
6. **Thực hiện hoặc chuyển ngoại lệ:** yêu cầu hoàn theo quyền đã được chốt; mất phản hồi thì tra cùng hồ sơ, không tự phát thêm khoản hoàn độc lập.
7. **Cập nhật kết quả theo bằng chứng:** phân biệt đã nhận yêu cầu, đang xử lý, thất bại có kết luận và hoàn hoàn tất.
8. **Đóng có điều kiện:** chỉ đóng ngoại lệ tiền khi không còn khoản chưa phân loại, nghĩa vụ hoàn chưa xử lý hoặc sai lệch đang chờ; việc đơn đã giao không thay thế điều kiện này.

Sơ đồ quyết định cho cùng một phạm vi nghĩa vụ:

```mermaid
flowchart TD
    A["Nhận bằng chứng thu thành công"] --> B{"Đủ căn cứ nguồn, danh tính và liên kết?"}
    B -->|Chưa| C["Giữ hồ sơ xác minh; không đoán thu thừa"]
    B -->|Đủ| D{"Cùng khoản thu đã ghi?"}
    D -->|Có| E["Bổ sung bằng chứng; không tăng tổng thu"]
    D -->|Không| F["Ghi một khoản thu thật mới"]
    E --> G["Đọc nghĩa vụ, phân bổ và hoàn hiện hành"]
    F --> G
    G --> H["Chốt phần đáp ứng đơn và phần phải trả theo nguồn"]
    H --> I{"Có nghĩa vụ trả lại còn mở?"}
    I -->|Không| J["Giữ kết quả; đánh giá quyền hàng riêng"]
    I -->|Có| K{"Có lần hoàn còn khả năng tác động?"}
    K -->|Có| L["Tra cùng hồ sơ; bảo vệ hạn mức đang xử lý"]
    K -->|Không| M["Thực hiện phần được phép theo đúng nghĩa vụ và nguồn"]
    L --> N["Cập nhật tiến độ theo bằng chứng; không nhân quyền hoàn"]
    M --> N
    J --> O["Đối chiếu tiền, hàng và thông tin khách trước khi đóng"]
    N --> O
```

Sơ đồ là hợp đồng kết quả nghiệp vụ, không chỉ định cơ chế khóa hay công nghệ. E không có nghĩa bỏ qua phần việc hợp lệ còn thiếu; H phải dựa trên phiên hiện hành, còn J không cho phép giao một dòng đã hủy chỉ vì tổng thu đủ. C và L đều cần người phụ trách cùng mốc tra cứu, không treo vô hạn rồi tự coi đã giải quyết.

Bảng quyết định rút gọn:


| Điều đã biết | Phân loại | Tác động tiền | Tác động hàng |
|---|---|---|---|
| Cùng khoản thu, thêm bản tin | Bằng chứng lặp | Không tăng thu hoặc quyền hoàn | Không tạo thêm giữ chỗ/lệnh giao |
| Khoản thu mới, còn thiếu đúng bằng khoản mới | Thu bổ sung hợp lệ | Phân bổ phần cần thiết | Đánh giá điều kiện thực hiện theo chính sách |
| Khoản thu mới, nghĩa vụ đã đủ | Thu vượt | Ghi tiền thật, lập phần phải trả lại | Không tăng số lượng đặt hoặc giao |
| Khoản thu mới sau khi đơn đã hủy hết | Tiền đến sau chấm dứt nghĩa vụ bán | Ghi tiền và xử lý trả lại theo quyền thực tế | Không tự phục hồi đơn hoặc lấy lại hàng |
| Có dấu hiệu đảo thu/hoàn đã diễn ra ở nguồn | Biến động cần đối chiếu | Cập nhật đúng nghiệp vụ và hạn mức trước khi hoàn tiếp | Đánh giá riêng rủi ro/quyền thực hiện, không suy từ nhãn cũ |

## 8. Ví dụ hoàn chỉnh: giữ một lần mua, hoàn đúng một khoản thu vượt

### 8.1. Chuỗi chính của `DH-205`

Giả sử quyền giữ hàng của đơn vẫn hợp lệ và đơn chưa bị hủy. Tồn có thể cung ứng đúng 2 áo và 1 cốc của đơn; khoản thu thêm không đi kèm một yêu cầu mua mới.

| Bước | Bằng chứng/diễn biến | Quyết định tiền | Quyết định đơn và hàng |
|---|---|---|---|
| 1 | Chấp nhận `NV-205-v1 = 725.000` | Chưa thu | Một đơn, giữ đúng L1 = 2 và L2 = 1 theo chính sách |
| 2 | `CAP-A` được xác minh thu 725.000 | Ghi và phân bổ 725.000 một lần | Đủ cửa tiền; chỉ xác nhận thực hiện nếu quyền hàng vẫn hợp lệ |
| 3 | `BANK-B` được xác minh thu thêm 725.000 | Tổng thu 1.450.000; lập `EX-205-B = 725.000` từ `BANK-B` | Không tạo đơn, giữ tồn hoặc lệnh giao thứ hai |
| 4 | Phê duyệt hoàn `EX-205-B`, gửi `RF-B-1` | Nghĩa vụ trả lại vẫn 725.000; hoàn thành công vẫn 0 | Có thể tiếp tục đơn gốc nếu đủ mọi điều kiện thực hiện; tiền thừa không được dùng cho đơn khác |
| 5 | Mất phản hồi `RF-B-1` | Giữ trạng thái chưa rõ, tra đúng hồ sơ ở nguồn | Không tạo `RF-B-2` độc lập chỉ vì hết thời gian chờ |
| 6 | Bằng chứng nguồn xác nhận `RF-B-1` hoàn thành 725.000 | Tổng hoàn thành công 725.000; nghĩa vụ thừa còn 0 | Không thay số lượng mua hoặc trạng thái giao đã có |
| 7 | Hai thông báo thành công của `BANK-B` và thông báo hoàn được gửi lại | Thu vẫn 1.450.000, hoàn vẫn 725.000, thu ròng 725.000 | Không giao lại, không giải phóng/tiêu thụ tồn thêm |

Hồ sơ kết thúc ngoại lệ thu vượt phải chứng minh:

```text
Khoản phải trả theo đơn:             725.000
Thu thật CAP-A:                       725.000
Thu thật BANK-B:                      725.000
Tổng thu thật:                      1.450.000
Hoàn tiền thừa từ BANK-B:             725.000
Thu ròng còn lại:                     725.000
Phân bổ đáp ứng đơn:                  725.000
Số đơn mua / hiệu lực giao trong ca:  Một / không tăng vì thu thêm
```

Nếu `RF-B-1` thất bại có kết luận, nghĩa vụ `EX-205-B` không mất đi. Có thể có một lần thực hiện thay thế theo chính sách và khả năng nguồn, nhưng nó tiếp tục thực hiện cùng nghĩa vụ còn lại, không tạo thêm quyền nhận 725.000 thứ hai.

### 8.2. Nhánh hậu mãi: khách trả một áo sau khi đã giải quyết tiền thừa

Nhánh này nối sau khi hoàn tiền thừa đã xong và đơn đã giao đúng hàng. Khách được chấp nhận trả 1 áo L1. Theo chính sách mẫu, giá hoàn là 262.500, không phải giá niêm yết 300.000; không thu hồi ưu đãi và không hoàn phí giao.

- `RF-B-1 = 725.000` vẫn có nguyên nhân thu vượt và nguồn `BANK-B`.
- Nghĩa vụ `RET-205-L1 = 262.500` có nguyên nhân trả 1 áo, liên kết phần hàng trả và phần tiền `CAP-A` đã dùng đáp ứng đơn.
- Tổng hoàn thành công sau cả hai nghiệp vụ là `725.000 + 262.500 = 987.500`.
- Thu ròng là `1.450.000 − 987.500 = 462.500`.
- 462.500 khớp 1 áo giữ lại 262.500 + cốc 175.000 + phí giao 25.000.

Không lấy 725.000 tiền thừa đã hoàn để nói “khách đã được hoàn đủ nên không được trả áo nữa”. Hai quyền có nguyên nhân khác nhau. Cũng không hoàn 987.500 từ riêng một khoản thu 725.000: mỗi nguồn có lịch sử và hạn mức của nó.

### 8.3. Hai nhánh thay thế không cộng vào chuỗi hậu mãi trên

**Nhánh hủy cốc trước giao:** Nếu khách được chấp nhận hủy riêng L2 trong khi vẫn giao 2 áo, nghĩa vụ bán còn `525.000 + 25.000 = 550.000`. Khi cả hai khoản đã thu, phần cần trả lại gồm 725.000 tiền thừa từ `BANK-B` và 175.000 điều chỉnh hủy cốc từ `CAP-A`. Tổng trả lại là 900.000; thu ròng 550.000. Không cộng thêm khoản trả áo 262.500 của nhánh 8.2.

**Nhánh hủy toàn bộ trước giao:** Chính sách ca hoàn cả phí. Nghĩa vụ giữ lại bằng 0, tổng tiền thật 1.450.000 phải được giải quyết hết theo nguồn và kết quả đã có. Nếu 725.000 của `BANK-B` đã hoàn xong thì chỉ còn 725.000 của `CAP-A`, không tạo hai nghĩa vụ mới mỗi nghĩa vụ 1.450.000. Hàng chỉ được nhả theo lượng quyền giữ còn hiệu lực và chưa nhả, không cộng tồn theo số khoản thu.

### 8.4. Vì sao chọn các quyết định thiết kế này?

1. **Giữ thu thật tách khỏi phân bổ:** CAP-A và BANK-B vẫn tổng 1.450.000, nhưng chỉ 725.000 đáp ứng đơn. Nhờ vậy hồ sơ không che mất tiền khách đã trả và không coi phần thừa là nhu cầu mua thêm.
2. **Giữ nguồn và danh tính nghĩa vụ hoàn ổn định:** EX-205-B tiếp tục được thực hiện qua RF-B-1 hoặc một lần thay thế hợp lệ; mất phản hồi không sinh quyền mới. Điều này bảo vệ 725.000 đang chờ khỏi bị hoàn độc lập lần hai.
3. **Neo hậu mãi vào đơn vị và giá đã chốt:** 262.500/áo được dùng dù khoản thu vượt đã hoàn xong. Khách giữ đúng quyền trả hàng, còn mỗi nguồn vẫn có hạn mức giải thích được.
4. **Phân xử tiền và hàng riêng:** thêm BANK-B không thêm cốc cuối hoặc lệnh giao. Ở nhánh hủy toàn bộ, cùng tổng thu thật chuyển thành tiền phải trả lại chứ không phục hồi hàng của người mua khác.

Sản phẩm bàn giao cuối gồm bảng nguồn ở mục 5.2, nhật ký 8.1, nghĩa vụ hậu mãi 8.2 và quyết định nhánh 8.3. Nhánh hủy trước giao là **thay thế**, không cộng với nhánh đã giao rồi trả áo. Người nghiệm thu phải chỉ ra nhánh đang chạy trước khi cộng nghĩa vụ, tránh vừa hoàn 900.000 do hủy cốc vừa tự cộng 262.500 của ca trả áo khác.

## 9. Hoàn đang chờ, hoàn một phần và giới hạn theo nguồn


### 9.1. Tách quyền được nhận khỏi tiến độ nhận

Một nghĩa vụ hoàn có thể được thực hiện qua nhiều lần thử, nhưng số tiền được quyền trả lại chỉ hình thành từ căn cứ nghiệp vụ. Mất phản hồi hoặc gửi lại không nhân căn cứ ấy lên.

| Tình trạng của `EX-205-B` | Đã hoàn thành công | Còn phải giải quyết | Khách nên được biết |
|---|---:|---:|---|
| Vừa xác định thu vượt | 0 | 725.000 | Đã ghi nhận khoản thu thêm, đang xử lý trả lại |
| Đã gửi hoàn, chưa có kết quả cuối | 0 | 725.000 | Đã yêu cầu/đang xác minh hoàn, chưa báo đã nhận tiền |
| Xác nhận hoàn được 400.000 | 400.000 | 325.000 | Đã hoàn 400.000, còn xử lý 325.000 |
| Lần thực hiện phần còn lại thất bại có kết luận | 400.000 | 325.000 | Nghĩa vụ 325.000 còn nguyên, hồ sơ chưa đóng |
| Xác nhận hoàn thêm 325.000 | 725.000 | 0 | Phần tiền thừa đã hoàn đủ theo bằng chứng |

Ví dụ hoàn từng phần chỉ áp dụng khi phương thức và quy trình của ca cho phép. Không dùng cách chia nhỏ để bỏ qua việc kiểm tra một yêu cầu cũ chưa rõ kết quả.

### 9.2. Hạn mức không chỉ là “chưa hoàn thành công”

Trước khi phát sinh một lần hoàn, phải biết cả số đã hoàn thành công, các yêu cầu còn khả năng hoàn, nghĩa vụ đang thực hiện và biến động khác của khoản thu. Không gửi thêm 725.000 chỉ vì tổng hoàn thành công đang bằng 0 trong khi `RF-B-1` 725.000 vẫn chưa rõ.

Nếu yêu cầu cũ có thể tiếp tục thực hiện ở nguồn, số đó vẫn phải được tính vào ràng buộc chống hoàn vượt khi quyết định một yêu cầu mới. Cách thể hiện phụ thuộc hợp đồng nguồn, nhưng kết quả nghiệp vụ phải bảo đảm tổng tác động không vượt nghĩa vụ và hạn mức thực tế.

Khi nguồn báo một nghiệp vụ đảo thu, hoàn tự động hoặc tranh chấp, đối chiếu trước khi thực hiện tiếp. Bài không giả định các khoản này luôn độc lập hoặc luôn được cộng/trừ giống nhau. Phải xác định chúng có làm giảm khoản còn được giữ, đã trả khách hay chỉ là trạng thái đang tranh chấp, đồng thời giữ dấu vết của kết luận.

### 9.3. Đối chiếu quyền giữ tiền với dòng tiền thực tế

Trong một ca đã phân loại hết, không có tiền chưa xác định, phí, đảo thu hoặc tranh chấp, có thể kiểm:

```text
Tổng thu thật
= Giá trị được giữ lại hợp lệ
+ Tổng đã hoàn thành công
+ Tổng nghĩa vụ phải hoàn còn chưa hoàn thành
```

Ở `DH-205` sau trả 1 áo, nếu mới hoàn 400.000 tiền thừa và đã hoàn xong 262.500 tiền trả áo:

```text
1.450.000 = 462.500 + (400.000 + 262.500) + 325.000
Thu ròng thực tế đang còn = 1.450.000 − 662.500 = 787.500
Trong 787.500 đó: 462.500 được giữ hợp lệ, 325.000 còn phải trả khách.
```

Không gọi 787.500 là giá trị đơn hợp lệ chỉ vì tiền đang còn ở cửa hàng. Nếu có tiền chưa xác định, phải thêm đúng nhóm ấy vào phép đối chiếu, không ép bằng cách giảm nghĩa vụ hoàn. Đây là phép kiểm cho bộ dữ kiện đã nêu, không thay thế quy tắc kế toán, doanh thu hoặc quyết toán riêng của doanh nghiệp.

## 10. Cạnh tranh với hủy đơn, hết hạn và sản phẩm cuối

### 10.1. Khoản thu thứ hai không tạo thêm quyền hàng

Giả sử L2 là chiếc cốc cuối. Một quyền giữ hợp lệ đã được cấp cho `DH-205`. Khi `BANK-B` đến, không giữ thêm một cốc vì có khoản thu mới. Nếu tạo giữ chỗ theo từng giao dịch tiền, cùng khách đã tiêu thụ hai quyền cho một nhu cầu hoặc làm tồn âm dù chỉ mua một cốc.

Nếu đơn đã hết hạn và quyền cốc đã được nhả hợp lệ rồi cấp cho khách khác trước khi hai kết quả tiền được biết, cả hai khoản thu vẫn phải được ghi nhận. Nhưng không khoản nào tự lấy lại chiếc cốc. Cần xử lý tiền theo tình trạng đơn và chính sách đã công bố; muốn bán lại phải có quyền hàng và sự chấp nhận phù hợp, không âm thầm khôi phục đơn cũ.

### 10.2. Thu thứ hai cùng lúc với hủy một phần

Có hai sự kiện gần nhau: khách hủy L2 được chấp nhận, đồng thời `BANK-B` được ghi nhận. Hai lối xử lý có thể có bước trung gian khác nhau nhưng kết quả cuối của ca hủy cốc phải như nhau:

- Nghĩa vụ bán hiện tại 550.000.
- Tổng thu thật 1.450.000.
- Tiền thừa 725.000 và điều chỉnh hủy cốc 175.000 được tách theo nguyên nhân/nguồn phù hợp.
- Tổng phải trả lại 900.000, giảm dần đúng theo hoàn thực tế; không lập một nghĩa vụ tổng 900.000 rồi cộng thêm hai nghĩa vụ thành phần lần nữa.
- Quyền giao chỉ còn L1 = 2; L2 = 0. Việc đã đủ tiền không cho phép lệnh kho cũ giao cốc đã hủy.

Kế hoạch hoàn phải dựa phiên nghĩa vụ hiện hành và những hồ sơ hoàn đã tồn tại. Tác vụ đọc trước khi hủy không được ghi đè điều chỉnh sau hủy hoặc phát lại 725.000 mà không nhận ra nó đang được thực hiện.

### 10.3. Thu thứ hai trong đơn thu hộ

Khách có thể thanh toán online trong khi một kiện đã ra giao với yêu cầu thu hộ. Cần phân biệt:

1. Cửa hàng đã gửi yêu cầu bỏ thu hộ.
2. Đối tác đã xác nhận thay đổi có hiệu lực đúng kiện và đúng tiền.
3. Người giao vẫn đã thu tiền khách trên thực tế.
4. Đối tác chuyển tiền đã thu hộ về cửa hàng sau đó.

Chỉ khi online và thu hộ đều là hai lần khách trả thật cho cùng nghĩa vụ mới phân tích thu vượt theo hai nguồn. Việc đối tác chuyển lại tiền đã thu hộ không phải khách trả lần thứ ba. Khoản thu tiền mặt thật cần bằng chứng và quy trình hoàn phù hợp, không giả vờ nó là một giao dịch thẻ để dùng cùng thao tác hoàn.

Nếu chưa có xác nhận bỏ thu hộ, không báo khách chắc chắn “không cần trả người giao” theo một trạng thái nội bộ chưa có hiệu lực. Các thông báo và biện pháp vận hành phải được đặc tả theo trạng thái thực tế của kiện, phương thức và trách nhiệm xử lý ngoại lệ.

## 11. Thông tin cho khách và hồ sơ vận hành

### 11.1. Nói điều đã biết, tách điều đang xử lý

| Điều đã xác minh | Thông điệp phù hợp | Thông điệp dễ gây hại |
|---|---|---|
| Chỉ có hai bản tin của một khoản thu | Cửa hàng ghi nhận một khoản thu, không có khoản thu thứ hai theo hồ sơ đã kiểm tra | “Đã hoàn một lần” khi thực ra không có hoàn |
| Hai khoản thu thật, đã xác định 725.000 thừa | Đã xác nhận hai khoản và đang xử lý trả lại phần thu thêm 725.000 | “Hệ thống chỉ thấy một lần nên bạn kiểm tra lại ngân hàng” |
| Đã gửi yêu cầu hoàn nhưng chưa có kết quả cuối | Nêu số tiền, hồ sơ và trạng thái đang xử lý/xác minh | “Bạn đã nhận lại tiền” |
| Đã hoàn được 400.000 của 725.000 | Đã hoàn 400.000, còn 325.000 chưa hoàn tất | “Hoàn thành” vì một lần thực hiện đã xong |
| Tiền đến khi đơn đã hủy | Ghi nhận tiền và tiến độ giải quyết; tình trạng đơn vẫn được nói riêng | “Đơn đã phục hồi” chỉ vì có tiền |

Không tự hứa thời hạn cố định nếu chưa có căn cứ của phương thức và quy trình cửa hàng. Thông báo cần chỉ rõ bước tiếp theo hoặc kênh theo dõi, tránh để khách mở thêm lần trả vì không biết khoản cũ đang được xử lý.

### 11.2. Dữ liệu bàn giao cho hỗ trợ và đối chiếu

Một phiếu ngoại lệ nên đủ để người nhận việc không phải đoán lại:

- Mã đơn, phiên nghĩa vụ, khách hoặc người trả được nhận diện theo quyền truy cập phù hợp.
- Danh sách khoản thu thật, số tiền/tiền tệ, nguồn, định danh và bằng chứng liên kết.
- Căn cứ chọn phân bổ giữ lại và thời điểm/phiên quyết định có hiệu lực.
- Từng nghĩa vụ hoàn: nguyên nhân, số tiền, nguồn gốc, phần hàng nếu có, số đã hoàn và phần còn lại.
- Các lần thực hiện còn khả năng tác động; hồ sơ chưa rõ kết quả không được bỏ khỏi màn hình.
- Trạng thái đơn và quyền hàng độc lập với tiến độ tiền.
- Người phụ trách, lý do cần can thiệp, quyền thực hiện và dấu vết quyết định thủ công.

Không cần lưu hoặc hiển thị đầy đủ số thẻ, mã bảo mật hoặc thông tin đăng nhập để chứng minh hai lần thu. Dùng định danh được phép và dữ liệu đã che phù hợp. Nếu cần xác minh người nhận khi nguồn gốc không xử lý được, đi đúng quy trình đã được phê duyệt, không lấy một tài khoản do tin nhắn bất kỳ cung cấp làm nơi chuyển tiền.

### 11.3. Điều kiện đóng khác nhau giữa đơn và ngoại lệ tiền

Đơn có thể đã giao xong trong khi khoản thu vượt chưa hoàn tất. Ngoại lệ tiền có thể đã xử lý xong nhưng đơn vẫn đang chờ giao hoặc còn quyền trả hàng. Đóng một hồ sơ không tự đóng hồ sơ kia.

Chỉ kết luận ngoại lệ thu vượt đã giải quyết khi: mọi khoản thu liên quan đã được phân loại; phần được giữ có căn cứ; nghĩa vụ trả lại đã được thực hiện đủ hoặc có kết luận hợp lệ khác được lưu; không còn lần thực hiện chưa rõ có thể gây hoàn thêm; và thông tin khách nhận phù hợp với bằng chứng cuối.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai hoặc hậu quả | Cách sửa ở mức nghiệp vụ |
|---|---|---|
| Chặn mọi khoản thu thứ hai theo mã đơn | Bỏ mất khoản thu bổ sung hợp lệ hoặc tiền khách đã trả thật | Nhận diện khoản thu trước, sau đó mới phân bổ theo nghĩa vụ |
| Thấy hai mã khác nhau là hoàn ngay một khoản | Có thể là hai đối tượng cùng mô tả một khoản thu | Kiểm quan hệ ở nguồn và ý nghĩa từng định danh |
| Xóa giao dịch thứ hai để tổng khớp đơn | Tiền thật mất khỏi hồ sơ, khách không có căn cứ nhận lại | Ghi đầy đủ tổng thu, tách phân bổ và nghĩa vụ hoàn |
| Hai tác vụ cùng phân bổ toàn bộ phần còn thiếu | Đơn được coi cần gấp đôi tiền hoặc cả hai đều được giao | Chốt một kết quả phân bổ nhất quán theo phiên hiện hành |
| Mỗi tác vụ tự hoàn khoản nó vừa thấy | Có thể hoàn cả hai nguồn trong khi vẫn giao đơn | Một kế hoạch nguồn và nghĩa vụ hoàn được liên kết, có hiệu lực rõ |
| Thêm hàng để dùng hết khoản thu thứ hai | Tạo mua mới chưa được khách chấp nhận và tiêu thụ tồn ngoài ý định | Hoàn tiền thừa; mua thêm cần một quyết định mua hợp lệ riêng |
| Gộp hoàn thừa với hoàn hàng thành một số | Không truy được quyền trả, nguồn tiền hoặc hạn mức còn lại | Tách nguyên nhân, phần hàng và nguồn, có thể đối chiếu tổng nhưng không nhân nghĩa vụ |
| Gửi hoàn là báo đã hoàn | Che nghĩa vụ đang chờ hoặc thất bại | Chỉ tăng hoàn thành công khi có bằng chứng phù hợp |
| Mất phản hồi thì tạo yêu cầu hoàn độc lập mới | Hai lần thực hiện có thể cùng thành công | Tra hồ sơ cũ, bảo vệ phần đang có khả năng tác động trước khi thay thế |
| Hoàn từ nguồn tiện nhất | Sai nguồn, sai hạn mức hoặc mất căn cứ bảo đảm đơn | Theo chính sách nguồn và kiểm tra mọi phân bổ/hoàn hiện hành |
| Tiền muộn tự khôi phục đơn hết hạn | Giành lại sản phẩm cuối đã cấp khách khác | Ghi tiền và xử lý quyền lợi, không hồi sinh quyền hàng bằng callback |
| Tính tiền hoàn theo giá niêm yết | Hoàn cả phần khách không trả và sai phân bổ ưu đãi | Dùng giá thực trả từng đơn vị cùng chính sách hủy/trả |
| Đối tác chuyển tiền COD bị cộng là khách trả thêm | Tạo thu thừa giả và có thể hoàn tiền không được quyền hoàn | Liên kết thu hộ và chuyển tiền đối soát vào cùng khoản khách trả |
| Hồ sơ đã giao thì đóng luôn tiền thừa | Khách còn tiền phải nhận nhưng không ai phụ trách | Tách vòng đời ngoại lệ tiền với vòng đời thực hiện đơn |

## 13. Bộ tiêu chí nghiệm thu theo tác động tiền và hàng

Các tiêu chí cần kiểm tra từ cùng bộ trạng thái, không chỉ nhìn thông báo màn hình.

| Mã | Cho trước và sự kiện | Kết quả phải kiểm chứng |
|---|---|---|
| AC-01 | Một khoản `CAP-A` được báo nhiều lần qua các kênh | Chỉ một khoản thu 725.000; không lập hoàn thừa hoặc lệnh giao mới |
| AC-02 | `CAP-A` và `BANK-B` được xác minh là hai khoản thật của `NV-205-v1` | Tổng thu 1.450.000; chỉ 725.000 đáp ứng nghĩa vụ; phần còn lại có hồ sơ nguồn rõ |
| AC-03 | Nghĩa vụ 725.000, hai khoản hợp lệ 200.000 và 525.000 | Đủ tiền, không sinh hoàn thừa chỉ vì có hai khoản |
| AC-04 | Hai tác vụ cùng đọc đơn chưa đủ trước khi chốt hai khoản 725.000 | Chỉ một phân bổ đủ hiệu lực; không có hai quyền giao hoặc hai kế hoạch hoàn mâu thuẫn |
| AC-05 | `EX-205-B` đang thực hiện, yêu cầu xử lý và bản tin thu gửi lại | Vẫn một nghĩa vụ 725.000, không mở thêm khoản hoàn độc lập |
| AC-06 | `RF-B-1` mất phản hồi nhưng còn khả năng thành công | Giữ trạng thái chưa rõ và tra cùng hồ sơ; chưa báo hoàn xong, không tạo tác động vượt nghĩa vụ |
| AC-07 | Đã hoàn 400.000 tiền thừa, còn 325.000 | Màn hình, báo cáo và hồ sơ hỗ trợ cùng thể hiện 400.000 đã xong, 325.000 còn phải xử lý |
| AC-08 | Tiền thừa đã hoàn xong, khách được chấp nhận trả 1 áo L1 | Tạo nghĩa vụ hậu mãi 262.500 đúng nguồn; không từ chối vì đã hoàn tiền thừa và không lấy giá 300.000 |
| AC-09 | Hủy cốc hợp lệ đồng thời khoản thứ hai đến | Kết quả cuối giữ hợp lệ 550.000; tổng trả lại 900.000 theo hai nguyên nhân, không cộng trùng |
| AC-10 | Hủy toàn bộ trước giao, cả hai khoản đã thu | Nghĩa vụ giữ lại 0; giải quyết tổng 1.450.000 trừ những phần đã hoàn; nhả hàng đúng một lần |
| AC-11 | Đơn hết hạn, cốc cuối đã cấp hợp lệ cho khách khác; khoản thu đến | Ghi tiền và hồ sơ xử lý nhưng không lấy lại cốc, không tạo thêm đơn hoặc giữ chỗ |
| AC-12 | Đơn đã giao; bản tin khoản thu thừa và hoàn được gửi lại | Không giao lại, không tăng thu/hoàn lũy kế, giữ được dấu vết bằng chứng |
| AC-13 | Khách trả hai đơn riêng đã xác nhận, mỗi đơn 725.000 | Phân bổ theo đúng hai nghĩa vụ; không hoàn một khoản chỉ vì cùng khách và số tiền |
| AC-14 | Một nguồn sai tiền tệ hoặc không chứng minh được thuộc đơn | Chờ xác minh trong phạm vi riêng, không quy đổi/cộng bừa để gọi là đủ hoặc thừa |
| AC-15 | Online và thu hộ đều đã thu thật cùng nghĩa vụ; đối tác chuyển lại tiền thu hộ | Chỉ hai khoản khách trả, không có khoản thứ ba do đối soát; xử lý vượt theo đúng nguồn và quyền |
| AC-16 | Có nghiệp vụ đảo thu hoặc hoàn tự động mới được phát hiện | Đối chiếu lại căn cứ, tiến độ và hạn mức trước tác động tiếp; không vừa bỏ qua tiền biến động vừa hoàn thêm theo bản cũ |

Một ca đạt cần thu thập đủ hồ sơ thu, phân bổ, hoàn, trạng thái hàng và các tác động phát sinh. Nhãn “đã thanh toán” hoặc “đã hoàn” không tự chứng minh các bất biến trên.

## 14. Bài thực hành

Mỗi bài dưới đây độc lập, không cộng tiền hoặc số lượng giữa các bài. Người học cần nộp phép tính, quyết định theo nguồn, trạng thái khách được thấy và ít nhất ba tiêu chí nghiệm thu có thể quan sát.

### Bài 1. Hai khoản thành công nhưng chỉ một phần khoản sau là thừa

Đơn `BT-501` có nghĩa vụ đã chốt 860.000 VND, gồm hàng sau giảm 830.000 và phí 30.000. Không có hủy, trả hoặc phí nguồn. Chính sách cho dùng nhiều nguồn và phân bổ một phần. Khoản `Q1` thu 500.000 đã được phân bổ trước; khoản `Q2` thu thêm 500.000. Cả hai là khoản thu thật độc lập. Phần cần giữ của `Q2` được dùng hoàn tất nghĩa vụ, phần còn lại hoàn từ chính `Q2`.

Yêu cầu: tính phân bổ từng nguồn và phần vượt; xác định số hoàn tối đa theo nghĩa vụ thừa; nêu kết quả khi thông báo `Q2` được nhận thêm ba lần trong lúc hoàn chưa rõ kết quả. Không dùng số lần thông báo để thay số khoản thu.

### Bài 2. Thu vượt và trả một dòng là hai quyền khác nhau

Đơn `BT-502` có 2 hộp trà giá 240.000/hộp và 1 ấm giá 320.000. Mã giảm 80.000 phân bổ theo tỷ trọng tiền hàng; phí 20.000 không hoàn khi vẫn giữ hàng. Hai khoản `S1` và `S2` đều thu đủ tổng đơn. `S1` đã phân bổ cho đơn; `S2` là tiền thừa và đã hoàn toàn bộ. Sau giao, khách được chấp nhận trả 1 hộp trà, không thu hồi ưu đãi.

Yêu cầu: lập bảng giá thực trả từng dòng/đơn vị, tổng thu, hoàn do thu vượt, hoàn trả trà và thu ròng cuối. Chỉ rõ tại sao tiền đã hoàn từ `S2` không tước quyền trả trà, và không được hoàn cả hai nguyên nhân từ riêng `S1`.

### Bài 3. Mất phản hồi hoàn khi khoản thu thứ hai đến sau hủy

Đơn `BT-503` đã hủy toàn bộ trước giao theo chính sách hoàn cả phí; nghĩa vụ giữ lại bằng 0. Một khoản `U1` thu 630.000 đã được xác minh, đang có yêu cầu hoàn 630.000 `RU1`, nhưng cửa hàng mất phản hồi và chưa biết kết quả. Sau đó phát hiện khoản thu thật thứ hai `U2 = 630.000`, cùng nghĩa vụ. Tồn của đơn đã được nhả và sản phẩm cuối đã cấp khách khác. Không có biến động tiền nào khác được biết.

Yêu cầu: lập hồ sơ theo hai nguồn, phân biệt số được quyền trả lại với số đã hoàn thành công được chứng minh; nêu việc cần làm với `RU1`, việc được phép làm với `U2` sau khi kiểm tra hồ sơ liên quan, và tác động lên quyền hàng. Sau đó xét bằng chứng mới cho biết `RU1` đã hoàn xong: cập nhật tổng mà không tạo một nghĩa vụ thứ ba.

### Bài 4. Hai khoản tiền thật từ online và thu hộ

Đơn `BT-504` có hàng sau ưu đãi 940.000 và phí giao 30.000; tổng 970.000. Cửa hàng cho phép giao thu hộ toàn bộ. Kiện đã ra giao. Khách thanh toán online đủ 970.000; yêu cầu bỏ thu hộ được gửi nhưng chưa có xác nhận có hiệu lực. Người giao sau đó vẫn thu thật 970.000 của khách, có bằng chứng đúng kiện. Một ngày sau, đối tác chuyển 970.000 đã thu hộ về cửa hàng; giả định không có phí hoặc khấu trừ. Chính sách ca chọn giữ khoản online và xử lý hoàn khoản thu hộ qua quy trình đã được phê duyệt, chưa có hoàn nào được thực hiện.

Yêu cầu: xác định có bao nhiêu lần khách trả thật và tổng thu, phần vượt, nguồn phải trả lại; giải thích vì sao chuyển tiền đối soát không là lần trả thứ ba. Chỉ ra trạng thái còn thiếu khiến thông báo “không cần trả người giao” trước đó không có đủ căn cứ, và đề xuất ba tiêu chí để gửi lại yêu cầu bỏ thu hộ/hoàn không tạo tác động mới.

## 15. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án Bài 1: phân bổ một phần khoản thu sau</summary>

### 15.1. Đối chiếu Bài 1

`Q1` đáp ứng 500.000 nên còn thiếu 360.000. `Q2` phân bổ 360.000, còn thừa 140.000. Tổng thu 1.000.000 = 860.000 được giữ + 140.000 phải trả lại. Sau hoàn đủ 140.000, thu ròng 860.000.

Thông báo `Q2` thêm ba lần vẫn là cùng khoản 500.000, không tạo tổng thu 2.500.000 và không tạo thêm ba nghĩa vụ hoàn 140.000. Khi yêu cầu hoàn chưa rõ kết quả, chỉ biết nghĩa vụ còn phải giải quyết theo hồ sơ, chưa có bằng chứng tăng hoàn thành công. Tra lần thực hiện hiện có và bảo vệ hạn mức đang có khả năng tác động trước một hành động tiếp theo.

Ba tiêu chí mẫu: phân bổ `Q2` không vượt 360.000; tổng nghĩa vụ vượt chỉ 140.000; nhận lại cùng khoản thu và cùng yêu cầu xử lý không tăng tiền, quyền hoàn hoặc số lần giao.

</details>

<details>
<summary>Mở đáp án Bài 2: tách hoàn thừa và hoàn trả trà</summary>

### 15.2. Đối chiếu Bài 2

Hàng trước giảm 800.000; giảm 80.000, còn 720.000; cộng phí 20.000 thành 740.000. Dòng trà trước giảm 480.000 nhận giảm 48.000, thực trả 432.000, tức 216.000/hộp. Ấm nhận giảm 32.000, thực trả 288.000.

Hai khoản thật tổng 1.480.000. `S2` được hoàn 740.000 vì thu vượt. Trả 1 hộp trà tạo nghĩa vụ 216.000 từ phần `S1` đã đáp ứng đơn. Sau hoàn đủ cả hai, tổng hoàn 956.000; thu ròng `1.480.000 − 956.000 = 524.000`. Kết quả khớp trà giữ lại 216.000 + ấm 288.000 + phí 20.000.

Không hoàn 956.000 từ `S1` vì nguồn này chỉ có 740.000 và còn phải giải thích phần giữ lại. Hai nguyên nhân có hồ sơ riêng; sự kiện hoàn lặp của `S2` không làm tăng phần hậu mãi hay giảm quyền khách trả trà.

Ba tiêu chí bổ sung: (1) Khi xác minh S1 và S2 cùng thu 740.000 thì tổng thu là 1.480.000, chỉ S1 đáp ứng đơn và S2 phải trả 740.000; không tạo giữ hàng lần hai. (2) Khi chấp nhận trả một hộp trà thì phát sinh 216.000 từ S1, vì đây là thực trả của một đơn vị, không bị trừ bởi khoản hoàn thừa S2. (3) Khi cả hai khoản hoàn đã xong và thông báo S2 đến lại thì tổng hoàn vẫn 956.000, ròng 524.000; khách không thấy yêu cầu thanh toán lại hoặc khoản hoàn mới.

</details>

<details>
<summary>Mở đáp án Bài 3: hoàn chưa rõ và tiền đến sau hủy</summary>

### 15.3. Đối chiếu Bài 3


Có hai khoản thu thật, tổng 1.260.000; nghĩa vụ bán giữ lại bằng 0. Cả hai nguồn cần được giải quyết hết, nhưng tiến độ khác nhau:

| Nguồn | Số phải trả lại theo quyền trong ca | Hoàn thành công đã chứng minh lúc đầu | Việc tiếp theo |
|---|---:|---:|---|
| `U1` | 630.000 | Chưa có căn cứ kết luận | Tra `RU1`; không tạo hoàn độc lập thứ hai cho cùng 630.000 |
| `U2` | 630.000 | 0 | Sau xác minh nguồn và không có hồ sơ hoàn/điều chỉnh khác, lập nghĩa vụ riêng đúng nguồn rồi thực hiện theo quyền |

“Chưa có căn cứ kết luận” không phải xác nhận nguồn chưa hoàn. Vì vậy không cộng số chưa rõ thành tiền chắc chắn đang giữ và không báo khách đã nhận. Khi có bằng chứng `RU1` hoàn xong, tổng hoàn thành công được chứng minh tăng 630.000, nghĩa vụ còn chưa hoàn tất thuộc `U2` là 630.000 nếu chưa có kết quả khác. Không tạo nghĩa vụ mới từ chính kết quả hoàn.

Đơn vẫn hủy; không tái giữ hoặc giao sản phẩm cuối. Nhả quyền đã xong không được chạy lại vì có hai khoản thu. Ngoại lệ tiền chỉ đóng sau khi `U2` cũng có kết quả giải quyết phù hợp và không còn lần thực hiện chưa rõ có thể gây tác động thêm.

Ba tiêu chí bổ sung: (1) Khi RU1 còn chưa rõ thì hồ sơ giữ nguyên quyền hoàn U1 630.000 và chặn một hoàn độc lập cho cùng phần tiền; khách thấy đang xác minh, không phải đã hoàn. (2) Khi U2 được xác minh là khoản thật mới thì ghi thêm 630.000 và một nghĩa vụ đúng nguồn, không tái giữ sản phẩm cuối. (3) Khi RU1 được chứng minh đã hoàn đủ và cùng kết quả tới lại thì tổng hoàn được chứng minh chỉ 630.000, còn xử lý U2 630.000 nếu chưa hoàn; không tạo thêm nghĩa vụ từ tin xác nhận.

</details>

<details>
<summary>Mở đáp án Bài 4: online, thu hộ và đối soát</summary>

### 15.4. Đối chiếu Bài 4


Khách trả hai lần thật: online 970.000 và tiền thu hộ 970.000, tổng 1.940.000. Nghĩa vụ đơn 970.000 đã được khoản online đáp ứng theo chính sách ca; phần vượt 970.000 gắn nguồn thu hộ. Đối tác chuyển lại tiền thu hộ là bước đối soát/chuyển tiền của khoản đã ghi, không làm tổng khách trả tăng lên 2.910.000.

Còn thiếu bằng chứng bỏ thu hộ có hiệu lực đúng kiện và đúng số tiền trước mốc thu. Gửi yêu cầu không đồng nghĩa người giao đã nhận và áp dụng. Không dùng thao tác “hoàn online” cho 970.000 trong khi hồ sơ vẫn nói giữ online và trả lại tiền mặt mà không có quyết định chuyển nguồn phù hợp.

Ba tiêu chí mẫu: (1) gửi lại cùng yêu cầu bỏ thu hộ không sinh lần thay đổi độc lập và vẫn trả đúng trạng thái có hiệu lực; (2) đối soát tiền về liên kết khoản thu hộ hiện hữu, không tăng số lần khách trả; (3) gửi lại hồ sơ hoàn thu hộ chỉ tiếp tục cùng nghĩa vụ 970.000, thông báo đang xử lý đến khi có bằng chứng hoàn xong, không hoàn gấp đôi.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao hai mã giao dịch khác nhau chưa đủ để khẳng định khách đã trả hai lần, và cùng mã đơn cũng chưa đủ để gộp mọi khoản thành một?
2. Tổng thu thật lớn hơn nghĩa vụ có luôn làm toàn bộ khoản thu sau thành tiền thừa không?
3. Vì sao gửi lại một yêu cầu với tính không lặp ở nguồn chưa thay thế được việc chốt phân bổ nhất quán cho hai khoản thu khác nhau?
4. Nghĩa vụ hoàn, lần thực hiện hoàn và số hoàn thành công khác nhau ở đâu khi mất phản hồi?
5. Đã hoàn đủ tiền thừa có cho phép từ chối quyền trả một dòng sau giao hoặc dùng lại giá niêm yết để hoàn không?
6. Vì sao kết thúc giao hàng và nhận tiền đối soát thu hộ không tự chứng minh ngoại lệ thu vượt đã được đóng?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Hai mã có thể là hai đối tượng mô tả cùng một luồng tiền, nên cần quan hệ và bằng chứng nguồn. Mã đơn chỉ là liên kết nghĩa vụ; một đơn có thể nhận hai khoản thật hoặc nhiều khoản bổ sung hợp lệ. Phải nhận diện từng khoản trước khi phân bổ.
2. Không. Ví dụ nghĩa vụ 860.000, đã phân bổ 500.000, khoản sau 500.000 thì chỉ 140.000 thừa khi được phép phân bổ từng phần. Phần thừa phụ thuộc nhu cầu còn thiếu và chính sách, không phụ thuộc thứ tự tên giao dịch.
3. Bảo đảm cho cùng một yêu cầu không quyết định hai khoản thật phải dùng nguồn nào. Hai tiến trình vẫn có thể cùng tiêu thụ một phần thiếu hoặc cùng chọn hoàn cả hai; cần một kết quả phân bổ có hiệu lực trên trạng thái hiện hành và kiểm thử cạnh tranh ở cấp nghĩa vụ.
4. Nghĩa vụ là quyền nhận lại có căn cứ; lần thực hiện là một nỗ lực đáp ứng quyền ấy; số hoàn thành công chỉ tăng từ chứng cứ phù hợp. Mất phản hồi không chứng minh đã thất bại hay hoàn xong, nên phải tra lần cũ và giữ ràng buộc chống hoàn vượt trước hành động mới.
5. Không. Hoàn thừa trả phần không phục vụ đơn, còn hoàn trả hàng điều chỉnh quyền của phần đã mua. Phải giữ giá thực trả theo phân bổ gốc và chính sách; hai nguyên nhân có nguồn/hạn mức riêng, không bù trừ để tước quyền khách hoặc hoàn vượt nguồn.
6. Giao hàng nói về thực hiện, còn đối soát là chuyển tiền của khoản khách đã trả. Cả hai không chứng minh khoản thu thừa đã được trả lại đủ. Chỉ đóng ngoại lệ khi mọi nguồn, nghĩa vụ còn lại và lần thực hiện chưa rõ đã được giải quyết, cùng thông tin khách khớp bằng chứng.

</details>

## 17. Checklist nghiệm thu

- [ ] Xác minh từng khoản thu theo đúng nguồn, danh tính, tiền tệ và nghĩa vụ; không đếm mã bản tin thành khoản thu.
- [ ] Thử tin lặp của một khoản, hai khoản bổ sung hợp lệ và hai khoản thật vượt nghĩa vụ; ba ca có kết quả khác nhau.
- [ ] Đối chiếu phân bổ từng nguồn với nghĩa vụ hiện hành; phần được giữ không tăng chỉ vì một khoản thu mới xuất hiện.
- [ ] Chốt quy tắc nguồn giữ/nguồn hoàn và kiểm thử hai khoản đến đồng thời không tạo hai phân bổ đủ hoặc hai kế hoạch hoàn mâu thuẫn.
- [ ] Giữ đủ tổng thu thật; không xóa khoản thứ hai, thêm hàng hoặc tự chuyển tiền thừa sang mua mới chưa được chấp nhận.
- [ ] Liên kết mỗi nghĩa vụ hoàn với nguyên nhân, nguồn, số đã hoàn và phần còn mở; không cộng lại nghĩa vụ tổng với các phần thành phần.
- [ ] Tra yêu cầu hoàn mất phản hồi và tính phần còn khả năng tác động trước khi thay thế; bản gửi lại không tạo hoàn độc lập.
- [ ] Kiểm tra hoàn từng phần và hoàn thất bại không xóa quyền nhận phần còn lại; thông tin khách tách đang xử lý khỏi hoàn xong.
- [ ] Tính hủy/trả từng đơn vị theo giá và phân bổ đã chốt; tách hoàn thừa khỏi hậu mãi và không vượt hạn mức từng nguồn.
- [ ] Thử hủy đồng thời thu thêm, hết hạn và sản phẩm cuối: ghi đủ tiền nhưng không hồi sinh hàng hoặc giao theo lệnh cũ.
- [ ] Phân biệt thu online, thu hộ khách và chuyển tiền đối soát; không tạo khoản khách trả thứ ba từ cùng tiền thu hộ.
- [ ] Chỉ đóng ngoại lệ sau khi nguồn tiền, nghĩa vụ còn lại và lần thực hiện chưa rõ đã được giải quyết; không lộ dữ liệu thẻ hoặc nhận tài khoản hoàn chưa xác minh.

## 18. Kết luận: bảo toàn tiền thật, một nghĩa vụ và từng quyền khách hàng


Xử lý đúng hai giao dịch cùng thu thành công không có nghĩa chọn một giao dịch rồi xóa giao dịch còn lại. Cần nhìn đủ bốn lớp: sự thật thu, phân bổ đáp ứng nghĩa vụ, phần phải trả lại và tiến độ thực hiện trả lại.

Các quyết định phải cùng bảo vệ ba kết quả: khách không bị giữ tiền ngoài nghĩa vụ hợp lệ; đơn không được tạo, giữ tồn hay giao thêm vì tiền đến hai lần; hủy/trả một phần vẫn tính đúng theo từng dòng và ưu đãi đã chốt. Một ngoại lệ thu vượt được giải quyết tốt là hồ sơ mà người học có thể giải thích từng nguồn tiền, từng nghĩa vụ còn mở và từng phần hàng, kể cả khi thông báo đến lặp, khác thứ tự hoặc sau khi đơn đã kết thúc.

## 19. Tài liệu tham khảo

Các tài liệu dưới đây dùng để kiểm chứng khái niệm và giới hạn của nguồn. Ví dụ Nắng và thu hộ trong bài là chính sách giả định; không suy mọi phương thức đều có khả năng hoàn giống Stripe.

1. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần, giới hạn tổng hoàn theo khoản thu, nguồn nhận hoàn và trạng thái hoàn chưa xong/thất bại; đối chiếu quyền hoàn với tiến độ thực hiện.
2. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu xác minh nguồn, bản tin trùng và xử lý sự kiện bất đồng bộ; dùng khi phân biệt một khoản được báo lại với hai khoản thu thật.
3. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cứu phạm vi bảo vệ khi gửi lại cùng yêu cầu và nội dung không khớp; không coi một khóa yêu cầu là bảo đảm mọi phân bổ hoặc mọi khoản thu đều tự duy nhất.
