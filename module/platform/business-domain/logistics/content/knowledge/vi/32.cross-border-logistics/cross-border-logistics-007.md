# Xác định bên nộp thuế, phí và khoản ứng hộ theo thỏa thuận

> **Trọng tâm bài học:** Chuyển thỏa thuận đã xác nhận thành từng dòng nghĩa vụ, nguồn tiền nộp hộ và kế hoạch thu hồi gắn đúng vận đơn, kiện và lần giao. **Nguyên tắc cốt lõi:** Tách người có nghĩa vụ trên hồ sơ, người nộp, người chịu chi phí và người ứng tiền; chỉ chuyển trạng thái tiền khi có bằng chứng tương ứng, không suy từ quét mã hoặc giao thành công.

## Mục tiêu học tập

- Phân biệt bốn vai trò liên quan đến một khoản thuế, phí hoặc khoản ứng hộ trên hồ sơ logistics.
- Lập ma trận trách nhiệm ghi rõ đối tượng tính, bên chịu, nguồn tiền, mức duyệt và thời điểm thu hồi theo thỏa thuận.
- Tính số phải thu từng thành phần tại một lần giao, số đã nộp hộ và số chưa thu hồi khi một đơn có nhiều kiện.
- Thiết kế quy tắc trạng thái và dấu vết bằng chứng cho giao một phần, quét trùng, bản tin sai thứ tự và mất kết nối.
- Viết tiêu chí nghiệm thu phát hiện khoản chưa duyệt, cấn trừ sai COD và chênh lệch bàn giao tiền mà không sửa mất lịch sử.


Trong một luồng logistics xuyên biên giới, câu “người nhận trả phí” chưa đủ để vận hành. Kho cần biết có được xuất kiện hay không; bộ phận xử lý chứng từ cần biết ai thực hiện việc nộp; tài chính cần biết tiền đang dùng là tiền khách nộp trước hay tiền doanh nghiệp ứng; nhân viên giao nhận cần biết phải thu bao nhiêu và khoản nào không phải COD.

Bài học tập trung vào cách chuyển thỏa thuận đã được xác nhận thành nghĩa vụ, luồng tiền, điều kiện bàn giao và bằng chứng có thể đối soát. Hàng hóa trong các ví dụ là hàng thông thường, trơ, không nguy hiểm. Toàn bộ số tiền, chứng từ và chính sách là dữ liệu giả định cho bài tập, không phải biểu thuế, mức phí thực tế hay tư vấn pháp lý. Bài học không xác định nghĩa vụ thuế theo pháp luật và không hướng dẫn né tránh nghĩa vụ. Những căn cứ thuộc cơ quan có thẩm quyền phải được bộ phận phụ trách cung cấp, kiểm tra và lưu riêng.

## 1. Tách bốn vai trò trước khi thiết kế quy tắc thu tiền

Đối với mỗi khoản phải trả, cần tách rõ:

| Vai trò | Câu hỏi nghiệp vụ | Ví dụ trong vận hành |
|---|---|---|
| Chủ thể có nghĩa vụ theo chứng từ/căn cứ áp dụng | Nghĩa vụ này được ghi nhận cho chủ thể nào trên hồ sơ đã được kiểm tra? | Chủ thể được xác định trong bộ chứng từ của lô hàng |
| Bên thực hiện nộp | Ai chuyển tiền cho đơn vị thu và nhận xác nhận nộp? | Doanh nghiệp logistics nộp thay theo phạm vi được chấp thuận |
| Bên chịu chi phí cuối cùng theo thỏa thuận | Sau đối soát, ai chịu khoản chi trong quan hệ giữa các bên? | Người bán chịu phí xử lý, người nhận chịu khoản khác |
| Bên cấp tiền trước hoặc ứng tiền | Nguồn tiền để thực hiện lần nộp đến từ đâu? | Khách nộp trước một phần, doanh nghiệp bù phần còn thiếu |

Một bên có thể giữ nhiều vai trò, nhưng hệ thống không được gộp chúng thành một trường `payer` duy nhất. Đặc biệt, thỏa thuận phân chia chi phí không tự thay đổi chủ thể có nghĩa vụ được xác định trên hồ sơ hoặc căn cứ áp dụng.

**Nộp hộ khác ứng hộ:** doanh nghiệp có thể nộp 600.000 đồng thay khách nhưng đã nhận 200.000 đồng trước đó. Tổng đã nộp hộ là 600.000 đồng; phần tiền doanh nghiệp phải tự tài trợ ngay sau lần nộp chỉ là 400.000 đồng, nếu toàn bộ tiền nhận trước được phép dùng cho những khoản này. Gọi toàn bộ 600.000 đồng là “tiền ứng” sẽ làm sai báo cáo vốn đang bị chiếm dụng.

**Ứng hộ khác khoản phải thu:** một khoản thực chi chưa được duyệt hoặc chưa xác định người chịu không đương nhiên trở thành khoản phải thu hợp lệ. Cần giữ ngoại lệ để xử lý thay vì tự gán cho người nhận.

## 2. Gắn nghĩa vụ vào đúng đối tượng logistics

Bốn đối tượng phải giữ riêng trong phân tích:

- **Đơn hàng:** cam kết mua bán và số tiền hàng cần thu; không phải bằng chứng rằng mọi khoản logistics đã được thanh toán.
- **Kiện hàng:** đơn vị vật lý được quét, lưu kho, bàn giao và giao nhận. Một đơn có thể tách thành nhiều kiện.
- **Vận đơn:** hồ sơ vận chuyển trong mô hình của doanh nghiệp. Quan hệ giữa đơn, kiện và vận đơn phải được mô tả rõ theo dịch vụ, không mặc định luôn là một-một.
- **Lần giao:** một nỗ lực giao tại một thời điểm, có người thực hiện, kết quả, bằng chứng và số tiền thực thu. Giao lại không tạo thêm nghĩa vụ thuế hoặc phí nếu không có căn cứ phát sinh riêng.

Khoản tính theo vận đơn phải có khóa nghĩa vụ ở cấp vận đơn. Khi vận đơn chứa hai kiện, việc cả hai kiện cùng được quét không được nhân đôi khoản này. Khoản lưu kho riêng của một kiện phải gắn với kiện đó; không tự chia đều cho cả đơn.

Cần phân biệt hai mục đích của việc phân bổ:

1. **Phân bổ chi phí** để biết kiện, khách hoặc tuyến nào chịu bao nhiêu.
2. **Phân bổ thu hồi** để biết lần giao nào được phép thu lại bao nhiêu.

Hai phân bổ có thể giống nhau nhưng không bắt buộc. Một khoản thuộc toàn bộ vận đơn có thể được thỏa thuận thu hết ở lần giao đầu, trong khi báo cáo chi phí vẫn chia cho các kiện. Quy tắc này phải được chốt trước và hiển thị cho người thu, không để thiết bị giao nhận tự suy ra từ tỷ lệ số kiện đã giao.

## 3. Lập ma trận trách nhiệm theo từng loại khoản

Không chỉ lưu nhãn chung như “đầu gửi trả” hoặc “đầu nhận trả”. Với mỗi loại khoản, BA logistics cần xác định ít nhất các nội dung sau:

