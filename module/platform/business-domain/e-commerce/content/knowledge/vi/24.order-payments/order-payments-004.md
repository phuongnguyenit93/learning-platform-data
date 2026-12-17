# Phân tích thu trước, trả sau và thu khi giao trong phạm vi đơn hàng

> **Trọng tâm:** Phân tích thu trước, trả sau và thu khi giao bằng điều kiện nhận đơn, điều kiện giao từng phần và bằng chứng tiền gắn với dòng hàng của bản đơn đã chốt. **Nguyên tắc cốt lõi:** Tách nghĩa vụ thanh toán, khoản khách đã trả và tiền đối tác chuyển về để hủy hoặc trả một phần chỉ làm giảm phải thu hay phát sinh hoàn đúng số tiền, đúng một lần.

## Mục tiêu học tập

- Phân biệt ba mô hình thu bằng cửa chấp nhận đơn, cửa bàn giao và bằng chứng xác nhận khách đã trả; không dùng một nhãn tiền chung thay cho các quyết định này.
- Thiết kế kế hoạch thu có phiên bản, phân bổ về dòng hàng, số lượng và nhóm giao sao cho tách kiện hoặc đổi phương thức không làm tăng nghĩa vụ đã chốt.
- Tính nghĩa vụ hiện tại, thu ròng, còn phải thu và tiền COD chờ đối tác chuyển từ các khoản thu, điều chỉnh, hoàn đã xác minh và hoàn đang xử lý.
- Xác định đúng phần giảm phải thu, giải tỏa quyền chưa dùng và hoàn khoản đã thu khi hủy hoặc trả một phần đơn có một hay nhiều nguồn tiền.
- Viết tiêu chí nghiệm thu bảo vệ quyền hàng và quyền tiền khi khách gửi lại yêu cầu, khoản thu đến muộn, nhiều người cùng mua món cuối hoặc kết quả hoàn chưa rõ.

## 1. Bài toán: cùng một đơn nhưng lời hứa về tiền có thể khác nhau

Một đơn trị giá 750.000 đồng có thể được thu đủ trước khi kho làm việc, được giao trước rồi khách thanh toán trong một thời hạn đã thỏa thuận, hoặc được thu tiền khi giao hàng. Ba cách này thay đổi điều kiện chấp nhận đơn, điều kiện xuất hàng, số còn phải thu và cách xử lý hủy hoặc trả. Chúng không tự làm thay đổi giá đã được khách xác nhận.

Sai lầm hay gặp là xem phương thức trả tiền như một nhãn trang trí ở đầu đơn: `PREPAID`, `POSTPAID` hoặc `COD`. Một nhãn không cho biết tiền đã thực sự thu chưa, phần hàng nào được phép giao, ai đang nợ ai và có cần hoàn một khoản đã thu hay chỉ giảm một khoản chưa thu. Bài phân tích phải nối được từng quyết định về tiền với dòng hàng, số lượng, nhóm giao và bằng chứng tương ứng.

Trong bài này, **thu trước** nghĩa là một phần hoặc toàn bộ giá trị phải được xác nhận đã thu trước mốc nghiệp vụ được quy định; **trả sau** nghĩa là nhà bán cho phép nghĩa vụ thanh toán còn mở sau mốc chấp nhận hoặc giao; **thu khi giao** là bố trí thu của lần giao theo bằng chứng thu hộ. Không suy từ tên gọi một quy tắc giống nhau cho mọi nhà bán hoặc cổng thanh toán.

Phạm vi là yêu cầu nghiệp vụ của đơn thương mại điện tử: ai được nhận đơn, ai được giao, thu cho phần nào, còn bao nhiêu và hủy/trả ảnh hưởng gì. Không thiết kế toàn bộ tín dụng, kế toán tổng hợp hoặc hệ thống của đơn vị tài trợ. Các hạn mức, thời hạn, chính sách phí và cách hoàn trong ví dụ là giả định học tập được công bố, không phải quy định mặc định của thị trường.

Một bản đặc tả tốt phải trả lời riêng ít nhất năm câu hỏi:

1. Khách đã chấp nhận trả cho bản đơn nào, với giá và ưu đãi nào?
2. Mốc nào cho phép nhận đơn và mốc nào cho phép giao từng phần?
3. Bằng chứng nào xác nhận đã thu, khác gì với yêu cầu trả tiền hoặc quyền được thu?
4. Sau hủy/trả, cần giảm phải thu, giải tỏa quyền chưa thu hay hoàn khoản đã thu?
5. Nếu tiền và hàng được xác nhận ở những thời điểm khác nhau, quyền lợi của khách và quyền giữ hàng được bảo vệ thế nào?

## 2. Tách các đối tượng trước khi so sánh ba cách thu

### 2.1. Nghĩa vụ của đơn không phải giao dịch tiền

| Đối tượng | Câu hỏi được giải quyết | Ví dụ | Không được suy ra chỉ từ đối tượng này |
| :--- | :--- | :--- | :--- |
| Bản đơn được chấp nhận | Khách và nhà bán đã cam kết những hàng, phí và điều kiện gì? | O-2404-v1, tổng 750.000 | Tiền đã vào tài khoản |
| Nghĩa vụ thanh toán | Còn phải đáp ứng bao nhiêu theo phiên bản có hiệu lực? | 750.000 trước hủy/trả | Đã có giao dịch thu |
| Kế hoạch thu | Thu lúc nào, từ ai, cho phần nào, bằng nguồn nào? | Thu trước đủ hoặc COD hai nhóm | Các lần thu đã thành công |
| Yêu cầu/lần thử thanh toán | Đã đề nghị thực hiện việc gì? | PAY-TRY-1 xin thu 750.000 | Khách đã trả thành công |
| Quyền được thu | Có thể đề nghị thu trong giới hạn nào? | Quyền thu thẻ 750.000 | Đã thực thu 750.000 |
| Khoản thu được xác nhận | Bao nhiêu đã được thu từ khách theo bằng chứng hợp lệ? | CAP-1 thành công 750.000 | Mọi dòng đều đã giao |
| Bằng chứng thu hộ | Đơn vị giao đã nhận bao nhiêu cho lần giao? | COL-F1 nhận 570.000 | Nhà bán đã nhận tiền chuyển về |
| Chuyển tiền thu hộ | Đối tác đã chuyển phần tiền thu hộ nào về nhà bán? | REM-1 chuyển 570.000 | Có một lần khách trả mới |
| Quyền/nghĩa vụ hoàn | Sau điều chỉnh, phải trả lại khách bao nhiêu? | RET-1 duyệt 270.000 | Khoản hoàn đã thành công |
| Giao dịch hoàn | Tiến trình thực hiện trả tiền của một nghĩa vụ | RF-1 đang xử lý | Được phép hoàn lại bằng mã mới |

Định nghĩa “đã thu” phải có nguồn có thẩm quyền theo từng phương thức. Ví dụ với COD, nhà bán có thể dùng xác nhận thu tiền đã kiểm chứng của đối tác để ghi khách đã trả, trong khi theo dõi tiền chưa chuyển về ở sổ đối tác. Không lấy ảnh màn hình chuyển khoản hoặc lời ghi chú làm bằng chứng tự động nếu hợp đồng đối chiếu chưa cho phép.

### 2.2. Thu trước không đồng nghĩa bắt buộc thu toàn bộ

Một cấu hình thu trước có thể yêu cầu toàn bộ số tiền, một khoản đặt cọc, hoặc thu theo từng mốc. Phải chỉ rõ số tiền tối thiểu, căn cứ tính và phần hàng được phép thực hiện. Đặt cọc là một khoản thanh toán theo giả định ca, không tự trở thành giảm giá.

Ví dụ đơn 600.000 yêu cầu thu trước 120.000 rồi COD 480.000 vẫn có nghĩa vụ tổng 600.000. Ghi tổng đơn thành 480.000 và tiếp tục trừ tiền cọc khi tính còn phải thu sẽ làm giảm nghĩa vụ hai lần. Nếu một loại khoản đặt trước có chính sách riêng khi hủy, cần mô tả chính sách đã được chấp thuận; không mặc nhiên giữ tiền chỉ vì đặt tên là “cọc”.

### 2.3. Trả sau không luôn là khách nợ trực tiếp nhà bán

Cần phân biệt hai mô hình nghiệp vụ khác nhau:

- **Khách nợ nhà bán theo kỳ hạn:** đơn được cho phép thực hiện trước; sau điều chỉnh và các khoản đã trả, phần còn lại là khoản phải thu từ khách theo thỏa thuận.
- **Đơn vị tài trợ trả nhà bán, khách trả đơn vị tài trợ:** phía nhà bán có thể có quyền nhận tiền hoặc đã nhận tiền theo hợp đồng tài trợ. Việc khách trả nhiều kỳ không đồng nghĩa đơn của nhà bán vẫn chưa được thanh toán.

Với mô hình thứ hai, phạm vi đơn cần lưu kết quả tài trợ, giới hạn, bằng chứng nghĩa vụ đã được đáp ứng đối với nhà bán, cùng cách truyền hủy/trả tới đúng đối tác. Không gán khoản nợ giữa khách và bên tài trợ vào số “khách còn phải trả nhà bán” nếu nhà bán không có quyền thu khoản đó.