| Nội dung phải chốt | Cần diễn đạt thành quy tắc cụ thể |
|---|---|
| Căn cứ phát sinh | Chứng từ nào, dịch vụ nào, sự kiện nào làm phát sinh khoản? |
| Phạm vi tính | Theo vận đơn, kiện, thời gian lưu kho hay lần xử lý thực tế? |
| Người chịu cuối cùng | Bên nào đã đồng ý, cho toàn bộ hay một phần khoản? |
| Người thực hiện nộp | Ai thao tác, ai kiểm tra kết quả nộp? |
| Nguồn tiền | Tiền khách nộp trước, hạn mức ứng được duyệt hay nguồn khác đã xác nhận? |
| Mức duyệt và xử lý vượt mức | Ai duyệt; vượt ngưỡng thì dừng bước nào, chuyển ai xử lý? |
| Thời điểm thu hồi | Trước xử lý, trước xuất kho, tại lần giao hay theo kỳ đối soát? |
| Bằng chứng hoàn tất | Chứng từ nộp, biên nhận thu, giao dịch ngân hàng hoặc xác nhận đối soát nào? |
| Không giao, giao một phần, hoàn hàng | Nghĩa vụ còn lại được xử lý thế nào; ai có quyền quyết định điều chỉnh? |
| Sai hoặc thừa tiền | Hoàn cho ai, từ nguồn nào, cần chứng cứ và duyệt nào? |

Nếu có điều kiện giao hàng hoặc điều khoản thương mại trong hợp đồng, lưu đúng nội dung, phiên bản và phạm vi mà bộ phận phụ trách đã xác nhận. Không suy ra toàn bộ trách nhiệm thuế, phí chỉ từ một mã viết tắt hoặc một lựa chọn mặc định trên màn hình tạo đơn.

### Ví dụ ma trận đã xác nhận

| Mã khoản | Nội dung giả định | Đối tượng | Bên chịu theo thỏa thuận | Cách nộp và thu hồi |
|---|---|---|---|---|
| F01 | Khoản thuế ghi trên chứng từ bài tập: 480.000 đồng | Vận đơn VD-XB017 | Người nhận | Logistics nộp hộ; nhận trước 200.000 đồng và thu hồi phần còn lại theo từng kiện |
| F02 | Phí xử lý hồ sơ: 120.000 đồng | Vận đơn VD-XB017 | Người bán | Logistics thanh toán hộ; người bán hoàn trả qua chuyển khoản |
| F03 | Phí lưu kho phát sinh đề nghị: 80.000 đồng | Kiện K02 | Chưa được xác nhận | Chờ chốt người chịu và duyệt; chưa đưa vào yêu cầu thu |

Trong F01, chủ thể được ghi trên hồ sơ và bên thực hiện nộp phải được lưu riêng dù bảng trên tập trung vào phân chia chi phí. F03 là đề nghị chưa được duyệt, không phải khoản phải thu người nhận.

## 4. Từ thỏa thuận đến luồng vận hành

Một luồng kiểm soát phù hợp có thể gồm:

```mermaid
flowchart TD
    A["Nhận hồ sơ và thỏa thuận có phiên bản"] --> B["Xác định khoản và phạm vi tính"]
    B --> C{"Đủ bên chịu, bên nộp, nguồn tiền và mức duyệt?"}
    C -->|Chưa đủ| D["Chờ làm rõ và bổ sung bằng chứng"]
    D --> C
    C -->|Đủ| E["Phê duyệt khoản và phương án tiền"]
    E --> F["Nộp hoặc thanh toán cho bên thu"]
    F --> G{"Có xác nhận nộp hợp lệ?"}
    G -->|Chưa có| H["Chờ xác minh kết quả nộp"]
    H --> G
    G -->|Có| I["Lập kế hoạch thu hồi theo kiện hoặc kỳ"]
    I --> J["Thu theo từng thành phần tại lần giao"]
    J --> K["Bàn giao tiền và đối soát"]
    K --> L{"Tiền và bảng kê khớp?"}
    L -->|Có| M["Khép khoản đã khớp hoặc ghi số dư còn lại"]
    L -->|Không| N["Mở ngoại lệ chênh lệch để xác minh"]
    N --> O["Điều chỉnh hoặc hoàn trả có căn cứ và thẩm quyền"]
    O --> K
```

Sơ đồ biểu diễn luồng kiểm soát tiền, không phải trình tự bắt buộc cho mọi dịch vụ. Nhánh giao trước, thu hồi sau chỉ được dùng khi phương án đã được xác nhận; việc chuyển kiện vẫn kiểm tra trục hồ sơ và điểm chặn riêng.

Các trạng thái cần tách thành những trục độc lập:

| Trục trạng thái | Ví dụ giá trị | Không được suy ra từ |
|---|---|---|
| Vận hành kiện | Đang kho, đang giao, đã giao, hoàn về | Tình trạng thu đủ phí |
| Hồ sơ xử lý xuyên biên giới | Chờ bổ sung, chờ xác nhận, đủ điều kiện cho bước tiếp theo theo hồ sơ | Một ảnh chụp chuyển tiền đơn lẻ |
| Phê duyệt khoản | Dự kiến, chờ duyệt, đã duyệt, tranh chấp, điều chỉnh | Việc người giao đã nhìn thấy khoản trên thiết bị |
| Nộp cho bên thu | Chưa nộp, đã gửi lệnh, chờ xác nhận, đã xác nhận, không thành công | Trạng thái “đã duyệt” |
| Thu hồi từ bên chịu | Chưa đến hạn, đến hạn, thu một phần, thu đủ, chờ xử lý chênh lệch | Trạng thái “đã giao” |

Không có quy tắc chung rằng “đã nộp” thì kiện được phép xuất, hoặc “đã giao” thì tiền đã khớp. Điểm chặn phải dựa trên chính sách dịch vụ và bộ hồ sơ đã xác nhận. Nếu được phép giao trước và thu hồi sau, hệ thống thể hiện rõ căn cứ cho phép, hạn mức và người duyệt; không dùng một cờ bỏ qua kiểm soát không có lý do.

### Điểm chặn cần làm rõ với kho và giao nhận

- Kho đang chờ xác nhận hồ sơ, chờ nguồn tiền hay chờ giải quyết tranh chấp? Đây là các lý do giữ khác nhau.
- Quyết định giữ áp dụng cho cả vận đơn hay chỉ K02? Có cho phép xuất K01 độc lập không?
- Đơn vị nào được gỡ giữ, trên căn cứ nào? Ai nhận được thông báo khi gỡ giữ?
- Nếu số tiền đổi sau khi đã in bảng kê, bảng kê cũ có hết hiệu lực không? Người giao nhận bản cập nhật bằng cách nào?
- Nếu người nhận không đồng ý khoản phát sinh, người giao có được giao hàng và ghi nhận nợ không? Nếu chưa có quy tắc được duyệt, không để người giao tự quyết định thay.

## 5. Thiết kế dữ liệu và bằng chứng đủ để truy ngược

Dữ liệu nên cho phép trả lời: “Khoản này do đâu phát sinh, ai đồng ý chịu, ai đã nộp, đã thu lại từ ai và đang nằm ở đâu?”. Một mô hình tối thiểu gồm:

| Nhóm dữ liệu | Các trường quan trọng |
|---|---|
| Thỏa thuận | Mã, phiên bản, các bên, phạm vi lô/dịch vụ, thời điểm hiệu lực, bằng chứng chấp thuận |
| Nghĩa vụ khoản | Mã khoản duy nhất, loại khoản, đối tượng gốc, chứng từ gốc, chủ thể trên hồ sơ, bên chịu, số tiền, tiền tệ, trạng thái duyệt |
| Phương án nộp | Bên thực hiện, nguồn tiền, hạn mức, người duyệt, thời điểm dự kiến, điều kiện thực hiện |
| Lần thanh toán cho bên thu | Mã giao dịch, mã khoản được phân bổ, số tiền, tiền tệ, bên nhận, chứng từ, trạng thái xác nhận |
| Tiền nhận từ khách | Bên nộp tiền, mục đích, số tiền, tiền tệ, khoản được cấn trừ, phần chưa phân bổ |
| Kế hoạch thu hồi | Kiện/lần giao hoặc kỳ đối soát, số cần thu, người chịu, phiên bản có hiệu lực |
| Thu thực tế | Mã biên nhận, lần giao, người thu, phương thức, số thực thu theo từng thành phần |
| Bàn giao và đối soát tiền | Người giao, người nhận, bảng kê, số kê khai, số kiểm đếm/xác nhận, chênh lệch, xử lý |
| Điều chỉnh hoặc hoàn | Khoản gốc, nguyên nhân, số điều chỉnh, bên được nhận, người duyệt, bằng chứng thực hiện |

Các liên kết rất quan trọng:

- Biên nhận nộp 600.000 đồng có thể phân bổ cho F01 và F02, nhưng phải chỉ ra mỗi khoản bao nhiêu.
- Một khoản có thể được nộp nhiều đợt; nhiều khoản cũng có thể cùng một giao dịch thanh toán. Không dùng một trường “đã trả” thay cho bảng phân bổ.
- Tiền nhận trước chưa biết gán vào đâu phải ở trạng thái chưa phân bổ, không âm thầm làm giảm khoản gần nhất.
- Đổi mã vận đơn hoặc tách kiện không được tạo lại khoản gốc mà bỏ mất liên kết; phải giữ chuỗi tham chiếu để tránh thu hai lần.
- Bảng kê giao nhận và bảng kê tiền có thể liên kết, nhưng ký nhận hàng không thay thế ký nhận tiền.

### Bộ bằng chứng tối thiểu cho một khoản thu hồi

1. Chứng từ hoặc sự kiện làm phát sinh khoản, kèm phạm vi áp dụng.
2. Thỏa thuận xác định người chịu và cơ chế thu hồi, đúng phiên bản.
3. Phê duyệt nếu khoản nằm ngoài mức hoặc loại đã thỏa thuận.
4. Chứng từ đã nộp nếu yêu cầu là hoàn trả khoản đã nộp hộ.
5. Biên nhận thực thu từ khách và lần giao/kỳ đối soát liên quan.
6. Bảng kê bàn giao tiền cùng xác nhận nhận tiền thực tế.

Bằng chứng giao hàng, như ký nhận hoặc ảnh theo quy trình dịch vụ, chứng minh việc giao kiện trong phạm vi của nó. Nó không tự chứng minh người nhận đã trả đủ phí. Ảnh chuyển khoản cũng chưa phải kết quả khớp giao dịch ngân hàng nếu quy trình còn yêu cầu bước xác minh.

## 6. Sản phẩm mẫu: một đơn, hai kiện, giao một phần

### Dữ kiện

Đơn DH-XB017 gồm hai kiện K01 và K02, cùng vận đơn VD-XB017 trong mô hình bài tập. COD tiền hàng là 900.000 đồng mỗi kiện, tổng 1.800.000 đồng. Phí và khoản thuế không nằm trong COD tiền hàng.

Theo thỏa thuận A17 phiên bản 1 đã được xác nhận:

- F01 là 480.000 đồng, do người nhận chịu. Phân bổ chi phí và kế hoạch thu hồi đều là 240.000 đồng cho mỗi kiện.
- Người nhận nộp trước 200.000 đồng; thỏa thuận chỉ định cấn trừ toàn bộ vào phần F01 của K01.
- F02 là 120.000 đồng, do người bán chịu và hoàn trả bằng chuyển khoản.
- Logistics được phép nộp hộ F01 và F02 theo phương án đã duyệt. Hai khoản đã có xác nhận nộp hợp lệ trong bài tập.
- F03, 80.000 đồng cho K02, mới là đề nghị phát sinh; chưa có người chịu được xác nhận và chưa thực chi.
- K01 được giao thành công ở lần G01; K02 chưa giao. Hồ sơ và chính sách dịch vụ trong bài tập cho phép xử lý K01 độc lập với K02.
- Sau G01, người bán đã chuyển hoàn đủ F02. Chưa có khoản hoàn, giảm hay điều chỉnh F01.

### Tính số phải thu tại G01

```text
Phần F01 của K01                       240.000
Trừ tiền nộp trước gán cho K01         200.000
F01 còn phải thu tại G01                40.000
COD tiền hàng K01                      900.000
Tổng người nhận trả tại G01            940.000 đồng
```

Nhân viên giao nhận phải thấy hai thành phần: COD 900.000 đồng và thu hồi F01 40.000 đồng. Tổng tiền có thể cùng được thu một lần, nhưng biên nhận và bảng kê phải giữ được hai dòng. Không ghi COD thành 940.000 đồng rồi để tài chính tự nhớ rằng có 40.000 đồng tiền phí.

### Sổ theo dõi sau khi G01 và tiền được xác nhận đầy đủ

| Khoản | Đã nộp cho bên thu | Đã nhận từ bên chịu và phân bổ | Còn phải thu hồi | Ghi chú |
|---|---:|---:|---:|---|
| F01 | 480.000 | 200.000 + 40.000 = 240.000 | 240.000 | Phần còn lại theo kế hoạch K02 |
| F02 | 120.000 | 120.000 | 0 | Người bán hoàn bằng chuyển khoản |
| F03 | 0 | 0 | Chưa ghi nhận phải thu | Đề nghị 80.000 đồng chưa được duyệt |
| Tổng khoản đã nộp hộ được duyệt | 600.000 | 360.000 | 240.000 | Không bao gồm COD hoặc F03 |

Dòng tiền tự tài trợ cho hai khoản đã nộp hộ:

```text
Đã chi cho F01 và F02                         600.000
Trừ tiền khách đã nộp trước                   200.000
Tiền tự tài trợ ngay sau lần nộp              400.000
Trừ thu hồi thêm tại G01                       40.000
Trừ người bán hoàn F02                        120.000
Số còn chưa thu hồi sau các xác nhận          240.000 đồng
```

COD 900.000 đồng của K01 thuộc luồng đối soát tiền hàng với người bán. Đây không phải doanh thu phí, không phải tiền doanh nghiệp tùy ý dùng để bù 240.000 đồng còn thiếu. Nếu có cơ chế cấn trừ khác, phải có thỏa thuận rõ, đúng các bên, khoản và chứng từ đối soát; không tự tạo cơ chế đó từ việc người bán cũng là một bên trong giao dịch.

Kết quả vận hành và tiền lúc này là: **K01 đã giao; K02 chưa giao; F01 đã nộp nhưng mới thu hồi một phần; F02 đã khép đối soát; F03 còn chờ làm rõ.** Không được đánh dấu toàn bộ vận đơn là “xong tiền” chỉ vì lần G01 đã hoàn tất.

### Gói quy tắc đầu ra để bàn giao cho kho, giao nhận và đối soát

Các bảng tính và sổ sau G01 ở trên là đầu ra tiền của tình huống. Kèm theo chúng, BA bàn giao bộ quyết định sau để đội vận hành kiểm thử được toàn bộ đường đi từ thỏa thuận A17 đến khép khoản:

| Mã quy tắc | Điều kiện và bằng chứng đầu vào | Đầu ra được phép ghi nhận | Điều kiện chưa được coi là xong |
|---|---|---|---|
| QT01 | A17 v1, F01/F02 được duyệt; xác nhận nộp tổng 600.000 đồng | Phân bổ nộp F01 480.000, F02 120.000; dùng trước 200.000 theo chỉ định, phần tự tài trợ 400.000 | Chưa có bằng chứng thu hồi thì không ghi đã thu đủ |
| QT02 | Chuẩn bị G01 cho K01; kế hoạch còn hiệu lực | Phát hành bảng kê có COD 900.000 và F01 40.000; K02 không bị thu sớm | F03 chưa duyệt không được đưa vào tổng thu |
| QT03 | Có bằng chứng giao K01 và BR-G01 thu 940.000 đúng hai dòng | K01 đã giao; ghi thu COD 900.000 và F01 40.000 đúng một lần | Thiếu xác nhận bàn giao tiền thì bước đối soát còn mở |
| QT04 | Tiền G01 đã khớp; giao dịch người bán hoàn F02 120.000 đã xác minh | Khép F02; F01 đã thu hồi 240.000, còn 240.000; K02 vẫn chưa giao | Không đóng tài chính toàn bộ vận đơn |
| QT05 | Gửi lại BR-G01 hoặc nhận trạng thái đang giao cũ | Giữ nguyên tổng thu, số dư và trạng thái đã giao; lưu dấu xử lý trùng/cũ | Không tạo khoản hoặc biên nhận hiệu lực thứ hai |
| QT06 | K02 phát sinh đề nghị F03 hoặc có chênh lệch tiền | Tách hồ sơ ngoại lệ, lý do giữ/giao và người quyết định theo đúng phạm vi | Không tự chuyển phần chưa rõ thành nợ người nhận hoặc cấn COD |

**Các lựa chọn thiết kế và lý do:**

1. Gắn F01/F02 ở cấp vận đơn, kế hoạch thu hồi ở cấp kiện/lần giao để hai lần quét kiện không tạo hai khoản thuế/phí gốc. Tổng phân bổ F01 vẫn bằng 480.000 đồng.
2. Giữ tiền nhận trước cùng chỉ định K01 để mỗi lần giao biết số cần thu thực sự. Không chia lại 200.000 đồng theo số kiện còn giao sau khi tiền đã được cấn đúng thỏa thuận.
3. Giữ riêng COD, thu hồi phí và bàn giao tiền để một chữ ký giao hàng không đồng thời tất toán ba luồng khác nhau. Đây cũng là cơ sở truy vết khoản thiếu 10.000 đồng ở biến thể mục 7.6.
4. Gắn bảng kê với phiên bản A17 và định danh biên nhận để thiết bị gửi lại sau ngoại tuyến không thu trùng hoặc âm thầm áp dụng số mới.

**Nhánh ngoại lệ ngay trong ca mẫu:** Nếu K02 chưa giao và F03 vẫn thiếu người chịu được xác nhận, đầu ra là dòng đề nghị F03 chờ làm rõ, không có dòng thu F03. K01 vẫn hoàn tất theo phạm vi cho phép đã nêu; số F01 chưa thu hồi vẫn là 240.000 đồng. Ca bàn giao thiếu tiền ở mục 7.6 là biến thể độc lập, không trừ thêm vào sổ đúng của ca mẫu.

## 7. Quy tắc xử lý các ngoại lệ thường gặp

### 7.1. Người nhận từ chối khoản phát sinh

Người nhận đồng ý F01 không có nghĩa đồng ý mọi khoản lưu kho. Với F03:

- Lưu đề nghị 80.000 đồng, nguyên nhân, khoảng lưu kho và kiện liên quan trong hồ sơ bài tập.
- Xác định có thỏa thuận bao phủ loại khoản này không; nếu không, xin quyết định người chịu theo quy trình đã được các bên chấp thuận.
- Chưa có căn cứ thì không đưa 80.000 đồng vào bảng kê thu người nhận và không ghi đã thu khi kiện được giao.
- Nếu cần quyết định giữ hay tiếp tục giao K02, sử dụng luồng phê duyệt vận hành riêng. Không tự suy ra “chưa chịu phí là phải giữ cả vận đơn”.

Việc đã thực chi khi chưa đủ phê duyệt, nếu xảy ra, phải được ghi nhận là ngoại lệ thực chi chờ xử lý, không che giấu và cũng không tự biến thành nợ của người nhận.

### 7.2. Giao một phần rồi hoàn kiện còn lại

Việc K02 chuyển sang hoàn không tự xóa 240.000 đồng F01 còn lại và cũng không tự chứng minh người nhận vẫn phải chịu mọi khoản. Cần đối chiếu điều khoản đã được xác nhận về không giao/hoàn hàng, tình trạng khoản đã nộp và căn cứ điều chỉnh nếu có.

Trong khi chờ kết luận, giữ số dư và trạng thái xử lý rõ ràng. Nếu có quyết định thay đổi người chịu từ người nhận sang người bán, phải ghi điều chỉnh phân bổ nghĩa vụ có phiên bản, không sửa mất lịch sử ban đầu. Nếu có khoản được hoàn từ bên thu, chỉ cập nhật “đã nhận hoàn” khi có bằng chứng nhận tiền, sau đó xử lý hoàn cho bên có quyền nhận theo phân bổ nguồn tiền và thỏa thuận. “Đã gửi yêu cầu hoàn” chưa phải “đã có tiền hoàn”.

### 7.3. Quét trùng hoặc gửi lại sự kiện thu

Thiết bị gửi lại bản tin G01 do mất phản hồi. Hệ thống phải nhận ra cùng mã sự kiện/biên nhận, trả về kết quả đã ghi nhận và không cộng thêm COD 900.000 đồng hay F01 40.000 đồng lần nữa.

Cần hai lớp nhận biết:

- **Trùng truyền tin:** cùng định danh sự kiện hoặc giao dịch được gửi lại.
- **Nghi trùng nghiệp vụ:** hai mã sự kiện khác nhau nhưng có cùng chứng từ, người thu, lần giao và nội dung tương đồng. Trường hợp này cần kiểm tra, không tự coi là hai lần thu hợp lệ.

Chỉ khóa theo mã kiện là không đủ: một kiện có thể có nhiều lần giao và có thể có các khoản thu khác nhau được phép. Ngược lại, một lần giao không được phép sinh lại khoản F01 vốn đã có từ trước.