Không mô tả quy tắc tài trợ cụ thể khi chưa biết hợp đồng. Một câu hỏi BA chính xác hơn là: “Bên nào còn nghĩa vụ với nhà bán, ở mốc nào và bằng chứng nào giải phóng điều kiện giao?”

## 3. So sánh bằng các cửa quyết định, không bằng một nhãn đầu đơn

### 3.1. Bảng so sánh có điều kiện

| Góc phân tích | Thu trước | Trả sau trực tiếp với nhà bán | Thu khi giao |
| :--- | :--- | :--- | :--- |
| Căn cứ cho phép nhận đơn | Đủ điều kiện hàng/ưu đãi và cửa tiền do chính sách chọn | Đủ điều kiện hàng/ưu đãi và quyền trả sau được duyệt | Đủ điều kiện hàng/ưu đãi và đơn đủ điều kiện COD |
| Điều kiện trước giao | Đạt ngưỡng đã thu hoặc quyền được thu nếu mô hình cho phép | Nghĩa vụ còn mở nằm trong quyền thực hiện đã duyệt | Có kế hoạch giao và số phải thu hộ được chốt |
| Bằng chứng khách đã trả | Kết quả thu thành công đã xác minh | Các khoản khách trả có liên kết đúng nghĩa vụ | Xác nhận thu hộ hợp lệ hoặc khoản thanh toán thay thế được duyệt |
| Khoản đang chờ thường gặp | Thu chưa rõ, quyền thu chưa sử dụng, hoàn đang xử lý | Còn phải thu, quá hạn, điều chỉnh chưa chốt | Chưa thu hộ, thu thiếu/thừa, đã thu nhưng chưa chuyển về |
| Hủy trước khi thu | Dừng yêu cầu/giải tỏa phần chưa thu theo khả năng nguồn | Giảm nghĩa vụ chưa thu theo quyết định | Giảm số phải thu cho phần chưa thu, xác nhận đối tác dùng phiên bản mới |
| Hủy/trả sau khi thu | Xác lập hoàn nếu đủ điều kiện và chưa hoàn | Phân biệt giảm số nợ với hoàn phần đã trả thừa | Hoàn phần khách đã trả theo quy trình; không đợi suy từ nhãn giao |

Các ô là khung câu hỏi, không phải luật duy nhất. Một nhà bán có thể nhận đơn trả trước ở trạng thái chờ tiền, nhưng chỉ chấp nhận cam kết hàng sau khi thu. Nhà bán khác có thể chấp nhận sau quyền thu và chỉ thực thu khi chuẩn bị giao. Cần chọn rõ mô hình áp dụng cho bài toán, không trộn hai mô hình trong cùng tiêu chí nghiệm thu.

### 3.2. Hai cửa phải đặc tả riêng

**Cửa chấp nhận đơn** xác định khi nào nhà bán có cam kết thương mại. **Cửa thực hiện** xác định phần nào được chuẩn bị, xuất hoặc bàn giao. Một đơn được chấp nhận trả sau chưa có nghĩa mọi lệnh xuất đều được phép vô điều kiện; vẫn có thể bị chặn bởi hàng, hạn mức được duyệt, xác minh hoặc quyết định tạm dừng.

Ngược lại, một khoản thu đủ không tự tạo quyền hàng. Nếu giữ bình cuối đã hết và được cấp hợp lệ cho khách khác, khoản thu muộn phải đi qua quyết định phục hồi bằng nguồn mới hoặc hoàn, không được lấy tiền làm lý do tước quyền của người khác.

Bản đặc tả mỗi cửa nên có dạng:

```text
Cửa: cho phép bàn giao nhóm F1
Phạm vi: O-2404-v1, các đơn vị thuộc F1
Mô hình: thu trước đủ
Điều kiện tiền: khoản thu đã xác minh và phân bổ còn hiệu lực đủ 570.000 cho F1
Điều kiện khác: hàng được cấp phát hợp lệ, bản đơn chưa bị hủy, không có quyết định chặn
Kết quả: ghi quyết định cho phép F1, không tạo thêm khoản thu
Ngoại lệ: khoản thu chưa rõ hoặc phân bổ bị tranh chấp thì giữ chờ đối chiếu
```

Cửa với COD sẽ thay điều kiện tiền bằng quyền COD và kế hoạch thu hợp lệ, chứ không giả tạo “đã thu” để vượt chặn của thiết kế chỉ hỗ trợ thu trước.

### 3.3. Sơ đồ xét cửa bàn giao theo từng mô hình

```mermaid
flowchart TD
    A["Bản đơn và phân bổ nghĩa vụ của nhóm giao"] --> B{"Mô hình thu đã được duyệt?"}
    B -->|Thu trước| C["Kiểm tra khoản thu hoặc ngưỡng tiền được chính sách cho phép"]
    B -->|Trả sau| D["Kiểm tra quyền trả sau và phạm vi còn được thực hiện"]
    B -->|COD| E["Chốt quyền COD và số thu hộ của đúng phiên nhóm giao"]
    C --> F{"Đạt điều kiện tiền của nhóm giao?"}
    D --> F
    E --> F
    F -->|Không hoặc chưa rõ| G["Giữ chờ và đối chiếu trước quyết định mới"]
    F -->|Có| H{"Quyền hàng và bản đơn còn hiệu lực?"}
    H -->|Không| G
    H -->|Có| I["Ghi quyết định cho phép bàn giao đúng phần số lượng"]
    I --> J["Theo dõi riêng giao hàng, thu từ khách và chuyển tiền đối tác"]
```

Sơ đồ có hai cửa kiểm độc lập: đủ điều kiện tiền không thay cho quyền hàng, và được phép giao không đồng nghĩa khách đã trả. Nhánh thu trước phải dùng đúng chính sách đã chọn: nếu ca yêu cầu thực thu thì chỉ có quyền thu chưa đủ; ở nhánh trả sau và COD, điều kiện cho giao là quyền đã duyệt chứ không phải một khoản thu giả. Khi món cuối đã được cấp hợp lệ cho người khác, đường giữ chờ phải dẫn đến quyết định phục hồi bằng nguồn mới hoặc dừng/hoàn, không được tự bỏ qua cửa hàng vì tiền vừa về.

## 4. Thiết kế kế hoạch thu theo dòng và nhóm giao

### 4.1. Chốt những thành phần cần có

Kế hoạch thu cần nêu rõ:

- Đối tượng chịu nghĩa vụ và người được phép thực hiện trả thay khi áp dụng.
- Tổng giá trị đã chốt, tiền tệ và đơn vị lưu số tiền.
- Các phần nghĩa vụ: tiền hàng sau phân bổ ưu đãi, phí giao, thuế/phụ phí nếu có trong ca.
- Phương thức, nguồn tiền, mốc đến hạn và điều kiện cho phép thực hiện.
- Liên kết từ lần thu dự kiến tới dòng, số lượng hoặc nhóm giao.
- Quy tắc khi giao một phần, hủy một phần, đổi phương thức hoặc thay nhóm giao.
- Cách nhận biết khoản thu thật, khoản đang xử lý và các lần gửi lại.
- Chủ thể chịu trách nhiệm thu, xác nhận thu hộ và chuyển tiền về.

Không nhất thiết phải tạo một giao dịch thu riêng cho mỗi dòng. Một khoản thu có thể đáp ứng nhiều dòng, và một dòng có thể được thanh toán bằng nhiều khoản thu. Điều cần có là cách phân bổ đủ để giải thích số còn phải thu và số phải hoàn của đúng phần.

### 4.2. Tách nhóm giao không được nhân nghĩa vụ

Đơn có ba áo và một bình, được tách thành ba kiện, không tự phát sinh ba phí giao cho khách nếu bản đơn chỉ chốt một phí. Tương tự, một khoản thanh toán trước 200.000 không được tính như 200.000 cho từng kiện.

Nếu COD chia nhóm, tổng số phải thu hộ của các nhóm phải đối chiếu với phần nghĩa vụ chưa được đáp ứng sau phân bổ thu trước. Bản nhóm cần có phiên bản; thay một áo từ F1 sang F2 phải đồng thời xác định tiền đi theo áo và bằng chứng cả hai đầu đã được cập nhật.

Ví dụ:

```text
Nghĩa vụ đơn: 750.000
Đã thu trước: 150.000
COD còn dự kiến: 600.000
F1 được phân bổ COD: 456.000
F2 được phân bổ COD: 144.000
Kiểm chứng: 150.000 + 456.000 + 144.000 = 750.000
```

Đây là một phương án có quy tắc phân bổ cụ thể. Nếu F1 chứa hai áo và phí giao, giá trị của F1 là 570.000; phân bổ thu trước 20% cho F1 là 114.000, còn 456.000. F2 chứa bình 180.000, phân bổ thu trước 36.000, còn 144.000. Không dùng phương án này đồng thời với phương án “toàn bộ cọc gán F1” mà không thay dữ liệu.

### 4.3. Đổi phương thức khi đã có việc đang chạy

Đổi từ COD sang trả trước phải có một điểm chốt. Trước khi nhận khoản trả trước mới cho cùng phần, phải biết bên giao còn được phép thu không và cách xử lý nếu họ đã thu. Chỉ ẩn nút COD trên ứng dụng không thu hồi lệnh thu đã chuyển cho đối tác.