### 7.4. Cập nhật sai thứ tự

Máy chủ nhận sự kiện “giao thành công G01” trước sự kiện “xác nhận thu tiền G01”. Trạng thái K01 có thể chuyển theo bằng chứng giao đã được chấp nhận, nhưng trạng thái tiền vẫn chờ xác nhận. Khi bản tin thu đến, hệ thống liên kết đúng G01 và đúng phiên bản kế hoạch thu, không tự tạo một lần giao khác.

Ngược lại, nếu bản tin “đang giao” cũ đến sau “đã giao”, lưu vào nhật ký nhưng không kéo trạng thái kiện quay về trước. Ghi cả thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận. Không chỉ sắp xếp theo thời điểm nhận rồi áp dụng mọi bản tin như lệnh mới nhất.

### 7.5. Mất kết nối trong lúc giao

Thiết bị cần lưu được mã lần giao, phiên bản bảng kê, số tiền từng thành phần, định danh biên nhận và bằng chứng đã thu. Số hiển thị trước khi mất mạng không được tự cập nhật bằng một công thức khác.

Khi nối lại:

1. Gửi lại cùng định danh để tránh nhân đôi.
2. So sánh phiên bản kế hoạch trên thiết bị với phiên bản có hiệu lực lúc thu.
3. Nếu có thay đổi mà người giao chưa nhận được, lưu đúng số thực thu và chuyển ngoại lệ xử lý phần thiếu/thừa; không sửa số thực thu thành số đáng lẽ phải thu.
4. Chỉ xác nhận đối soát khi kiểm tra tiền và bảng kê đạt yêu cầu.

Nếu dịch vụ không cho phép thu ngoại tuyến đối với một loại khoản, ứng dụng phải chặn rõ từ trước và chỉ ra cách bàn giao xử lý. Không để người giao phát hiện quy tắc này sau khi đã giao hàng.

### 7.6. Lệch tiền thu hộ và tiền thực nhận

Xét một biến thể độc lập của G01, không cộng dồn vào ví dụ đúng ở mục 6: biên nhận và thiết bị khai đã thu 940.000 đồng, gồm COD 900.000 đồng và F01 40.000 đồng, nhưng điểm nhận tiền chỉ kiểm đếm được 930.000 đồng.

```text
Số kê khai bàn giao              940.000
Số kiểm đếm thực nhận            930.000
Chênh lệch cần xử lý              10.000 đồng thiếu
```

Chưa biết nguyên nhân thì không tự giảm F01 còn 30.000 đồng, không ghi người nhận nợ thêm 10.000 đồng và không tự lấy tiền COD để bù. Ghi khoản chênh lệch bàn giao, liên kết nhân viên, ca, bảng kê và biên nhận. Kiểm tra bằng chứng thu, nhận tiền và các giao dịch liên quan trước khi xác định trách nhiệm.

Phải phân biệt ba tình huống: người nhận trả thiếu; người giao thu đủ nhưng bàn giao thiếu; thiết bị kê khai sai dù người nhận trả đúng số khác. Mỗi tình huống có bước điều chỉnh và người chịu khác nhau. Đối soát không đạt không làm mất bằng chứng K01 đã giao.

## 8. Các quy tắc có thể chuyển thành yêu cầu hệ thống

### Quy tắc ghi nhận khoản

- Mỗi khoản có định danh ổn định và đối tượng gốc; loại khoản giống nhau không có nghĩa là cùng một khoản.
- Chỉ đưa vào yêu cầu thu khi đã xác định người chịu, căn cứ, số tiền, tiền tệ và trạng thái cho phép thu.
- Khoản ước tính phải được phân biệt với khoản đã xác nhận. Nếu có thu tạm, cần thỏa thuận riêng về hạn mức, đối soát và hoàn thừa; không tự coi ước tính là số cuối cùng.
- Khoản vượt mức đã duyệt chuyển đến luồng phê duyệt, không tự động nâng hạn mức.
- Thay đổi bên chịu hoặc số tiền sau khi đã thu cần bút toán điều chỉnh liên kết khoản gốc, lý do và người duyệt. Không sửa đè chứng từ thu cũ.

### Quy tắc tiền tệ và phân bổ

- Không cộng trực tiếp các tiền tệ khác nhau. Lưu tiền gốc và tiền quy đổi riêng nếu hợp đồng yêu cầu quy đổi.
- Nguồn tỷ giá, thời điểm áp dụng, quy tắc làm tròn và bên chịu chênh lệch phải được xác nhận trong thỏa thuận; không mặc định dùng tỷ giá hiện tại của thiết bị.
- Tổng phân bổ theo từng tiền tệ phải bằng số được phép phân bổ. Nếu chia ba kiện có phần lẻ, quy tắc nhận phần chênh phải xác định trước để không thất thoát hoặc thu thêm.
- Không phân bổ cùng một khoản tiền nhận trước vào hai kiện. Số đã dùng và số còn có thể phân bổ phải tra cứu được.
- Tiền thu vượt không tự trở thành doanh thu hoặc tự cấn vào vận đơn khác; giữ riêng để xử lý theo thỏa thuận được xác nhận.

### Quy tắc thu và đối soát

- Số cần thu tại một lần giao lấy từ các dòng nghĩa vụ/thu hồi đã có hiệu lực và tiền đã cấn trừ, không tính lại chỉ từ tổng tiền đơn hàng.
- Bảng kê phải tách COD tiền hàng, thu hồi thuế/phí, khoản chưa phân bổ và chênh lệch.
- Trạng thái thu đủ tại điểm giao chỉ xác nhận số người giao khai và bằng chứng theo quy trình; trạng thái đã bàn giao/đối soát cần bước xác nhận tương ứng.
- Đóng hồ sơ tài chính cần từng khoản đã khớp hoặc có quyết định xử lý số dư được duyệt. Không dùng việc vận đơn đã đóng vận hành để tự tất toán tiền.

## 9. Tiêu chí nghiệm thu theo tình huống vận hành