Một luồng an toàn về nghiệp vụ gồm: đề nghị đổi → xác minh phần chưa thu và khả năng chặn COD → xác nhận phương án mới → ghi phiên kế hoạch hiệu lực → xử lý các kết quả đến trong thời gian chuyển. Nếu đã có hai khoản thu thật, đó là tiền thừa cần đối chiếu, không được xóa một giao dịch hoặc coi nó là bản tin trùng.

## 5. Mô hình số dư: tiền của khách và tiền chuyển về nhà bán là hai trục

### 5.1. Các số cơ bản dùng trong bài

Với từng nghĩa vụ đơn, đặt:

```text
N = nghĩa vụ hiện tại sau các điều chỉnh được chấp thuận
C = tổng khoản thu từ khách đã xác minh, chưa bị đảo theo bằng chứng hiệu lực
F = tổng khoản hoàn cho khách đã thành công
P = tổng khoản hoàn đang xử lý cho quyền hoàn đã được giữ hạn mức
Thu ròng từ khách = C - F
Còn phải thu theo đối chiếu = max(0, N - (C - F))
Phần thu ròng vượt nghĩa vụ = max(0, (C - F) - N)
```

Các công thức hỗ trợ đối chiếu, không tự phê duyệt thu hoặc hoàn. Trước khi tạo khoản hoàn mới phải kiểm tra quyền được duyệt, phần đã hoàn, phần đang xử lý, nguồn thu và trạng thái chưa rõ. Không lấy phần vượt nghĩa vụ rồi gửi hoàn lần nữa nếu nó đang được một lệnh khác xử lý.

Trong ca đơn giản không tranh chấp, sau trả hàng được duyệt, `N` giảm; nếu trước đó khách đã thu đủ thì có phần thu ròng vượt nghĩa vụ và cần hoàn. Nếu chưa thu, `N` giảm có thể chỉ làm giảm số còn phải thu. Phải công bố cách ghi nhận điều chỉnh và trạng thái; không cộng cả “giảm nghĩa vụ” lẫn “ghi có” như hai lần giảm độc lập.

Đối với thanh toán đang chờ, nên có chỉ tiêu **số đang xử lý có thể làm giảm dư địa thu mới**. Nó chưa được cộng vào `C`, nhưng cũng không có nghĩa được yêu cầu thu thêm toàn bộ lần nữa. Một số dư tiền mặt đúng sau cùng không chứng minh khách chưa từng bị thu hai lần.

### 5.2. Bổ sung sổ COD mà không cộng trùng

Với tiền thu hộ, cần giữ thêm:

```text
K = tổng thu hộ từ khách đã xác minh, là một phần của C
M = tiền thu hộ đã được đối tác chuyển về và đã đối chiếu
Khoản còn chờ đối tác chuyển = K - M
```

Công thức cuối chỉ dùng khi ca không có phí khấu trừ, điều chỉnh chuyển tiền, hoàn qua đối tác hay khoản đang tranh chấp. Nếu có, phải bổ sung thành phần riêng và phương trình tương ứng; không ép chênh lệch vào số khách còn nợ.

Không cộng `K + M` vào tổng khách đã trả. `M` là bước di chuyển tiếp theo của cùng nguồn tiền. Khách trả 570.000 và đối tác chuyển về 570.000 không có nghĩa đơn thu được 1.140.000.

Một mô hình hiển thị có ích gồm ba hàng độc lập:

| Trục | Nội dung cần hiển thị | Lý do |
| :--- | :--- | :--- |
| Nghĩa vụ khách | Đã trả, còn phải trả, khoản đang xác minh | Khách không bị đòi lại tiền đã thu hộ hợp lệ |
| Nghĩa vụ nhà bán với khách | Hoàn được duyệt, đang xử lý, thành công, còn phải thực hiện | Không báo đã nhận tiền khi mới duyệt hoàn |
| Đối chiếu nhà bán–đối tác | Đã thu hộ, đã chuyển, chưa chuyển, chênh lệch có căn cứ | Không dùng giao thành công thay bằng chứng tiền |

Những số liệu kế toán chi tiết, thời điểm ghi nhận doanh thu hoặc điều khoản công nợ đặc thù không được suy chỉ từ bảng này. Trong phạm vi BA của đơn, mục tiêu là không trộn ba nghĩa vụ nghiệp vụ với nhau.

## 6. Ma trận hủy, trả và số tiền cần xử lý

### 6.1. Quyết định theo bằng chứng, không theo tên phương thức

| Tình trạng của phần hàng và tiền | Hành động nghiệp vụ cần phân tích | Việc không được làm |
| :--- | :--- | :--- |
| Chưa thu, phần hàng được hủy hợp lệ | Giảm nghĩa vụ và kế hoạch thu tương ứng | Tạo khoản hoàn cho số tiền chưa thu |
| Có quyền được thu nhưng chưa thu | Giảm/dừng phần quyền chưa dùng theo khả năng nguồn; giữ bằng chứng kết quả | Báo “đã hoàn” chỉ vì quyền thu được giải tỏa |
| Đã thu, hủy/trả có quyền hoàn | Tính theo giá và phân bổ gốc, giữ hạn mức, tạo nghĩa vụ/lần thử hoàn đúng nguồn | Dùng giá hiện tại hoặc hoàn lại tổng đơn |
| Khoản thu chưa rõ | Khóa thu trùng, đối chiếu kết quả, có người chịu trách nhiệm và thời hạn xử lý | Coi timeout là thất bại chắc chắn rồi thu lại |
| COD đã giao, chưa có bằng chứng thu | Đối chiếu giao và thu riêng; giữ số tiền chưa xác minh | Tự ghi đã trả hoặc tự khẳng định khách chưa trả |
| COD đã thu, đối tác chưa chuyển | Ghi nhận khách đã trả theo bằng chứng; theo dõi đối tác; xử lý quyền hoàn độc lập theo chính sách ca | Buộc khách trả lần hai hoặc xóa quyền hoàn vì cửa hàng chưa thấy tiền về |
| Trả sau, đã trả một phần rồi có điều chỉnh | So sánh nghĩa vụ mới với thu ròng; phân biệt giảm số còn nợ với hoàn phần trả thừa | Hoàn toàn bộ giá trị hàng trả dù vẫn còn nghĩa vụ chưa thu |

### 6.2. Phí giao và ưu đãi phải theo chính sách đã chốt

Một lần trả áo không mặc nhiên được hoàn cả phí giao. Ngược lại, hủy do nhà bán không có hàng có thể có quy tắc phí khác hủy theo yêu cầu khách. Bài phân tích cần chỉ ra ai quyết định, căn cứ được lưu ở đâu và số tiền điều chỉnh gắn thành phần nào.

Nếu ưu đãi đã được phân bổ về từng đơn vị lúc nhận đơn, dùng chính kết quả đó để tính quyền trả theo chính sách ca. Không chạy lại máy tính giá hiện tại chỉ vì khoản hoàn diễn ra sau ngày khuyến mãi kết thúc. Nếu chính sách yêu cầu xét lại ưu đãi phần giữ thì phải nêu rõ điều kiện, giới hạn và cách giải thích cho khách; bài này không mặc định áp dụng việc xét lại đó.

### 6.3. Nghĩa vụ và lần thử hoàn khác nhau

Một quyền hoàn 270.000 có thể có lần thử đang chờ, thất bại cuối hoặc thành công. Khi chưa rõ kết quả, không lập thêm nghĩa vụ 270.000 với mã khác. Nếu đã xác minh thất bại cuối cùng và được phép thử lại, lần thử mới vẫn thực hiện cùng nghĩa vụ còn lại, không nhân đôi quyền lợi.

Chỉ những khoản hoàn thành công mới đi vào `F`. Phần đang xử lý `P` không giảm tiền thực đã thu, nhưng đã chiếm dư địa thực hiện của quyền hoàn và nguồn liên quan. Phải thiết kế màn hình để khách thấy “đang hoàn” khác “đã hoàn”.

## 7. Ví dụ hoàn chỉnh: O-2404 với ba kế hoạch thu độc lập

### 7.1. Dữ kiện giá, hàng và chính sách chung

Một nhà bán có hai áo cùng loại và một bình trong đơn O-2404. Các giá trị là đồng Việt Nam, số nguyên; giá đã gồm mọi yếu tố thuế của ca. Không có phụ phí tài trợ hoặc phí xử lý thu hộ. Phí đối tác nếu phát sinh là chi phí của nhà bán, không tự thêm vào nghĩa vụ khách.

| Dòng/thành phần | Số lượng | Giá trước giảm | Giảm đã phân bổ | Giá trị sau giảm |
| :--- | ---: | ---: | ---: | ---: |
| L1: áo | 2 | 600.000 | 60.000 | 540.000 |
| L2: bình | 1 | 200.000 | 20.000 | 180.000 |
| Phí giao toàn đơn | 1 | 30.000 | 0 | 30.000 |
| Tổng |  | 830.000 | 80.000 | 750.000 |

Mỗi áo thực trả 270.000. Kho dự kiến giao F1 gồm hai áo và phí giao, giá trị 570.000; F2 gồm bình, giá trị 180.000. Đây là phân bổ nghĩa vụ, không phải hai lần bán độc lập.

Diễn tiến hàng dùng để so sánh:

1. Đơn đã được chấp nhận theo điều kiện của từng nhánh.
2. F1 giao đủ hai áo.
3. Khách yêu cầu hủy bình ở F2 trước bàn giao; nhà bán chấp thuận hủy 180.000.
4. Sau đó khách trả một áo đã giao, được chấp thuận giảm nghĩa vụ/hoàn 270.000.
5. Phí giao 30.000 được giữ theo chính sách ca; ưu đãi phần áo còn lại không xét lại.

Nghĩa vụ cuối là `750.000 − 180.000 − 270.000 = 300.000`, gồm một áo 270.000 và phí 30.000. Trả áo không xóa lịch sử F1 đã giao hai áo; hồ sơ nhận trả và chất lượng kho được theo dõi riêng. Hủy bình trước xuất có thể giải phóng đúng quyền hàng chưa dùng; hoàn tiền không tự tăng tồn.

**Ba nhánh dưới đây là ba phương án độc lập của cùng dữ kiện**, không cộng tiền thu và hoàn giữa chúng.

### 7.2. Nhánh A — thu trước toàn bộ

Chính sách nhánh A: đơn được nhận vào cam kết khi hàng, ưu đãi và thu đủ 750.000 đều có bằng chứng hợp lệ. Kho chỉ được bàn giao khi điều kiện thu của phần liên quan đã được đáp ứng. Quyền thu thẻ chưa sử dụng không được tính là khoản thu.

| Mốc | Nghĩa vụ hiện tại N | Đã thu C | Hoàn thành công F | Thu ròng | Diễn giải |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Thu thành công và nhận đơn | 750.000 | 750.000 | 0 | 750.000 | Bản thu liên kết O-2404-v1 |
| F1 đã giao | 750.000 | 750.000 | 0 | 750.000 | Không thu lại 570.000 cho F1 |
| Hủy bình được chấp thuận | 570.000 | 750.000 | 0 | 750.000 | Phải xử lý hoàn 180.000, chưa báo đã hoàn |
| RF-CANCEL thành công | 570.000 | 750.000 | 180.000 | 570.000 | Không còn phần thu vượt nghĩa vụ ở mốc này |
| Trả một áo được duyệt | 300.000 | 750.000 | 180.000 | 570.000 | Phát sinh quyền hoàn 270.000 |
| RF-RETURN thành công | 300.000 | 750.000 | 450.000 | 300.000 | Kết thúc tiền nếu không còn nghĩa vụ khác |

Nếu RF-CANCEL còn chờ khi trả áo được duyệt, hai quyền khác nhau có thể được theo dõi riêng, nhưng tổng hoàn thành công cộng đang xử lý không vượt quyền và nguồn thu. Không coi 180.000 đang chờ đã biến mất rồi hoàn lại cùng phần dưới tên khác.

Nhánh ngoại lệ: CAP-1 trả về timeout. Chưa có kết quả chắc chắn thì chưa cộng 750.000 vào C, nhưng phải chặn thu độc lập lần hai trong lúc đối chiếu. Khi biết CAP-1 thành công, phát lại kết quả và tiếp tục cửa nhận đơn nếu quyền hàng còn hợp lệ. Nếu quyền hàng đã hết, xử lý theo quyết định mới; không tự phục hồi đơn bằng cách ghi đè tồn.

### 7.3. Nhánh B — khách trả sau trực tiếp cho nhà bán

Chính sách nhánh B: nhà bán đã duyệt quyền trả sau cho nghĩa vụ 750.000; được phép thực hiện đơn trong phạm vi đã duyệt. Khách thanh toán phần nghĩa vụ thực tế còn lại sau khi nhà bán xử lý hủy/trả. Đây không phải mô hình đối tác đã tài trợ trả thay nhà bán.

| Mốc | Nghĩa vụ N | Thu từ khách C | Hoàn thành công F | Còn phải thu | Kết quả đúng |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Chấp nhận trả sau | 750.000 | 0 | 0 | 750.000 | Chưa được gắn “đã thu đủ” |
| F1 giao | 750.000 | 0 | 0 | 750.000 | Giao dựa trên quyền trả sau, không trên tiền giả |
| Chấp thuận hủy bình | 570.000 | 0 | 0 | 570.000 | Giảm phải thu 180.000, không hoàn tiền |
| Chấp thuận trả một áo | 300.000 | 0 | 0 | 300.000 | Giảm tiếp 270.000, vẫn không hoàn tiền |
| Khách trả 300.000, đã xác minh | 300.000 | 300.000 | 0 | 0 | Đối chiếu hoàn tất nghĩa vụ |

Nếu khách đã trả 400.000 trước khi cả hai điều chỉnh được chốt, sau khi nghĩa vụ còn 300.000, phần vượt là 100.000, không phải toàn bộ 450.000 của hai quyết định hủy/trả. Nhà bán tạo nghĩa vụ hoàn 100.000 sau kiểm tra các điều chỉnh và tiền đã trả. Kết quả cuối: thu 400.000, hoàn 100.000, thu ròng 300.000.

Nếu yêu cầu trả mới được tiếp nhận nhưng chưa duyệt, cần hiển thị “đang xem xét” và áp dụng chính sách tạm giữ việc đòi khoản đang tranh chấp nếu có. Không âm thầm giảm phải thu ngay khi khách bấm nút trả, cũng không tiếp tục đòi không phân biệt phần đang được nhà bán xác minh. Quyết định tạm dừng nhắc nợ không phải bằng chứng đã thu hoặc đã giảm nghĩa vụ.

### 7.4. Nhánh C — thu khi giao, đối tác chuyển tiền sau

Chính sách nhánh C: COD đã được duyệt cho toàn đơn. Bằng chứng COL-F1 xác nhận đã thu 570.000 từ khách cho F1 được nhà bán chấp nhận để ghi khách đã trả; chuyển tiền về nhà bán là bước khác. Nhà bán chịu trách nhiệm thực hiện quyền hoàn của khách trong ca, không gắn quyền đó với việc đối tác đã chuyển tiền hay chưa.

| Mốc | Nghĩa vụ N | Thu hộ xác minh K | Đối tác đã chuyển M | Thu từ khách C | Việc còn mở |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Nhận đơn COD | 750.000 | 0 | 0 | 0 | F1 dự kiến 570.000, F2 dự kiến 180.000 |
| F1 giao và COL-F1 xác minh | 750.000 | 570.000 | 0 | 570.000 | Khách còn nghĩa vụ 180.000 cho F2; đối tác chờ chuyển 570.000 |
| Hủy F2 trước bàn giao | 570.000 | 570.000 | 0 | 570.000 | Giảm COD chưa thu 180.000, không hoàn 180.000 |
| Trả một áo được duyệt | 300.000 | 570.000 | 0 | 570.000 | Quyền hoàn 270.000; đối tác vẫn còn nghĩa vụ chuyển 570.000 |
| Nhà bán hoàn thành công 270.000 | 300.000 | 570.000 | 0 | 570.000 | Thu ròng khách là 300.000; đối tác vẫn chờ chuyển 570.000 |
| Đối tác chuyển và đối chiếu 570.000 | 300.000 | 570.000 | 570.000 | 570.000 | Không cộng lần chuyển này vào C; không còn số chờ chuyển của ca |

Đối chiếu luồng tiền nhà bán trong giả định không có phí: nhận chuyển 570.000 trừ đã hoàn 270.000 bằng 300.000. Trong khoảng chờ chuyển, nhà bán có thể đã chi tiền hoàn nhưng chưa nhận dòng tiền thu hộ. Đó là chênh lệch tiến độ giữa hai nghĩa vụ, không phải lý do ghi khách vẫn nợ 570.000.

Nếu đối tác đã được giao lệnh thu 180.000 cho F2, việc chấp thuận hủy cần xác nhận họ đã dùng kế hoạch mới. Nếu vẫn thu thật 180.000 sau hủy, phải ghi nhận khoản thu đó và xử lý hoàn tiền thừa theo chứng cứ. Không tuyên bố “không có gì để hoàn vì đáng lẽ F2 không được thu”. Thực tế đã thu và quyền được thu là hai câu hỏi khác nhau.

### 7.5. Bộ bằng chứng bàn giao của ca

| Phạm vi | Bằng chứng tối thiểu | Cách đối chiếu |
| :--- | :--- | :--- |
| Giá gốc | O-2404-v1, phân bổ L1/L2/phí | 540.000 + 180.000 + 30.000 = 750.000 |
| Hủy bình | Quyết định hủy L2, một đơn vị, trước bàn giao | Giảm nghĩa vụ 180.000 và xử lý đúng quyền hàng chưa xuất |
| Trả áo | Dòng nhận trả trỏ một áo của F1, quyết định tiền | Giá trị áo được duyệt 270.000, không dùng giá danh mục mới |
| Thu trước | CAP-1 và các lần hoàn liên quan | 750.000 − 180.000 − 270.000 = 300.000 |
| Trả sau | Quyền trả sau, phiên nghĩa vụ, khoản trả 300.000 | Không tạo tiền hoàn khi chưa có khoản thu |
| COD | COL-F1, phiên kế hoạch F2, REM-1, RF-RETURN | K không bị cộng lại khi M tăng; khách thu ròng 300.000 |

### 7.6. Quyết định thiết kế và cách nghiệm thu sản phẩm mẫu

Bộ bảng ở trên là đầu ra bàn giao của cùng một bộ dữ kiện: bản giá và phân bổ gốc, ba kế hoạch thu độc lập, diễn biến số dư tới nghĩa vụ cuối 300.000 và danh mục bằng chứng cho từng quyết định. Bốn lựa chọn thiết kế cần được giữ khi chuyển thành yêu cầu hệ thống:

1. **Giữ giá trị hàng khi đổi thời điểm thu:** mỗi áo vẫn có quyền điều chỉnh 270.000 theo phân bổ gốc. Nhờ vậy khách không bị tính một mức giá khác chỉ vì dùng trả sau hay COD.
2. **Tách quyền giao khỏi sự thật tiền:** nhánh trả sau và COD dùng bằng chứng quyền đã duyệt để qua cửa thực hiện, không tạo khoản thu giả nhằm vượt chặn của mô hình thu trước.
3. **Xét tiền đã thu trước khi chọn cách điều chỉnh:** nhánh A hoàn tổng 450.000; nhánh B chưa thu chỉ giảm phải thu; nhánh C hủy bình giảm COD chưa thu và chỉ hoàn áo đã thu. Cùng một mức giảm nghĩa vụ 450.000 không tạo cùng một lệnh hoàn trong cả ba nhánh.
4. **Tách sổ COD khách–nhà bán với sổ nhà bán–đối tác:** bằng chứng COL-F1 bảo vệ khách khỏi bị đòi lại 570.000; REM-1 chỉ đóng nghĩa vụ chuyển tiền, không tăng C lần nữa.

Ca biên phải bàn giao kèm theo là khoản thu đến sau khi quyền hàng hết hoặc lệnh COD cũ vẫn thu sau hủy. Không sửa lịch sử cho khớp kế hoạch: giữ khoản thu thật, chặn chiếm hàng của đơn khác và xác lập hướng xử lý tiền thừa có bằng chứng. Nghiệm thu đầu-cuối yêu cầu ba nhánh đều về N = 300.000 nhưng có lịch sử thu/hoàn riêng đúng như bảng; chạy lại bản tin thu, hủy hoặc hoàn không làm thay đổi các tổng đã chốt.

## 8. Đơn hỗn hợp: thu một phần trước, phần còn lại khi giao

Xét một nhánh **độc lập** O-2404-M, cùng tổng giá 750.000 nhưng không có lần hủy bình của ba nhánh trên. Khách trả trước 150.000, còn COD 600.000; sau giao đủ, khách chỉ trả lại một áo. Phân bổ nguồn theo tỷ lệ cố định 20% trước và 80% COD trên từng thành phần là giả định của ca.

| Thành phần | Giá trị nghĩa vụ | Thu trước đã phân bổ | COD đã phân bổ |
| :--- | ---: | ---: | ---: |
| Áo thứ nhất | 270.000 | 54.000 | 216.000 |
| Áo thứ hai | 270.000 | 54.000 | 216.000 |
| Bình | 180.000 | 36.000 | 144.000 |
| Phí giao | 30.000 | 6.000 | 24.000 |
| Tổng | 750.000 | 150.000 | 600.000 |

Sau khi cả hai nguồn đã thu thành công, quyền hoàn một áo là 270.000. Theo quy tắc phân bổ của ca, 54.000 gắn nguồn trả trước và 216.000 gắn COD. Cách thực hiện hoàn thực tế phải phù hợp khả năng từng nguồn, quyền của người nhận và chính sách được chấp thuận; không giả định mọi kênh cho cùng một API hoàn.

Nếu hoàn 54.000 qua nguồn gốc và chuyển 216.000 theo quy trình COD đã được xác minh, phải liên kết cả hai lần thực hiện vào cùng quyền hoàn 270.000. Gửi lại yêu cầu không tạo hai khoản 270.000. Kết quả cuối: tổng thu 750.000, hoàn 270.000, thu ròng 480.000, bằng áo giữ 270.000 + bình 180.000 + phí 30.000.

Nếu áo được hủy trước khi COD được thu, không áp dụng máy móc “hoàn 270.000”. Cần xét 54.000 đã thu và 216.000 chưa thu của chính áo: hoàn/điều chỉnh phần đã thu theo quyền, giảm COD chưa thu và cập nhật kế hoạch nhóm. Tổng lợi ích điều chỉnh đúng 270.000, nhưng chỉ một phần là tiền thực sự trả lại.

Điều quan trọng là giữ một phương pháp có thể kiểm chứng. Nếu nhà bán chọn phương án dùng hết cọc cho nhóm giao đầu, số hoàn theo nguồn sẽ khác; phải lưu phương án ấy từ đầu, không chọn cách có lợi tùy lúc sau khi khách trả hàng.

## 9. Trạng thái, bằng chứng và ngoại lệ cần đặc tả

### 9.1. Đừng dùng một trạng thái tiền cho mọi đối tượng

Có thể thiết kế một bản tổng hợp nhưng nó phải truy được về các chỉ tiêu, ví dụ:

```json
{
  "order_id": "O-2404",
  "order_version": 3,
  "collection_model": "COD",
  "obligation_amount": 300000,
  "customer_collected_amount": 570000,
  "customer_refunded_amount": 270000,
  "refund_processing_amount": 0,
  "customer_net_paid_amount": 300000,
  "customer_due_amount": 0,
  "cod_collected_amount": 570000,
  "cod_remitted_amount": 0,
  "cod_pending_remittance_amount": 570000,
  "currency": "VND",
  "snapshot_state": "VERIFIED_AT_RECONCILIATION_POINT"
}
```

Đây là bản chiếu nghiệp vụ minh họa ở mốc sau hoàn, trước đối tác chuyển tiền của nhánh C. Nó không phải dữ liệu để cộng vào sổ một lần nữa. Phải lưu thời điểm chụp, nguồn và phiên bản thực tế trong hệ thống; không lấy chuỗi trạng thái minh họa làm chuẩn của nhà cung cấp.

### 9.2. Ma trận ngoại lệ

| Ngoại lệ | Phải xác minh | Kết quả cần định nghĩa |
| :--- | :--- | :--- |
| Thu trước thành công nhưng nhận đơn chưa rõ | Danh tính lần mua, khoản thu, quyết định tại cửa nhận, quyền hàng | Phát lại kết quả gốc, tiếp tục có điều kiện hoặc dừng/hoàn đúng một hướng |
| Quyền thu còn nhưng giữ hàng hết | Quyền hàng và cửa phục hồi, không chỉ hạn thẻ | Không xuất dựa riêng trên quyền tiền; không chiếm hàng của đơn khác |
| Trả sau bị thu hồi quyền trước giao | Phạm vi quyết định mới và cam kết đã nhận | Chặn phần chưa được phép, có phương án xử lý cam kết và thông báo phù hợp |
| Khách báo đã chuyển khoản | Giao dịch thực tế, số tiền, người trả, tham chiếu đơn | Chờ đối chiếu hoặc ghi nhận hợp lệ; không tự cộng theo ảnh chụp |
| COD giao thành công nhưng thu chưa rõ | Chứng từ giao và chứng từ thu riêng | Trạng thái cần đối chiếu, không kết luận tiền chỉ từ giao |
| COD thu thiếu | Số đã thu thật và lý do thiếu, quyền được giảm | Ghi chênh lệch và người xử lý; không tự giảm nghĩa vụ bằng số tiền thiếu |
| COD thu thừa | Khoản thu thật, kế hoạch đúng phiên, khoản trùng có thật hay chỉ bản tin | Ghi thu thật và nghĩa vụ hoàn phần thừa khi đủ căn cứ |
| Đối tác chuyển gộp nhiều đơn | Danh sách phân bổ và các khoản điều chỉnh riêng | Không gán toàn bộ tiền chuyển cho từng đơn; giữ phần chưa phân bổ |
| Khoản hoàn đang chờ mà có hủy khác | Hai quyền hoàn, nguồn và số đã dành | Không vượt tổng quyền; không coi đang chờ là thất bại để hoàn lại |
| Hàng trả không đạt bán lại | Chính sách chấp thuận hoàn và quyết định chất lượng | Không suy tiền hoàn từ khả năng bán lại nếu chính sách ca cho khách quyền hoàn |

### 9.3. Quyền xem và thao tác

Nhân viên giao cần số phải thu của đúng kiện và phiên hiệu lực, không cần toàn bộ lịch sử nguồn thẻ hoặc thông tin tín dụng của khách. Hỗ trợ cần thấy khoản đang xác minh để không hướng dẫn khách trả lần hai. Tài chính cần đối chiếu khoản thu hộ với chuyển tiền, nhưng không được sửa số lượng hàng giao chỉ để cân số tiền.

Quyền đề nghị hoàn, phê duyệt và thực hiện có thể khác nhau. Một ghi chú “đã duyệt” không được thay kết quả giao dịch. Dữ liệu xuất cho khách hoặc đối tác cần đúng phạm vi, không chứa số thẻ đầy đủ, bí mật xác thực hoặc trường nhạy cảm không phục vụ nhiệm vụ.

## 10. Chống lặp và cạnh tranh giữa các quyết định

### 10.1. Một lần đặt không phải một lần truyền

Cùng yêu cầu mua gửi lại phải nhận diện được đơn gốc và các tác động đã thực hiện. Kiểm đếm “chỉ một đơn” chưa đủ nếu quyền hàng bị giữ hai lần, lượt mã bị trừ hai lần hoặc có hai khoản thu. Cần kiểm riêng từng sổ nghiệp vụ.