| Tình huống kiểm tra | Kết quả phải quan sát được |
|---|---|
| Thiếu người chịu F03 | F03 nằm ở chờ làm rõ; không xuất hiện như khoản phải thu người nhận |
| Xác nhận nộp F01 và F02 | Giao dịch được phân bổ 480.000 và 120.000 đồng, có chứng từ; không tự đổi trạng thái thu hồi thành thu đủ |
| Chuẩn bị giao K01 | Thiết bị hiển thị COD 900.000, F01 40.000, tổng 940.000; không thu phần K02 hoặc F02 |
| Xác nhận giao và thu đúng G01 | Chỉ K01 đã giao; F01 ghi nhận thêm 40.000 đồng; COD và F01 có dòng riêng trên biên nhận và bảng kê |
| K02 chưa giao | Không ghi COD 900.000 của K02 là đã thu; F01 còn 240.000 theo kế hoạch đã xác nhận |
| Gửi lại bản tin G01 | Kết quả lần đầu được giữ nguyên; số thu và số dư không tăng, giảm lần nữa |
| Hai biên nhận khác mã có dấu hiệu cùng một lần thu | Phát hiện nghi trùng và chuyển kiểm tra, không tự cộng cả hai vào số đã đối soát |
| Nhận trạng thái cũ sau trạng thái mới | Giữ nhật ký, không lùi trạng thái kiện hoặc mở lại nghĩa vụ đã thu chỉ do thứ tự nhận tin |
| Chỉ có bằng chứng giao, chưa có bằng chứng thu | K01 có thể đã giao theo quy tắc, nhưng tiền vẫn chờ xác nhận; không báo hoàn tất tài chính |
| Ngoại tuyến dùng kế hoạch cũ | Giữ số thực thu và phiên bản đã dùng; chuyển chênh lệch xử lý, không tự sửa chứng từ |
| Kê khai 940.000, bàn giao 930.000 | Mở chênh lệch thiếu 10.000; chưa tự quy trách nhiệm cho người nhận hoặc trừ vào COD |
| Người bán hoàn F02 120.000 | Chỉ F02 được tất toán theo giao dịch khớp; F01 còn 240.000, COD không bị cấn trừ |
| K02 hoàn về | Thay đổi trạng thái kiện; số dư F01 chỉ đổi nếu có quyết định và căn cứ điều chỉnh phù hợp |

Ví dụ diễn đạt một ca kiểm thử đủ rõ:

```text
Cho trước:
- F01 của VD-XB017 đã được xác nhận nộp 480.000 đồng.
- Người nhận nộp trước 200.000 đồng, đã gán vào phần K01.
- Kế hoạch G01 yêu cầu COD 900.000 đồng và F01 40.000 đồng.

Khi:
- Thiết bị gửi biên nhận BR-G01 với đúng hai thành phần trên.
- Sau mất kết nối, thiết bị gửi lại chính BR-G01.

Thì:
- Chỉ có một lần ghi nhận thu BR-G01 có hiệu lực.
- Tổng F01 được ghi nhận thu hồi là 240.000 đồng, tính cả tiền trước.
- F01 còn 240.000 đồng; COD G01 chỉ ghi nhận 900.000 đồng một lần.
- Nhật ký cho biết lần gửi lại đã được nhận diện, không mất dấu sự kiện.
```

Đây mới là xác nhận thu tại G01. Ca kiểm thử bàn giao và khớp tiền cần thực hiện riêng, tránh việc một ca “giao thành công” vô tình xác nhận luôn mọi bước tài chính.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn một trường người trả rồi dùng cho cả người nộp và người chịu | Gộp vai trò khiến kho tìm sai bên cấp tiền, tài chính đòi sai người | Tách bốn vai trò theo từng khoản; F02 do logistics nộp nhưng người bán chịu |
| Gọi cả 600.000 đồng đã nộp hộ là tiền đang ứng | Bỏ qua 200.000 đồng nhận trước, làm báo cáo vốn tự tài trợ bị tăng sai | Lưu phân bổ nguồn tiền; ngay sau lần nộp, phần tự tài trợ là 400.000 đồng trong ca mẫu |
| Cộng 40.000 đồng F01 vào COD rồi báo COD 940.000 | Mất cấu phần tiền, đối soát người bán nhận thừa hoặc sai số dư phí | Biên nhận có hai dòng COD 900.000 và F01 40.000; bảng kê giữ cùng cấu phần |
| Quét K01, K02 đều tạo F01 480.000 | Lấy sự kiện quét kiện làm căn cứ sinh khoản cấp vận đơn, dẫn tới thu đôi | Giữ mã khoản gốc F01 thuộc VD-XB017; quét chỉ tham chiếu khoản và phân bổ đã duyệt |
| Coi ảnh giao hoặc ảnh chuyển khoản là mọi bước tiền đã hoàn tất | Trộn bằng chứng giao, thu và khớp ngân hàng khiến đóng hồ sơ quá sớm | Chỉ cập nhật đúng trục bằng chứng chứng minh; thiếu xác minh tiền thì giữ chờ xác nhận/đối soát |
| Đổi số tiền trên biên nhận cũ để khớp bảng kê mới khi thiết bị nối mạng | Mất dấu số đã thu và phiên bản người giao đã dùng; khó giải quyết khiếu nại | Giữ biên nhận gốc và số thực thu; tạo ngoại lệ kèm hai phiên bản và điều chỉnh được duyệt |
| Bàn giao thiếu 10.000 đồng thì tự ghi người nhận còn nợ | Chưa phân biệt trả thiếu, bàn giao thiếu và kê khai sai, nên gán trách nhiệm sai | Mở chênh lệch theo biên nhận, người bàn giao và ca; xác minh trước khi điều chỉnh trách nhiệm |

## Bài thực hành

Các bài dưới đây độc lập. Bài 1 dùng ca mẫu A17; dữ kiện mới ở Bài 2–4 không cộng dồn vào A17 hay vào nhau. Chỉ sử dụng chứng cứ được cung cấp và có thẩm quyền xác nhận trong bài tập, không suy diễn nghĩa vụ pháp lý.

### Bài 1. Lập sổ sau một lần giao

Dùng đúng dữ kiện mục 6. Giả sử F01 và F02 đã được nộp, người nhận đã nộp trước 200.000 đồng, K01 được giao đúng kế hoạch và số tiền 940.000 đồng đã bàn giao, đối soát đầy đủ. Người bán đã hoàn F02. F03 vẫn chưa được duyệt, K02 chưa giao.

1. Tổng đã nộp hộ được duyệt, tổng đã thu hồi và phần còn chưa thu hồi là bao nhiêu?
2. COD đã thu của đơn là bao nhiêu? Có được dùng số đó để báo F01 đã thu đủ không?
3. Nếu K02 được giao tiếp theo theo cùng kế hoạch, chưa có khoản điều chỉnh nào, phải thu từ người nhận bao nhiêu và tách thành những dòng gì?
4. Nếu bản tin thu của G01 được gửi lại, những số nào phải giữ nguyên?
5. Nếu thay vì bàn giao đủ, điểm nhận tiền chỉ kiểm đếm 930.000 đồng trong khi biên nhận khai 940.000 đồng, có được kết luận ngay người nhận trả thiếu không?
6. Nếu người điều phối yêu cầu thêm F03 vào thiết bị mà chưa có xác nhận người chịu, hệ thống và bộ phận vận hành phải xử lý thế nào?

**Đầu ra:** Bảng tổng đã nộp, đã thu hồi, còn dư; cấu phần tiền cho lần giao tiếp theo; cùng câu trả lời ngắn cho sáu ý trên.

### Bài 2. Chặn yêu cầu thu chưa được duyệt

Vận đơn VD-B24 có một kiện K24, một lần giao dự kiến G24. F24 là khoản xử lý 150.000 đồng do người bán chịu theo B24 v1, logistics đã nộp toàn bộ bằng tiền tự có và chưa được hoàn. COD 500.000 đồng do người nhận trả tại G24. Đề nghị lưu kho L24 60.000 đồng chưa có xác nhận người chịu và chưa thực chi. Người điều phối nhập cả F24 và L24 vào bảng kê thu người nhận. Chính sách bài tập cho phép giao K24 độc lập với tranh chấp L24.

**Yêu cầu đầu ra:** Lập ba dòng quyết định gồm khoản, bên chịu đã xác nhận, số được thu người nhận, số phải thu người bán/chờ làm rõ. Nêu lỗi của bảng kê hiện tại, bảng kê đúng tại G24 và việc kho có tự động giữ K24 hay không.

### Bài 3. Nhận lại dữ liệu ngoại tuyến và sai thứ tự

Vận đơn VD-C30 chỉ có kiện K30, lần giao G30. Bảng kê v1 đã được duyệt cho phép thu ngoại tuyến COD 700.000 đồng và phí P30 50.000 đồng. Thiết bị lưu v1 và biên nhận BR30 cho số thực thu 750.000 đồng. Trước thời điểm thu, máy chủ đã có v2 hợp lệ với P30 70.000 đồng nhưng thiết bị chưa nhận được. Sau khi nối mạng, máy chủ nhận lần lượt: bằng chứng giao thành công; BR30; BR30 gửi lại cùng mã; bản tin đang giao có thời điểm nghiệp vụ trước bằng chứng giao. Chưa có xác nhận bàn giao tiền.

**Yêu cầu đầu ra:** Lập bảng xử lý bốn bản tin với tác động đến kiện, tiền và nhật ký; tính chênh lệch so với kế hoạch v2; nêu những gì không được tự sửa hoặc kết luận về người chịu chênh lệch.

### Bài 4. Thiết kế bộ nghiệm thu giao một phần và lệch tiền

Đơn DH-D40 có K41 và K42 cùng vận đơn VD-D40. COD mỗi kiện 400.000 đồng. Khoản F40 300.000 đồng đã được logistics nộp, do người nhận chịu theo D40 v1, chia 150.000 đồng/kiện. Người nhận đã nộp trước 100.000 đồng, chỉ gán K41. K41 giao thành công tại G41, có biên nhận BR41 khai thu đúng kế hoạch; điểm bàn giao đếm được 440.000 đồng. K42 chưa giao, không có điều chỉnh hay khoản hoàn. Quy trình cho phép K41 giao độc lập, nhưng đòi đối soát riêng tiền và hàng.

**Yêu cầu đầu ra:** Tính số phải thu G41 và số thiếu bàn giao. Thiết kế tối thiểu năm tiêu chí Given–When–Then bao phủ: phát hành bảng kê, giao một phần, quét/biên nhận trùng, cập nhật cũ và lệch tiền. Nêu số F40 đã được ghi nhận thu hồi theo biên nhận, phần còn theo kế hoạch K42, cùng trạng thái tiền chưa đối soát; không tự phân bổ phần thiếu vào COD hay F40.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.**

1. Đã nộp hộ được duyệt 600.000 đồng. Đã thu hồi 360.000 đồng, gồm 200.000 nhận trước, 40.000 tại G01 và 120.000 người bán hoàn. Còn 240.000 đồng; F03 không được cộng vào khoản phải thu đã duyệt.
2. COD đã thu là 900.000 đồng, không phải 940.000 đồng. Không được coi COD là tiền hoàn F01.
3. Thu COD K02 900.000 đồng và F01 K02 240.000 đồng, tổng 1.140.000 đồng. F03 chưa được phép thu và F02 đã do người bán thanh toán.
4. Số tiền thu, số tiền còn phải thu hồi, COD và số lần thu có hiệu lực đều giữ nguyên. Chỉ bổ sung thông tin nhận lại bản tin vào dấu vết xử lý.
5. Không. Thiếu 10.000 đồng ở bước bàn giao cần được xác minh bằng chứng. Chưa được tự chuyển thành nợ người nhận hoặc tự giảm một thành phần trên biên nhận.
6. Giữ F03 ở chờ làm rõ, yêu cầu xử lý đúng luồng thỏa thuận/phê duyệt và chưa phát hành dòng thu F03. Quyết định tiếp tục giao hay giữ K02 đi theo chính sách vận hành đã xác nhận, không do một dòng phí chưa được duyệt tự quyết định.

**Bài 2.**

| Dòng | Bên chịu đã xác nhận | Thu người nhận tại G24 | Theo dõi riêng |
|---|---|---:|---|
| COD | Người nhận | 500.000 | Luồng tiền hàng theo bảng kê COD |
| F24 | Người bán | 0 | Phải thu hồi người bán 150.000; toàn bộ là phần tự tài trợ chưa thu hồi của logistics |
| L24 | Chưa có | 0 | Đề nghị 60.000 chờ làm rõ, chưa ghi khoản phải thu đã duyệt |

Bảng kê đúng chỉ yêu cầu người nhận trả 500.000 đồng. Bảng kê nhập thêm 210.000 đồng là sai đối tượng và sai điều kiện thu. Không tự giữ K24 vì chính sách đã cho phép giao độc lập; nếu có lý do giữ khác phải là quyết định riêng có căn cứ.

**Bài 3.**

| Bản tin | Kiện | Tiền và nhật ký |
|---|---|---|
| Bằng chứng giao | Ghi đã giao nếu bằng chứng đạt quy trình | Chưa coi tiền đã thu hoặc đã khớp chỉ từ bằng chứng giao |
| BR30 lần đầu | Không tạo lần giao mới | Ghi thực thu COD 700.000, P30 50.000, tham chiếu v1; mở ngoại lệ lệch kế hoạch v2 20.000 |
| BR30 gửi lại | Giữ nguyên đã giao | Trả kết quả đã nhận; không cộng thêm tiền; lưu dấu nhận lại cùng mã |
| Đang giao cũ | Không lùi từ đã giao về đang giao | Lưu thời điểm nghiệp vụ và thời điểm nhận, không thay thế kết quả mới đã hợp lệ |

Kế hoạch v2 yêu cầu 770.000 đồng, thực thu theo BR30 là 750.000 đồng nên lệch thiếu so với kế hoạch 20.000 đồng. Đây là ngoại lệ phiên bản chưa được giải quyết, không tự ghi người nhận nợ 20.000 hoặc sửa BR30 thành 770.000. Chưa có bàn giao tiền nên chưa kết luận đã đối soát; cần xác minh thông báo phiên bản và thỏa thuận xử lý để quyết định trách nhiệm.

**Bài 4.**

G41 phải thu COD 400.000 + F40 còn của K41 (150.000 − 100.000) = 450.000 đồng. Bàn giao chỉ 440.000 nên thiếu 10.000 đồng. Theo tiền nhận trước và biên nhận, F40 được ghi nhận thu hồi 150.000 đồng, còn kế hoạch K42 150.000; phần thu tại G41 vẫn chưa khớp bàn giao. Không lấy số thực nhận 440.000 để tự suy rằng COD đã nhận đủ hoặc F40 chỉ thu được 40.000.