Cùng khóa và cùng nội dung trả lại kết quả đã có; cùng khóa nhưng giỏ, số tiền hoặc phương thức đã đổi phải có kết quả xung đột theo hợp đồng. Một lần mua mới thật sự có xác nhận mới và phải kiểm tra hàng, giá, ưu đãi lại, không được mượn quyền của lần mua cũ.

### 10.2. Khóa thông báo không thay khóa giao dịch

Đối tác có thể gửi hai thông báo khác mã cho cùng một khoản thu hộ. Nếu chỉ chống lặp theo mã thông báo thì vẫn cộng K hai lần. Cần nhận diện giao dịch nguồn và phạm vi đối tác/tài khoản phù hợp.

Ngược lại, hai khoản thu thực sự khác nhau cùng số tiền không được gộp chỉ vì trùng 750.000. Phải giữ cả hai bằng chứng, xác định tiền thừa hoặc khoản thanh toán cho nghĩa vụ khác, rồi xử lý đúng quyền. Không chỉnh lịch sử để số cuối trông đẹp.

### 10.3. Thu và hủy đang chạy cùng lúc

Một quyết định hủy có thể chốt trước khi kết quả thu đến. Hủy không làm biến mất khoản thu thật; kết quả thu muộn phải nối về nghĩa vụ đã giảm và tạo việc hoàn phần không còn căn cứ giữ, nếu đủ điều kiện. Một quyết định giao đã chốt có thể giới hạn hủy trước giao; khi đó phải chuyển sang nhánh sau giao theo chính sách, không đồng thời công nhận cùng một đơn vị vừa hủy trước giao vừa đã bàn giao hợp lệ.

Với COD, cạnh tranh quan trọng là “đổi kế hoạch thu sang trả trước” và “đối tác đã thu tại cửa”. Nếu chưa biết kết quả, đặt trạng thái chờ đối chiếu để không thu độc lập thêm. Khi hai bên đã thu thật, ghi hai nguồn và nghĩa vụ hoàn tiền thừa; không nói đã chống lặp chỉ vì hệ thống có một mã đơn.

### 10.4. Thứ tự phản hồi không quyết định thứ tự nghiệp vụ

Một phản hồi cũ “chờ thu” tới sau kết quả đã thu không được làm lùi tổng hợp. Tuy nhiên, thông tin đính chính có thẩm quyền về giao dịch ghi sai phải vào luồng điều chỉnh có bằng chứng, không bị bỏ chỉ vì đến muộn. Cần phân biệt bản tin cũ lặp, kết quả mới và quyết định đính chính.

## 11. Hồ sơ đầu ra để bàn giao phân tích

Một bộ đặc tả có thể chia thành năm phần gắn với cùng bản đơn:

1. **Chính sách cửa nhận và giao:** phương thức nào được hỗ trợ, điều kiện hàng, tiền, quyền trả sau/COD; ai có quyền chốt và ngoại lệ nào phải chờ.
2. **Kế hoạch thu có phiên bản:** phần nghĩa vụ, dòng/số lượng/nhóm, nguồn và mốc thu, quy tắc phân bổ, điều kiện đổi phương thức.
3. **Mô hình bằng chứng và trạng thái:** yêu cầu, lần thử, quyền thu, khoản thu, thu hộ, chuyển về, điều chỉnh và hoàn; điều kiện cộng vào từng chỉ tiêu.
4. **Ma trận hủy/trả:** tách giảm nghĩa vụ chưa thu, giải tỏa quyền chưa dùng và hoàn khoản đã thu; công thức và dữ kiện tính theo phân bổ gốc.
5. **Tiêu chí nghiệm thu và bảng đối chiếu:** kết quả từng sổ sau hành động thường, lặp, cạnh tranh, đến muộn và thiếu bằng chứng.

Mỗi quy tắc nên có phạm vi và bằng chứng đầu ra cụ thể. “Cho giao nếu thanh toán hợp lệ” là chưa đủ, vì từ “hợp lệ” có thể bị mỗi nhóm hiểu khác. Viết “F1 được bàn giao trên mô hình COD khi COD đã duyệt, quyền hàng còn hiệu lực và lệnh thu F1-v2 là 570.000; chưa ghi khách đã trả cho tới có bằng chứng thu” giúp kiểm thử được.

Màn hình khách không cần lộ mọi mã đối soát nội bộ, nhưng phải trả lời được: tổng gốc, điều chỉnh, đã trả, còn phải trả, đang hoàn và đã hoàn. Màn hình vận hành cần thêm việc bị chặn, người chịu trách nhiệm và nguồn còn chưa rõ. Không buộc khách giải thích chênh lệch nội bộ giữa nhà bán với đối tác giao.

## 12. Tiêu chí nghiệm thu theo tình huống

| Mã | Cho trước | Khi | Kết quả cần kiểm chứng |
| :--- | :--- | :--- | :--- |
| AC01 | Mô hình yêu cầu thu trước đủ, mới có yêu cầu hoặc quyền thu | Xét cửa yêu cầu thực thu | Không ghi đã thu; phần hàng chưa đạt cửa không được bàn giao |
| AC02 | CAP-1 đã thu 750.000, phản hồi bị mất | Khách gửi lại cùng lần mua | C vẫn 750.000; một đơn, một tập quyền hàng, một tác động ưu đãi |
| AC03 | Quyền hàng hết và món cuối thuộc người khác | Nhận khoản thu muộn | Không tước quyền người khác; có quyết định phục hồi mới hoặc dừng/hoàn |
| AC04 | Trả sau được duyệt, C bằng 0 | F1 được giao đúng phạm vi | Có bằng chứng quyền trả sau; không tạo khoản thu giả |
| AC05 | Trả sau chưa thu, bình hủy 180.000 | Chấp thuận hủy | N giảm 180.000; không tạo tiền hoàn 180.000 |
| AC06 | Trả sau đã thu 400.000, nghĩa vụ sau hủy/trả 300.000 | Chốt đối chiếu | Quyền hoàn phần thừa 100.000, không hoàn 450.000 |
| AC07 | COD F1 có bằng chứng thu 570.000, chưa chuyển về | Mở trang khách | Khách không bị đòi lại 570.000; đối tác còn chờ chuyển được trình bày riêng |
| AC08 | K bằng 570.000, M bằng 0 | Đối tác chuyển 570.000 | M tăng; C không tăng lần hai, K không đổi |
| AC09 | Đã giao nhưng chưa có bằng chứng thu | Tổng hợp trạng thái | Giao và thu thể hiện riêng; không tự suy đã thu đủ |
| AC10 | F2 COD chưa thu, hủy bình được duyệt | Áp dụng kế hoạch mới | Giảm số phải thu 180.000 và xác nhận đầu nhận; không hoàn tiền chưa thu |
| AC11 | Sau hủy F2, đối tác vẫn thu thật 180.000 | Đối chiếu chứng từ mới | Ghi khoản thu thật và xử lý phần thừa; không xóa nó vì thu sai kế hoạch |
| AC12 | Nhánh A trả một áo đủ điều kiện | Tính quyền hoàn | Dùng 270.000 theo phân bổ gốc; phí không hoàn theo ca; không dùng giá mới |
| AC13 | Nhánh hỗn hợp cọc 150.000 + COD 600.000 đã thu | Trả một áo | Quyền 270.000 phân nguồn 54.000/216.000 theo giả định ca; không hoàn hai lần |
| AC14 | Một khoản hoàn đang chờ | Nhận yêu cầu gửi lại hoặc thông báo lặp | Không tạo nghĩa vụ trùng; chưa báo thành công nếu chưa có bằng chứng |
| AC15 | Đề nghị đổi COD sang thu trước đang chờ | Kết quả thu hộ đến | Không thu độc lập thêm khi chưa rõ; nếu hai khoản thu thật thì giữ cả hai và xử lý tiền thừa |
| AC16 | Hàng trả về nhưng chưa kiểm tra chất lượng | Kho hoặc tiền được cập nhật | Quyết định chất lượng và quyền hoàn tách riêng; không tự tăng khả dụng hay mở lại quyền giữ cũ |

Nghiệm thu nên kiểm cả trạng thái trung gian. Ví dụ lúc đang hoàn 270.000, thu ròng thực tế chưa giảm nhưng dư địa hoàn đã được dành. Nếu chỉ xem mốc cuối bằng 300.000, có thể bỏ lọt một lần hoàn trùng đã phải thu hồi thủ công.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong đơn hàng | Cách chỉnh lại |
| :--- | :--- | :--- |
| Đánh dấu đã trả khi tạo trang thanh toán | Xuất hàng khi chưa có tiền theo cửa thu trước | Phân biệt yêu cầu, quyền thu và khoản thu đã xác minh |
| Dùng một cửa đã thu đủ cho cả COD và trả sau | Nhân viên nhập tiền giả để giao được | Đặc tả cửa theo mô hình và bằng chứng được phép |
| Trừ tiền cọc vào giá như giảm giá | Nghĩa vụ và khoản hoàn thấp sai hoặc bị trừ hai lần | Giữ giá đã chốt, ghi cọc như nguồn đáp ứng nghĩa vụ |
| Coi đối tác chưa chuyển COD là khách chưa trả | Khách bị đòi tiền lần hai | Theo dõi C/K và M trên hai trục liên kết |
| Cộng tiền chuyển COD vào khoản khách đã thu | Tổng tiền gấp đôi | Chuyển về là bước đối chiếu cùng nguồn, không phải khoản khách trả mới |
| Hoàn toàn bộ giá trị trả ở đơn trả sau chưa thu | Trả tiền cho khoản chưa từng nhận | So nghĩa vụ mới với tiền thu ròng và khoản đang hoàn |
| Một dòng tách hai kiện thì thu lại toàn dòng ở cả hai | Thu quá tiền đơn | Phân bổ nghĩa vụ và nguồn tiền tới đúng phần số lượng, tổng bảo toàn |
| Hủy kế hoạch COD nhưng không xác nhận bên giao đã đổi | Vẫn thu theo số cũ | Phiên kế hoạch, bằng chứng truyền/tiếp nhận và nhánh tiền thu sai |
| Timeout thì coi thất bại rồi thu lại bằng mã mới | Hai khoản thu thật cho cùng nghĩa vụ | Trạng thái chưa rõ, nhận diện lần mua/giao dịch và đối chiếu trước hành động mới |
| Hai khoản cùng số tiền được gộp là thông báo lặp | Che mất tiền thừa phải xử lý | Phân biệt định danh giao dịch thật với mã thông báo |
| Hoàn tiền đồng nghĩa nhập hàng bán lại | Hàng chưa về hoặc hỏng xuất hiện như khả dụng | Tách quyền tiền, nhận trả, kiểm tra và nhập bán |
| Tính hoàn theo giá hôm nay hoặc điều kiện mã hiện tại | Khách mất hoặc được tăng sai quyền lợi | Lưu giá và phân bổ lúc chốt, cùng chính sách điều chỉnh áp dụng |

Khi sửa một bảng dữ liệu sai, không chỉ sửa tổng tiền cuối. Cần chỉ ra sai ở căn cứ, liên kết, trạng thái hay lần áp dụng để viết thêm ca nghiệm thu đúng nguyên nhân.

## Bài thực hành

Bốn bài dưới đây độc lập với O-2404 và với nhau. Không mang khoản thu, khoản hoàn hoặc số tồn của bài trước sang bài sau.

### Bài 1 — Cơ bản: giải tỏa quyền chưa thu hay hoàn khoản đã thu?

Đơn A có nghĩa vụ 600.000. Một quyền thu thẻ cho phép tối đa 600.000; đã thu thành công 420.000. Phần hàng chưa giao trị giá 180.000 được hủy hợp lệ; nghĩa vụ còn 420.000. Nguồn thanh toán hỗ trợ giải tỏa phần quyền chưa dùng, và không có khoản thu/hoàn khác đang xử lý.

Yêu cầu: lập bảng quyền thu, đã thu, nghĩa vụ và phần cần xử lý. Có phải hoàn 180.000 không? Viết một tiêu chí kiểm chứng khi kết quả giải tỏa được gửi lại.

<details>
<summary>Tự đối chiếu bài 1</summary>

Nghĩa vụ mới là 420.000; đã thu 420.000; phần quyền chưa dùng là 180.000. Cần dừng/giải tỏa phần quyền chưa dùng theo khả năng nguồn, không tạo hoàn 180.000 vì nó chưa được thu.

| Chỉ tiêu | Trước hủy | Sau quyết định và xử lý |
| :--- | ---: | ---: |
| Nghĩa vụ | 600.000 | 420.000 |
| Thu thành công | 420.000 | 420.000 |
| Quyền còn chưa dùng được tiếp tục thu | 180.000 | 0 sau giải tỏa được xác minh |
| Hoàn thành công | 0 | 0 |
| Khách còn phải trả | 180.000 | 0 |

Cho trước lần giải tỏa của cùng phần quyền đã thành công, khi nhận lại kết quả đó, thì tổng thu vẫn 420.000, tổng hoàn vẫn 0 và không tạo thêm thao tác tài chính. Trạng thái đang chờ giải tỏa phải được giữ nếu chưa có kết quả cuối; không chỉ sửa nhãn thành thành công.

</details>

### Bài 2 — Áp dụng: trả sau nhưng đã trả một phần

Đơn B được duyệt trả sau với nghĩa vụ gốc 900.000, trong đó có phí giao không hoàn theo ca. Khách đã trả thành công 250.000. Một yêu cầu trả hàng có giá trị điều chỉnh nghĩa vụ 300.000 được chấp thuận; không có khoản hoàn trước đó hoặc đang chờ. Không có thay đổi phí và ưu đãi khác.

Yêu cầu: tính nghĩa vụ mới, thu ròng và số còn phải thu. Nhân viên định chuyển trả 300.000 cho khách vì “đã duyệt trả hàng”; giải thích sai ở đâu và nêu dữ liệu cần giữ.

<details>
<summary>Tự đối chiếu bài 2</summary>

Nghĩa vụ mới bằng 900.000 − 300.000 = 600.000. Thu ròng vẫn là 250.000 vì chưa có khoản hoàn. Còn phải thu từ khách 600.000 − 250.000 = 350.000.

Không tạo hoàn 300.000 trong ca này: quyết định trả làm giảm nghĩa vụ chưa được thanh toán đủ, chứ không chứng minh nhà bán đang giữ thừa 300.000. Nếu thực hiện hoàn 300.000 còn tạo khoản chi lớn hơn toàn bộ số đã thu của đơn.

Cần giữ bản đơn gốc, quyết định trả gắn dòng/số lượng và căn cứ 300.000, phiên nghĩa vụ mới 600.000, giao dịch thu 250.000 và cách phân bổ. Tiêu chí nghiệm thu phải xác nhận số giảm được áp dụng đúng một lần, số còn phải thu là 350.000 và không có giao dịch hoàn giả.

</details>

### Bài 3 — Đối chiếu: COD đã thu một phần, mới chuyển về một phần

Đơn C có nghĩa vụ 420.000, chia hai lần giao. Bằng chứng thu hộ đã xác minh cho lần giao đầu là 300.000; lần giao sau chưa thu 120.000. Đối tác đã chuyển về nhà bán 100.000 trong số 300.000 đã thu. Ca không có phí khấu trừ, điều chỉnh hoặc hoàn.

Yêu cầu: tính khách đã trả, khách còn phải trả và đối tác còn chờ chuyển. Vì sao phép cộng 300.000 + 100.000 để ghi khách trả 400.000 sai? Nếu có thêm thông báo khác mã cho cùng khoản thu hộ 300.000 thì những số nào phải giữ nguyên?

<details>
<summary>Tự đối chiếu bài 3</summary>

Khách đã trả 300.000; còn phải trả 120.000. Đối tác đã thu 300.000 và chuyển 100.000, nên còn chờ chuyển 200.000 trong giả định ca. Số 100.000 là chuyển tiếp của một phần tiền đã được ghi khách trả, không phải khách trả thêm.

Kết quả hai sổ là:

```text
N = 420.000; C = K = 300.000; F = 0
Khách còn phải trả = 120.000
M = 100.000; K - M = 200.000 chờ đối tác chuyển
```

Thông báo mới cho cùng giao dịch thu hộ không tăng C hoặc K, không tạo một lần giao mới và không tăng M. Việc chống lặp cần dựa cả giao dịch nguồn trong phạm vi đối tác, không chỉ mã thông báo. Chỉ một lần chuyển tiền thật mới có thể làm M tăng sau đối chiếu.

</details>

### Bài 4 — Tổng hợp ngoại lệ: hai nguồn tiền, một lần trả và phản hồi hoàn bị mất

Đơn D có ba sản phẩm cùng giá thực trả 190.000 mỗi sản phẩm và phí giao 30.000, tổng 600.000. Khách trả trước 120.000 và COD 480.000; cả hai khoản đã được xác minh. Chính sách ca cố định tỷ lệ phân bổ nguồn 20%/80% trên mỗi thành phần, không hoàn phí giao và không xét lại ưu đãi. Khách được duyệt trả một sản phẩm, giá trị quyền hoàn 190.000. Đối tác COD chưa chuyển tiền về nhà bán. Lần thực hiện hoàn phần COD mất phản hồi.

Yêu cầu: tính hoàn theo nguồn và thu ròng cuối nếu hoàn đủ. Lập cách hiển thị tại lúc hoàn COD chưa rõ. Viết ba tiêu chí nghiệm thu cho gửi lại hoàn, tiền COD chuyển về muộn và hàng trả chưa kiểm tra.

<details>
<summary>Tự đối chiếu bài 4</summary>

Mỗi sản phẩm có 38.000 từ nguồn trước và 152.000 từ COD; phí có 6.000/24.000. Quyền hoàn sản phẩm là 190.000, chia 38.000 và 152.000 theo giả định. Phí 30.000 không hoàn. Sau khi cả hai phần hoàn thành công, thu ròng là 600.000 − 190.000 = 410.000, bằng hai sản phẩm 380.000 cộng phí 30.000.

Nếu phần 38.000 đã thành công nhưng phần 152.000 chưa rõ, tổng hoàn thành công mới là 38.000; thu ròng thực tế đang ghi 562.000. Phần 152.000 phải thể hiện đang xử lý/chờ xác minh và giữ hạn mức tương ứng, không hiển thị đã hoàn đủ 190.000. Nghĩa vụ sau trả là 410.000, nhưng chênh lệch đang được lần hoàn này xử lý không tạo quyền gửi thêm một lệnh độc lập. Đối tác vẫn có số phải chuyển 480.000 nếu chưa có điều chỉnh khác của hợp đồng; việc hoàn do nhà bán thực hiện trong giả định không tự giảm số đó.