1. **Given** D40 v1 và tiền trước gán K41, **When** lập bảng kê G41, **Then** có hai dòng COD 400.000, F40 50.000, tổng 450.000; không có dòng thu cho K42. Vì phạm vi thu hồi đã chốt theo kiện.
2. **Given** POD hợp lệ của K41, **When** ghi giao thành công, **Then** chỉ K41 đã giao; K42 chưa giao, tiền chờ bằng chứng riêng. Vì trạng thái kiện không đại diện cả đơn và không xác nhận tiền.
3. **Given** BR41 đã ghi một lần, **When** gửi lại cùng mã hoặc quét lại K41, **Then** không tạo thêm F40 hoặc lần thu hiệu lực, số dư không đổi. Vì sự kiện vận hành không sinh lại khoản gốc.
4. **Given** K41 đã giao, **When** bản tin đang giao có thời điểm nghiệp vụ cũ đến sau, **Then** giữ trạng thái đã giao và lưu nhật ký bản tin cũ. Vì thứ tự nhận tin không quyết định thứ tự nghiệp vụ.
5. **Given** BR41 khai 450.000, **When** kiểm đếm 440.000, **Then** mở chênh lệch 10.000 và giữ đối soát mở; không tự thêm nợ khách hay trừ COD/F40. Vì chưa xác minh nguyên nhân và trách nhiệm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người nộp hộ không nhất thiết là người chịu chi phí cuối cùng?
2. Một vận đơn có ba kiện: tại sao chỉ dùng mã kiện để chống thu trùng là chưa đủ?
3. Khi nào tổng nộp hộ khác phần vốn doanh nghiệp đang tự tài trợ?
4. Bằng chứng giao hợp lệ nhưng chưa có xác nhận tiền cho phép kết luận những trạng thái nào?
5. Vì sao phải lưu cả thời điểm nghiệp vụ và thời điểm máy chủ nhận bản tin?
6. Người nhận đồng ý trả một khoản đã duyệt có đồng nghĩa đồng ý khoản lưu kho phát sinh sau đó không? Cần thêm gì trước khi yêu cầu thu?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Người nộp thực hiện giao dịch với bên thu, còn người chịu hoàn trả theo thỏa thuận đã xác nhận. Logistics nộp F02 nhưng người bán chịu, nên hai vai trò phải có trường và bằng chứng riêng.
2. Mã kiện không nhận biết khoản tính một lần cho cả vận đơn, cũng không phân biệt lần giao và biên nhận của cùng kiện. Cần mã khoản gốc, phạm vi áp dụng, lần giao và định danh giao dịch để ngăn nhân đôi mà không chặn khoản hợp lệ khác.
3. Khi đã có tiền khách nộp trước được phép dùng cho khoản đó hoặc đã có phần thu hồi được xác nhận. Tổng nộp hộ đo tiền đã trả bên thu, còn vốn tự tài trợ chưa thu hồi phải trừ đúng nguồn đã nhận/phân bổ; không dùng COD không được phép cấn trừ.
4. Có thể xác nhận kiện đã giao theo quy trình chấp nhận POD; thu tiền vẫn chờ bằng chứng thu, bàn giao và đối soát vẫn chờ xác nhận tương ứng. Các trục độc lập giúp tránh tất toán tiền từ một chữ ký giao hàng.
5. Ngoại tuyến và gửi lại khiến bản tin cũ đến muộn. Hai mốc thời gian cùng quy tắc chuyển trạng thái giúp truy lại thứ tự thực và tránh áp dụng trạng thái đang giao sau khi đã giao.
6. Không. Phải xác định căn cứ, người chịu, số tiền, phạm vi và phê duyệt theo thỏa thuận có hiệu lực; thiếu các điều kiện đó thì giữ đề nghị chờ làm rõ. Đồng ý F01 không phải ủy quyền cho mọi khoản phát sinh.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại khoản có đối tượng gốc rõ là vận đơn, kiện hay lần xử lý, không nhân bản khi quét nhiều kiện.
- [ ] Hồ sơ tách đủ chủ thể nghĩa vụ, bên thực hiện nộp, bên chịu cuối cùng và bên cấp/ứng tiền.
- [ ] Thỏa thuận và kế hoạch thu có phiên bản, hiệu lực, bằng chứng chấp thuận và người duyệt tra cứu được.
- [ ] Tiền nhận trước có chỉ định phân bổ; tổng đã dùng không vượt số được phép, không gán cho hai kiện.
- [ ] Bảng kê và biên nhận tách COD, thu hồi từng phí và tổng phải thu; tính lại khớp từng thành phần.
- [ ] Khoản chưa chốt người chịu hoặc vượt mức duyệt không được phát hành như dòng phải thu.
- [ ] Điểm chặn xuất/giao ghi rõ lý do, phạm vi từng kiện và thẩm quyền gỡ giữ, không suy từ trạng thái tiền chung.
- [ ] Ca giao một phần chỉ đổi trạng thái đúng kiện/lần giao, giữ đủ số dư cho kiện chưa giao.
- [ ] Gửi lại cùng mã biên nhận không tăng số thu; khác mã nhưng nghi trùng đi vào kiểm tra có dấu vết.
- [ ] Bản tin đến muộn không lùi trạng thái hợp lệ; nhật ký có cả thời điểm nghiệp vụ và thời điểm nhận.
- [ ] Thu ngoại tuyến giữ phiên bản và số thực thu; chênh với kế hoạch mới tạo ngoại lệ thay vì sửa chứng từ.
- [ ] Chênh lệch bàn giao còn mở không bị tự gán cho người nhận, cấn vào COD hoặc làm mất POD.

## Kết luận

Phân tích đúng bên nộp thuế, phí và khoản ứng hộ không dừng ở việc chọn người trả trên đơn hàng. Mỗi khoản cần có căn cứ, đối tượng logistics, chủ thể liên quan, người chịu theo thỏa thuận, nguồn tiền, cách thu hồi và bằng chứng riêng. Quét mã cho biết hàng đang ở đâu; bằng chứng giao cho biết kiện nào đã giao; biên nhận và bảng kê tiền cho biết đã thu, đã bàn giao và còn chênh bao nhiêu. Chỉ khi nối đúng các bằng chứng đó, doanh nghiệp mới tránh thu trùng, cấn sai COD hoặc đóng hồ sơ khi tiền vẫn chưa được giải quyết.


## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra thuật ngữ, cấu trúc trách nhiệm và dữ liệu khi trao đổi với bộ phận phụ trách. Chúng không thay thế thỏa thuận đã xác nhận, hồ sơ của từng lô hoặc việc xác định nghĩa vụ theo quy định áp dụng.

1. [ICC — Incoterms® rules](https://iccwbo.org/)
   Tra tên bộ quy tắc và tài liệu chính thức về phân chia trách nhiệm, chi phí giữa người bán và người mua; đối chiếu đúng phiên bản được hợp đồng dẫn chiếu, không suy người nộp từ một mã điều kiện đơn lẻ.
2. [World Customs Organization — Revised Kyoto Convention, General Annex, Chapter 4](https://www.wcoomd.org/)
   Tra khung thuật ngữ và nội dung về duties and taxes để xây dựng trường tham chiếu chứng từ, người thực hiện và xác nhận nộp; không dùng tài liệu bài học để tự xác định thuế suất hoặc nghĩa vụ cụ thể.
3. [World Trade Organization — Trade Facilitation Agreement, Articles 6 and 7](https://www.wto.org/)
   Tra nội dung chính thức về phí, lệ phí và quy trình giải phóng/thông quan hàng hóa; dùng để đặt câu hỏi về chứng từ, mốc xác nhận và điểm chặn với người phụ trách, không suy giao hàng là hoàn tất thanh toán.