Ba tiêu chí mẫu:

- Cho trước phần hoàn COD 152.000 chưa rõ, khi khách hoặc nhân viên gửi lại cùng yêu cầu, thì trả về hồ sơ gốc, không tạo nghĩa vụ hay lần thu/hoàn độc lập có thể gây trả hai lần; tiếp tục đối chiếu giao dịch nguồn.
- Cho trước COD đã thu 480.000 từ khách, khi đối tác chuyển về muộn 480.000, thì cập nhật sổ chuyển tiền về, không tăng số khách đã trả từ 600.000 lên 1.080.000 và không đổi quyền hoàn của sản phẩm.
- Cho trước hàng trả đã nhận nhưng chưa kiểm tra, khi cập nhật tiền hoàn theo quyền được duyệt của ca, thì lịch sử giao giữ nguyên và tồn khả dụng không tự tăng; quyết định nhập bán lại cần chứng từ chất lượng riêng.

Nếu nguồn hoàn không hỗ trợ cách chia được chọn, phải đưa ra phương án được phép và xác nhận theo quy trình trước khi thực hiện. Không tự chuyển tiền sang một người hoặc tài khoản khác chỉ vì ghi chú yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Đơn đã thu đủ nhưng quyền giữ món cuối đã hết và món đó thuộc một đơn khác. Có thể cho xuất chỉ dựa vào bằng chứng thu không? Vì sao?
2. Vì sao quyền thu thẻ chưa dùng và khoản thu thành công không được cộng chung vào chỉ tiêu khách đã trả?
3. Đối tác tài trợ đã đáp ứng nghĩa vụ với nhà bán nhưng khách vẫn còn kỳ trả góp cho đối tác. Có nên trình bày kỳ đó như khoản khách còn nợ nhà bán không?
4. Khi bằng chứng thu COD hợp lệ đã được xác minh, việc nhà bán chưa nhận tiền chuyển về có làm mất quyền hoàn đã duyệt của khách trong ca O-2404 không?
5. Khách đề nghị đổi COD sang trả trước. Ẩn lựa chọn COD trên màn hình đã đủ để được thu trước cho cùng phần hàng chưa?
6. Phản hồi cũ “chờ thu” đến sau kết quả thu thành công khác gì một chứng từ đính chính có thẩm quyền nói giao dịch trước đó đã được ghi sai?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Cửa tiền và cửa hàng độc lập; thu đủ không tạo lại quyền giữ đã hết hoặc cho phép lấy quyền của khách khác. Phải có quyết định phục hồi bằng nguồn mới đủ điều kiện, hoặc dừng và xử lý hoàn theo bằng chứng thu thật.
2. **Quyền thu chỉ xác định phần có thể đề nghị thu, còn khoản thu thành công là sự thật tiền đã được xác minh.** Cộng cả hai sẽ ghi khách đã trả nhiều hơn thực tế, có thể cho giao sai cửa hoặc tạo hoàn cho khoản chưa từng thu.
3. **Không, nếu nhà bán không có quyền thu kỳ đó.** Cần xác định bên còn nghĩa vụ với nhà bán theo hợp đồng tài trợ; khoản nợ khách–đối tác không tự trở thành khoản phải thu khách–nhà bán chỉ vì cùng một đơn mua hàng.
4. **Không theo chính sách của ca.** Nhà bán đã chấp nhận chứng từ thu hộ để ghi khách đã trả và chịu trách nhiệm thực hiện quyền hoàn; tiền đối tác chưa chuyển là nghĩa vụ đối chiếu riêng. Không kéo khoản chờ đối tác chuyển trở lại thành nợ khách.
5. **Chưa đủ.** Lệnh thu COD đã gửi đi có thể vẫn còn hiệu lực ở bên giao; cần xác minh phần chưa thu, khả năng chặn lệnh cũ và phiên kế hoạch mới. Trong lúc chưa rõ phải chặn thu độc lập thêm; nếu có hai khoản thu thật thì giữ cả hai và xử lý phần thừa, không xóa một khoản như bản tin lặp.
6. **Bản tin cũ lặp không được làm lùi trạng thái đã xác minh, còn đính chính hợp lệ phải đi qua luồng điều chỉnh có bằng chứng.** Chỉ dùng quy tắc “bỏ mọi thứ đến muộn” sẽ che mất sai lệch thật; dùng thứ tự đến thay thứ tự nghiệp vụ lại có thể biến một khoản đã thu thành chưa thu.

</details>

## Checklist nghiệm thu

- [ ] Bản đơn và từng đơn vị hàng lưu được giá, ưu đãi đã phân bổ, phí và chính sách hủy/trả dùng để giải thích nghĩa vụ gốc.
- [ ] Mỗi mô hình thu nêu rõ bên chịu nghĩa vụ với nhà bán; kỳ trả cho đơn vị tài trợ không bị cộng thành nợ khách với nhà bán khi không có quyền thu.
- [ ] Cửa nhận đơn và cửa bàn giao từng nhóm có điều kiện, phạm vi số lượng và bằng chứng riêng; COD/trả sau không cần tạo khoản thu giả để giao.
- [ ] Cửa quyền hàng được kiểm độc lập với cửa tiền; khoản thu muộn không chiếm món cuối đã thuộc hợp lệ cho đơn khác.
- [ ] Tổng phân bổ thu trước, COD và nguồn khác khớp nghĩa vụ; tách nhóm giao hoặc chuyển dòng giữa nhóm không nhân phí, cọc hay số phải thu.
- [ ] C, F và khoản hoàn đang xử lý được đối chiếu theo giao dịch nguồn; yêu cầu, quyền thu, hoàn được duyệt và hoàn thành công không bị đánh đồng.
- [ ] Số COD khách đã trả và tiền đối tác đã chuyển có sổ riêng; một lần chuyển tiền không tăng C hoặc K lần nữa.
- [ ] Hủy/trả một phần phân biệt giảm chưa thu, giải tỏa quyền chưa dùng và hoàn đã thu; dùng giá phân bổ gốc và chính sách phí đúng ca.
- [ ] Kế hoạch đổi COD sang trả trước có phiên bản, xác nhận đầu nhận và nhánh đối chiếu kết quả đến trong lúc chuyển; không chỉ đổi nhãn trên màn hình.
- [ ] Gửi lại cùng lần mua hoặc cùng giao dịch nguồn không nhân đơn, giữ hàng, lượt ưu đãi, khoản thu hoặc quyền hoàn; hai khoản thu thật vẫn được giữ riêng.
- [ ] Ca timeout, hoàn chưa rõ và thông báo đến muộn có trạng thái chờ, người xử lý và giới hạn hành động; kiểm thử cả mốc trung gian, không chỉ số dư cuối.
- [ ] Màn hình khách tách đã trả, còn phải trả, đang hoàn và đã hoàn; quyền tiền không tự nhập hàng bán lại, và vai trò thao tác chỉ thấy dữ liệu cần thiết.

## Ghi nhớ

Kết quả cần mang ra khỏi bài là một mô hình đơn có thể giải thích **đã hứa gì, đã thu gì, còn thu ai, cần giảm hay hoàn bao nhiêu và bằng chứng nào cho phép giao**. Thu trước, trả sau và thu khi giao chỉ trở thành thiết kế rõ ràng khi các câu trả lời đó vẫn đúng sau giao từng phần, hủy/trả, mất phản hồi và thông báo đến muộn.

## Tài liệu tham khảo

Các tài liệu sau giúp đối chiếu khái niệm và hành vi cụ thể của nền tảng; không thay thế hợp đồng với nhà bán, đơn vị thu hộ hoặc bên tài trợ. Các tỷ lệ phân bổ, điều kiện giao và quyền hoàn trong O-2404 vẫn là giả định đã công bố của bài, không phải quy tắc mặc định của các nhà cung cấp này.

1. [Stripe Docs — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method)  
   Tra cứu sự tách biệt giữa authorization và capture, thời hạn quyền thu và giới hạn theo phương thức; dùng để kiểm tra vì sao quyền được thu chưa phải khoản thực thu.
2. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds)  
   Tra cứu hủy khoản chưa hoàn tất, hoàn toàn phần/một phần sau khi thu, giới hạn tổng hoàn và trạng thái hoàn đang xử lý; dùng để tách quyền hoàn khỏi lần thực hiện hoàn.
3. [Shopify Help Center — Manual payment methods](https://help.shopify.com/en/manual/payments/manual-payments)  
   Tra cứu COD, chuyển khoản và cách ghi nhận thanh toán thủ công sau khi nhận tiền; dùng để phân biệt chọn phương thức với bằng chứng đã trả.
4. [Shopify Help Center — Managing orders with deferred payments](https://help.shopify.com/en/manual/fulfillment/managing-orders/payments/deferred-payments)  
   Tra cứu điều khoản đến hạn, số dư còn mở và yêu cầu thanh toán theo lần thực hiện; dùng để đặt câu hỏi về trả sau và phân bổ kế hoạch thu khi giao nhiều phần.
