# Thực hành lập bảng quyết định cho ba chương trình cùng chạy

> **Trọng tâm:** Lập bảng quyết định cho ba chương trình bằng đúng quyền tham gia, tập hàng, thứ tự tính và bằng chứng của từng lần mua. **Nguyên tắc cốt lõi:** Ba kết quả đủ điều kiện không tự tạo ba quyền đã giữ; phải nối được quyết định xem trước, cam kết tồn/suất và tiền lịch sử khi gửi lại hoặc hoàn một phần.

## Mục tiêu học tập

- Thiết kế hợp đồng riêng cho giảm dòng, mã theo ngưỡng và hỗ trợ phí, có phạm vi và cơ sở tiền kiểm chứng được.
- Tính Q2, Q3, phân bổ giảm tới từng dòng/lượng và đối chiếu tổng tiền của các giỏ độc lập.
- Lập bảng quyết định phân biệt không đạt, chưa xác định, đủ điều kiện xem trước và đã cam kết quyền.
- Kiểm chứng biên tiền, biên giờ, tranh hàng/suất cuối và yêu cầu gửi lại bằng kết quả của cả hai phía.
- Xác định khoản hoàn từng phần từ thực trả lịch sử, đồng thời bảo toàn quyền tiền đang xử lý và phí ròng theo nhóm giao.

## 1. Bài toán thực hành: ba chương trình không có nghĩa ba lần giảm trên cùng một tổng

Một cửa hàng đồng thời giảm giá hàng thời trang, phát mã giảm theo ngưỡng giỏ và hỗ trợ phí giao. Câu hỏi “khách có được dùng cả ba không?” chưa đủ để nhóm phát triển tính tiền. Họ còn phải biết dòng nào góp vào ngưỡng, dòng nào nhận giảm, chương trình trước làm thay đổi đầu vào của chương trình sau thế nào và kết quả có được giữ khi khách trả một chiếc hay không.

Bài thực hành này tạo một gói quyết định có thể bàn giao: dữ liệu mẫu, hợp đồng của ba chương trình, thứ tự đánh giá, bảng quyết định, kết quả tính theo từng dòng và các ca nghiệm thu từ xem giỏ tới hoàn một phần. Toàn bộ chính sách, mức tiền, thời gian và tên chương trình dưới đây là **giả định học tập**, không phải cấu hình mặc định của một nền tảng hay quy định áp dụng cho mọi cửa hàng.

Đầu ra không chỉ là ba cột Có/Không. Với cùng một phiên bản giỏ, người học phải giải thích được:

- Chương trình nào không đủ điều kiện, chưa đủ dữ kiện, đủ điều kiện nhưng chưa giữ được suất, hoặc đã được cam kết.
- Tập hàng đóng góp và tập hàng hưởng lợi của từng chương trình.
- Tiền trước giảm, tiền giảm từng lớp, thực trả từng dòng và phí ròng từng nhóm giao.
- Khi nào cần khách xác nhận lại; khi nào phải trả kết quả giao dịch cũ thay vì tính lại.
- Một phần số lượng được trả thì hoàn bao nhiêu và các ưu đãi của phần giữ lại có bị thay đổi không.

Không cần trình bày lại kỹ thuật phân tích nghiệp vụ chung. Trọng tâm là những quyết định riêng của giao dịch thương mại điện tử: quyền ưu đãi, dòng hàng, lượng giữ chỗ, phí giao, tiền thực thu và nghĩa vụ hoàn.

## 2. Khóa dữ liệu cửa hàng và phạm vi tính trước khi lập bảng

### 2.1. Danh mục và đơn vị mua

Cửa hàng Mộc có hai nhà bán. Các mức giá trong bài là giá tiền hàng cuối cùng theo cơ sở giá mẫu; **không cộng thêm một lớp thuế nào khác**. Mỗi mã đại diện cho đúng một biến thể và chào bán; không lấy giá của một nhà bán để tính hàng của nhà bán khác.

| Mã chào bán | Sản phẩm/biến thể | Nhà bán | Đơn vị | Giá trước ba chương trình | Thuộc giảm trực tiếp P1? | Được góp/nhận mã P2? |
|---|---|---|---|---:|---|---|
| A | Áo đen, cỡ M | S1 | Chiếc | 300.000đ | Có | Có |
| B | Túi vải, bản tiêu chuẩn | S1 | Chiếc | 400.000đ | Có | Có |
| C | Cốc sứ trắng, 350 ml | S2 | Chiếc | 200.000đ | Không | Không |
| D | Đèn bàn, bản tiêu chuẩn | S1 | Chiếc | 500.000đ | Không | Có |

A đen cỡ M không đại diện cho mọi màu/cỡ của mẫu áo. Dùng SKU khác trong ca mở rộng phải ghi rõ quyền ưu đãi của SKU đó. Số lượng là số nguyên dương; dòng bị bỏ không còn góp ngưỡng. Hai dòng cùng chào bán trong một giỏ phải được nhận diện để không nhân đôi lượt mã hay chia nhỏ nhằm vượt trần.

Giỏ gốc G1 gồm **2 A + 1 B + 1 C**, không có D. Tại ca tính tiền cơ sở, A có 10 chiếc khả dụng; B, C và D đủ tồn. Các ca tranh chiếc cuối sẽ thay tồn bằng dữ kiện riêng, không nối tiếp trừ tồn từ ca cơ sở.

### 2.2. Nhóm giao và biểu phí

Trong dữ liệu chính, toàn bộ hàng của S1 được giao trong nhóm F1, hàng của S2 trong nhóm F2. Một nhóm có đúng một dịch vụ được chọn. Nếu nhóm không còn hàng thì không còn phí nhóm đó.

| Địa bàn/dịch vụ | Phí trước hỗ trợ của F1/S1 | Phí của F2/S2 | Có thể nhận hỗ trợ P3? |
|---|---:|---:|---|
| Vùng N, tiêu chuẩn | 40.000đ | 25.000đ | Chỉ F1 có thể nhận |
| Vùng X, tiêu chuẩn | 60.000đ | 25.000đ | Không |
| Vùng N, nhanh | 70.000đ | 25.000đ | Không |

Phí 25.000đ của F2 không được gộp với F1 để dùng phần hỗ trợ P3 còn dư. Trong các ca đổi dịch vụ F1, F2 vẫn dùng dịch vụ tiêu chuẩn. Khi chưa biết địa chỉ hoặc dịch vụ, không coi phí bằng không và cũng không tuyên bố P3 chắc chắn được áp.

### 2.3. Thời gian và quyền xác nhận

Cả ba chương trình nhận giao dịch mới từ **09:00 đến trước 21:00 ngày 20/12/2026, múi giờ Asia/Ho_Chi_Minh**, theo thời điểm quyết định có thẩm quyền của cửa hàng. Khoảng hiệu lực là `[09:00, 21:00)`; đúng 09:00 được xét, đúng 21:00 không nhận quyền mới.

Một báo giá xem trước có hạn hai phút nhưng **không giữ hàng hoặc suất mã**. Tại điểm nhận đơn, cửa hàng kiểm tra lại phiên bản giỏ, quyền chương trình và tài nguyên. Đơn đã được chấp nhận có hạn trả tiền mười phút tính từ điểm nhận; bộ giá và quyền đã cam kết được bảo lưu tới hạn đó dù chương trình đóng nhận mới trong khoảng chờ.

Ví dụ đơn được nhận lúc 20:58 có thể trả tiền trước 21:08 nếu quyền giữ còn hiệu lực. Đây là chính sách mẫu được chốt rõ, không suy từ việc nút nhập mã vẫn còn hiển thị. Đúng hạn kết thúc được xem là hết hạn; ca tranh giữa thanh toán và hết hạn phải có thứ tự quyết định nhất quán.

## 3. Viết hợp đồng độc lập cho từng chương trình

### 3.1. P1 — Giảm trực tiếp hàng thời trang S1

P1 tự động giảm **10%** tiền trước chương trình của A và B. Không yêu cầu thành viên, không cần mã và không yêu cầu kênh ứng dụng. Không giới hạn số lượt trong dữ kiện bài này; tồn vật lý vẫn được kiểm tra riêng.

- Phạm vi hưởng: phần số lượng A/B hợp lệ của S1.
- Cơ sở: giá nền của đúng chào bán nhân số lượng, trước P2.
- D và C không hưởng P1.
- P1 được kết hợp với P2 và P3 theo thứ tự đã chốt.
- Tiền P1 thuộc dòng hưởng, không chia cho hàng ngoài phạm vi.

Với G1, A giảm 60.000đ, B giảm 40.000đ; P1 tổng cộng 100.000đ. Sau P1, tiền A là 540.000đ và B là 360.000đ.

### 3.2. P2 — Mã M100 cho thành viên trên ứng dụng

P2 giảm **100.000đ một lần cho một đơn đủ quyền**, không phải cho từng dòng hoặc từng kiện. Điều kiện tham gia gồm:

1. Khách có danh tính đã xác minh và trạng thái thành viên còn hoạt động tại điểm nhận đơn.
2. Kênh nhận đơn là ứng dụng chính thức, được xác định từ nguồn có thẩm quyền; tham số tự khai “app” không đủ.
3. Khách chọn mã M100 và mã còn hiệu lực.
4. Cơ sở xét ngưỡng là tiền hàng của S1 sau P1, trước P2, không gồm hàng S2 hay bất kỳ phí giao nào; cơ sở phải **từ 900.000đ**.
5. Chưa có quyền sử dụng xung đột của cùng khách trong chương trình; còn suất tổng thể để giữ tại điểm nhận.

Tập nhận P2 trùng tập góp ngưỡng trong bài: A, B và D của S1. Phân bổ 100.000đ theo tỷ trọng tiền sau P1 của các dòng đó. Nếu dữ liệu sau này tách tập góp và tập nhận thì phải tạo phiên bản luật mới; không được dùng kết quả bảng này cho một luật khác.

P2 có 100 suất toàn chương trình và tối đa một quyền đang giữ/đã dùng cho mỗi khách. Xem trước đủ điều kiện không đồng nghĩa còn suất tại lúc nhận đơn. Lượng suất đang giữ còn hiệu lực phải được tính cùng lượng đã dùng; chuyển từ giữ sang đã dùng không trừ thêm suất lần thứ hai.

Nếu khách đã xác nhận tổng có P2 nhưng điểm nhận không giữ được suất, **không âm thầm bỏ P2 rồi thu tổng cao hơn**. Trả kết quả chưa nhận đơn và báo giá mới để khách quyết định. Khi khách chủ động bỏ mã và xác nhận lại, đơn không dùng P2 có thể tiếp tục nếu các điều kiện khác hợp lệ.

### 3.3. P3 — Hỗ trợ phí giao S1

P3 tự động hỗ trợ tối đa **30.000đ phí của F1**, nếu:

- F1 dùng dịch vụ tiêu chuẩn và địa chỉ thuộc vùng N theo bản đồ vùng đã xác định.
- Tiền hàng S1 **sau P1 và P2** từ 800.000đ.
- Nhóm F1 có hàng và báo phí hợp lệ.

Số hỗ trợ bằng `min(30.000đ, phí F1 trước hỗ trợ)`. P3 không giảm tiền hàng, không làm phát sinh phí âm và không chuyển phần chưa dùng sang S2 hay thành tiền khách được nhận. P3 không có hạn mức suất riêng trong bài; không vì vậy mà bỏ qua kiểm tra khả năng giao.

Khách không đủ P2 vẫn có thể đủ P3. Với G1 của khách thường, tiền S1 sau P1 là 900.000đ nên P3 vẫn đạt ngưỡng. Vì thế quan hệ “P3 tính sau P2” không có nghĩa “chỉ được P3 nếu đã có P2”.

## 4. Chốt thứ tự và từ điển đầu ra của một lần đánh giá

### 4.1. Chuỗi tiền không vòng lặp

Một lần tính cho phiên bản giỏ phải đi theo chuỗi:

```text
Giá nền đúng chào bán × số lượng
→ P1 cho từng dòng A/B
→ Cơ sở ngưỡng P2 của S1 sau P1
→ Quyền P2 và số giảm phân bổ
→ Tiền S1 sau P1/P2 để xét ngưỡng P3
→ Báo phí từng nhóm giao
→ Hỗ trợ P3 cho F1
→ Tổng phải trả đầy đủ
```

P2 không dùng số tiền sau chính P2 để quyết định ngưỡng 900.000đ. P3 không dùng tổng đã cộng phí để xét 800.000đ. Tiền thanh toán bằng nguồn nào cũng không thay đổi các cơ sở này.

Thứ tự P1 → P2 → P3 là **quan hệ phụ thuộc phép tính**, không phải chính sách chỉ chọn một chương trình thắng. Cả ba được chồng trong tình huống mẫu, nhưng chỉ trên đúng phạm vi của chúng.

### 4.2. Các số tiền bắt buộc trả về

Ký hiệu `H1` là tiền hàng S1 trước ba chương trình; `g1` là giảm P1; `Q2 = H1 − g1` là cơ sở P2; `g2` là giảm P2 thực áp; `Q3 = Q2 − g2` là cơ sở P3. Với F1, `F1_gốc` là phí trước hỗ trợ, `g3` là hỗ trợ P3.

```text
Tiền hàng S1 cuối = Q3
Tiền hàng S2 cuối = tiền C vì không có giảm cho S2 trong bài
Phí F1 cuối = F1_gốc − g3
Phí F2 cuối = F2_gốc
Tổng phải trả = tiền hàng S1 cuối + tiền hàng S2 cuối
               + phí F1 cuối + phí F2 cuối
```

Mỗi dòng kết quả chương trình cần có mã/phiên bản luật, kết quả điều kiện, cơ sở tiền, tập đóng góp, tập hưởng, lý do và các quyền cần giữ. Không chỉ trả tổng `được giảm 230.000đ`, vì con số đó gộp 200.000đ giảm hàng và 30.000đ hỗ trợ phí có cách hoàn khác nhau.

Đầu ra cũng phải tách **đủ điều kiện theo dữ kiện** khỏi **đã có cam kết tài nguyên**. Bảng tính xem trước có thể trả “P2 đủ điều kiện, chưa giữ suất”; chỉ khi nhận đơn thành công mới trả quyền đã giữ kèm hạn và liên kết đơn.

### 4.3. Chưa biết khác không đủ điều kiện

Thành viên chưa kiểm tra được không phải khách không là thành viên. Địa chỉ chưa đủ không phải vùng ngoài N. Dịch vụ lấy phí lỗi không phải giao miễn phí. Các kết quả này phải ở trạng thái chưa xác định và chỉ rõ thông tin còn thiếu.

Không nhận một tổng được gọi là cuối cùng khi thành phần bắt buộc còn chưa rõ. Có thể cho khách xem tiền hàng đã biết, nhưng nhãn phải nói chưa gồm phần nào; không cho nút xác nhận tạo nghĩa vụ thu theo một tổng chỉ mang tính xem trước.

## 5. Sản phẩm mẫu: bảng quyết định từ giỏ gốc đến hoàn một phần

### 5.1. Tiền từng dòng và phân bổ P2

Giỏ G1 do khách K1 là thành viên hợp lệ đặt trên ứng dụng, chọn M100; F1 giao tiêu chuẩn tới vùng N. Thời điểm xét là 10:00, còn suất P2 và hàng. Chưa có lượt giữ/dùng của K1.

| Dòng | Lượng | Tiền trước P1 | Giảm P1 | Sau P1, trước P2 | Phân bổ P2 | Tiền hàng cuối |
|---|---:|---:|---:|---:|---:|---:|
| A/S1 | 2 | 600.000đ | 60.000đ | 540.000đ | 60.000đ | 480.000đ |
| B/S1 | 1 | 400.000đ | 40.000đ | 360.000đ | 40.000đ | 320.000đ |
| C/S2 | 1 | 200.000đ | 0đ | 200.000đ | 0đ | 200.000đ |
| **Tổng** | | **1.200.000đ** | **100.000đ** | **1.100.000đ** | **100.000đ** | **1.000.000đ** |

Q2 chỉ bằng 540.000 + 360.000 = **900.000đ**, không phải 1.100.000đ. P2 đạt đúng ngưỡng. Tỷ trọng A là 60%, B là 40%; C không thuộc tập nhận nên không được chia 100.000đ.

Sau P2, Q3 bằng 800.000đ, đạt đúng ngưỡng P3. F1 được hỗ trợ 30.000đ trên phí 40.000đ; F2 vẫn thu 25.000đ.

| Thành phần | Kết quả |
|---|---:|
| Tiền hàng S1 sau hai lớp giảm | 800.000đ |
| Tiền hàng S2 | 200.000đ |
| Phí F1 trước hỗ trợ | 40.000đ |
| Hỗ trợ P3 của F1 | 30.000đ |
| Phí F1 ròng | 10.000đ |
| Phí F2 ròng | 25.000đ |
| **Tổng phải trả khách xác nhận** | **1.035.000đ** |

Ba khoản giảm được giải thích riêng: P1 100.000đ tiền hàng, P2 100.000đ tiền hàng, P3 30.000đ phí giao. Tổng trước ba chương trình, với cùng biểu phí này, là 1.265.000đ. Lấy 1.265.000 − 230.000 khớp 1.035.000 nhưng phép đối chiếu đó **không thay** hồ sơ từng dòng và nhóm phí.

### 5.2. Quy tắc số lẻ khi dữ kiện không chia hết

Đồng tiền của bài dùng bước 1đ. Với khoản giảm cấp đơn, trước hết xác định tổng giảm nguyên đồng có thẩm quyền, rồi phân bổ theo tỷ trọng bằng phương pháp phần dư lớn nhất: lấy phần nguyên xuống của mỗi phần, chia các đồng còn lại theo phần dư giảm dần, đồng hạng theo mã dòng ổn định. Không dùng vị trí hiển thị.

G1 chia hết nên không có dư. Trong một ca mở rộng độc lập, tập nhận có giá trị 333.333đ và 666.667đ, tổng 1.000.000đ, phân bổ P2 100.000đ: các phần chính xác là 33.333,3đ và 66.666,7đ. Kết quả nguyên đồng là **33.333đ và 66.667đ**. Tổng vẫn 100.000đ; không làm tròn cả hai độc lập rồi bỏ qua đối chiếu.

Phần giảm của dòng nhiều chiếc tiếp tục được phân bổ xuống suất số lượng theo khóa ổn định và được lưu. Không sinh lại đồng dư khi trả chiếc thứ hai. Với A của G1, mỗi chiếc thực trả 240.000đ, không có lẻ.

### 5.3. Sản phẩm bàn giao đầu-cuối cho G1

Bộ đầu ra của ca này gồm hợp đồng P1–P3 ở mục 3, bảng R01–R12 ở mục 6, phân bổ ở mục 5.1 và bảng chuyển tiếp dưới đây. Mỗi bước dùng đúng D1/R1 và lưu phiên bản giỏ, luật, xác nhận tổng; không lấy một nhánh giỏ mới để sửa bước đã cam kết. Chọn nhánh thành công: K1 xác nhận G1 lúc 10:00, cửa hàng nhận D1 và giữ quyền mười phút; thanh toán được xác nhận thành công lúc 10:03; sau giao đủ, một A được chấp thuận trả, RF1 sau đó được xác nhận thành công. Trước đó chưa có khoản hoàn.

| Quy tắc | Given — dữ kiện trước bước | When — sự kiện | Then — đầu ra và bằng chứng bắt buộc |
|---|---|---|---|
| BT-01 — Xem trước | G1 đủ dữ kiện, K1 đủ quyền, F1 N/tiêu chuẩn | Tính bản báo giá V1 | P1=100.000đ; Q2=900.000đ; P2=100.000đ; Q3=800.000đ; P3=30.000đ; tổng 1.035.000đ. Trả phân bổ A/B/C và phí F1/F2, chưa ghi đã giữ suất |
| BT-02 — Cam kết | K1 xác nhận V1, hàng và suất vẫn đủ | R1 được quyết định nhận lúc 10:00 | Một D1, giữ 2 A+B+C và một quyền P2 đến trước 10:10; A/B/C thực trả 480.000/320.000/200.000đ, phí ròng 10.000/25.000đ; chưa có thu thực |
| BT-03 — Thu trong hạn | D1 còn hiệu lực, số phải trả 1.035.000đ | Nhận bằng chứng thanh toán thành công lúc 10:03 | Ghi một khoản thu đúng tham chiếu; chuyển quyền P2 từ giữ sang dùng, không trừ suất thêm. Bảo toàn phân bổ và tiếp tục thực hiện |
| BT-04 — Gửi lại | R1 đã có D1 và khoản thu ở BT-03 | Nhận lại cùng mã, cùng nội dung, hoặc sự kiện tiền lặp | Trả D1/trạng thái hiện tại; số đơn, lượng giữ, suất đã dùng và khoản thu không tăng. Cùng R1 đổi nội dung là xung đột chứ không sửa D1 |
| BT-05 — Nghĩa vụ hoàn | D1 đã giao đủ; một A được chấp thuận trả theo chính sách bảo lưu | Lập RF1 cho đúng một A | Một nghĩa vụ 240.000đ từ phân bổ gốc, không xét lại Q2/Q3. Phí 35.000đ không hoàn ở nhánh này; trước kết quả thực không hiển thị đã hoàn |
| BT-06 — Kết quả hoàn | RF1 đang chờ với cùng tham chiếu | Nhận thành công rồi nhận lại cùng kết quả | Tổng đã hoàn 240.000đ một lần, phần còn giữ 795.000đ; tổng đối chiếu 1.035.000đ. Không phục hồi lượt P2 hoặc tồn bán được chỉ từ callback |

**Vì sao chọn thiết kế này?**

1. **Tách Q2 và Q3:** Q2 sau P1 quyết định mã, Q3 sau cả P1/P2 quyết định phí. Lưu hai cơ sở giúp chỉ ra đúng bước gây chênh khi M100 bị bỏ, không chỉ thấy một tổng khác.
2. **Giữ phạm vi hàng và phí độc lập:** C/S2 không hưởng mã S1, F2 không hưởng hỗ trợ F1. Khi hủy riêng C/F2, hồ sơ cho ra 225.000đ mà không chia lại khoản giảm vào S2.
3. **Đánh dấu điểm tạo quyền:** báo giá không giữ tài nguyên; nhận đơn tạo cam kết thống nhất. Nhờ vậy bảng đủ điều kiện không bị hiểu thành quyền bán hai lần chiếc cuối hoặc suất cuối.
4. **Lưu phân bổ thay vì công thức hiện hành:** thực trả một A đã là 240.000đ; ngày xử lý trả hàng không được chọn lại chương trình. Khoản hoàn đang chờ vẫn chiếm quyền tiền, tránh hai lần xử lý cùng một phần.

**Nhánh ngoại lệ — chưa có phí F1:** ca này khởi tạo độc lập từ G1 chưa có đơn. Giả sử quyền khách/kênh đã được xác minh nhưng dịch vụ báo phí F1 lỗi. P1 và cơ sở tiền hàng có thể giải thích; tổng cuối và mức hỗ trợ P3 chưa thể chốt. Trả trạng thái cần kiểm tra phí, không gán phí 0đ, không nhận/thu 1.000.000đ tiền hàng như thể đó là tổng đầy đủ. Khi có phí hợp lệ, tạo báo giá cùng ngữ cảnh hiện hành; khách xác nhận tổng mới rồi mới xét nhận hàng/suất. Nếu phản hồi N cũ đến sau khi khách đổi sang X, phản hồi đó không được làm sống lại P3.

## 6. Lập bảng quyết định điều kiện trước bảng số tiền

### 6.1. Bảng phân xử thứ tự

Bảng dưới là thứ tự ưu tiên theo **điểm chặn**. Dấu “—” nghĩa là quyết định ở dòng đó chưa cần dùng trường này, không có nghĩa tự xác nhận đạt. Mọi nhánh đã nhận đơn đều phải bảo vệ đủ tồn và quyền tương ứng.

| Luật | Dữ kiện chính | Quyết định ưu đãi và giao dịch | Điều không được làm |
|---|---|---|---|
| R01 | Chào bán/lượng không hợp lệ hoặc không được công bố | Không nhận phần mua không hợp lệ; trả lỗi đúng dòng | Lấy giá sản phẩm cha hoặc tự đổi nhà bán để đủ điều kiện |
| R02 | Thiếu dữ kiện bắt buộc về quyền K1 hoặc phí cuối | Trả chưa xác định ở phạm vi thiếu; chưa nhận tổng cuối | Biến UNKNOWN thành FAIL hoặc 0đ |
| R03 | Ngoài khoảng nhận mới của cả ba chương trình | g1=g2=g3=0 cho giao dịch mới; cần tổng được xác nhận theo giá/biểu phí hiện hành | Áp quyền mới chỉ vì báo giá cũ còn trên màn hình |
| R04 | Trong giờ, dòng thuộc A/B S1 | P1 áp cho đúng lượng A/B; D và C không hưởng | Nhân giảm qua các dòng ngoài tập |
| R05 | P2 được chọn nhưng khách/kênh/mã hoặc Q2 không đạt | Nêu lý do P2; muốn tiếp tục không mã cần tổng và xác nhận mới | Coi P2 không đạt là P1/P3 cũng không đạt |
| R06 | P2 đủ điều kiện nhưng thiếu suất hoặc xung đột quyền của khách tại điểm nhận | Không nhận tổng có P2; trả báo giá mới hoặc chờ kiểm tra nếu chưa rõ | Thu tổng cao hơn bằng cách tự xóa mã |
| R07 | P2 đủ điều kiện và giữ được quyền cùng phần hàng | Cam kết g2=100.000đ một lần, phân bổ vào tập S1 | Trừ thêm một suất khi chuyển trạng thái đã trả tiền |
| R08 | Q3≥800.000đ, F1 vùng N/tiêu chuẩn, phí đã biết | g3=min(30.000đ, phí gốc F1) | Chuyển hỗ trợ thừa sang F2 hoặc làm phí âm |
| R09 | Q3<800.000đ hoặc F1 vùng/dịch vụ không thuộc P3 | g3=0; các chương trình khác vẫn theo kết quả riêng | Dùng tổng có C hoặc cộng phí để vượt ngưỡng |
| R10 | Có kết quả nhận đơn trước đó cho cùng mã và cùng nội dung | Trả liên kết/kết quả của đơn đó, theo trạng thái thật hiện tại | Tạo giữ hàng, lượt mã, đơn hoặc khoản thu mới |
| R11 | Cùng mã yêu cầu cũ nhưng đổi nội dung giỏ/tổng | Trả xung đột; yêu cầu ý định mới hợp lệ | Lấy quyền cũ áp cho phần tăng hoặc nhà bán khác |
| R12 | Đơn đã nhận, phát sinh hủy/trả hoặc tiền đến muộn | Xử lý vòng đời đơn và tiền lịch sử; không chạy lại như giỏ mới | Dùng bảng khuyến mãi hiện hành để xóa quyền đã cam kết |

R10/R11 là phân xử nhận diện yêu cầu trước khi tạo tác động mới; không phải bước chạy lại quyền hiện tại để phủ nhận một giao dịch đã tồn tại. R04–R09 là quan hệ tính trong một ý định mới. Khi chuyển bảng thành triển khai, phải bảo toàn sự khác biệt này.

### 6.2. Bảng tổ hợp điều kiện cho G1

Các dòng T01–T09 độc lập, đều trong giờ và đủ hàng. “Không P2” dưới đây là kết quả báo giá đã được khách biết và chấp nhận nếu muốn đặt; không có nghĩa được phép tự thay một xác nhận có P2.

| Ca | Thành viên | Kênh | M100 được chọn/đủ quyền | Vùng/dịch vụ F1 | Kết quả P1 | Kết quả P2 | Kết quả P3 |
|---|---|---|---|---|---|---|---|
| T01 | Có | Ứng dụng | Có, còn suất | N/tiêu chuẩn | Áp | Áp | Áp |
| T02 | Không | Ứng dụng | Không đủ quyền | N/tiêu chuẩn | Áp | Không | Áp |
| T03 | Có | Website | Không đúng kênh | N/tiêu chuẩn | Áp | Không | Áp |
| T04 | Có | Ứng dụng | Khách không chọn | N/tiêu chuẩn | Áp | Không | Áp |
| T05 | Có | Ứng dụng | Có, còn suất | X/tiêu chuẩn | Áp | Áp | Không |
| T06 | Có | Ứng dụng | Có, còn suất | N/nhanh | Áp | Áp | Không |
| T07 | Chưa kiểm tra được | Ứng dụng | Chưa xác định | N/tiêu chuẩn | Tính được | Chưa xác định | Chưa chốt vì Q3 phụ thuộc P2 |
| T08 | Có | Ứng dụng | Có, còn suất | Chưa biết | Tính được | Đủ điều kiện xem trước | Chưa xác định |
| T09 | Có | Ứng dụng | Suất cuối mất tại điểm nhận | N/tiêu chuẩn | Có báo giá | Không cam kết được | Tính lại trên phương án được đề nghị, chưa nhận đơn |

T07 cho thấy không thể cứ tính P3 như P2 không tồn tại rồi gọi đó là tổng cuối. Với giỏ khác, có hoặc không P2 có thể làm Q3 đi qua ngưỡng P3; phải giữ quan hệ phụ thuộc, không chỉ điền các cột riêng rẽ.

## 7. Mở rộng sang bảng số tiền có thể tái hiện

### 7.1. Các nhánh giỏ độc lập

Mỗi dòng dưới khởi tạo lại dữ liệu. Trừ khi ghi khác, khách đủ P2, mã được chọn, thời điểm 10:00, còn suất, F1 vùng N/tiêu chuẩn. Chưa tạo đơn hoặc thu tiền chỉ vì bảng đã tính xong.

| Ca | Giỏ/điều kiện thay đổi | Giảm P1 | Q2 | Giảm P2 | Q3 | Hỗ trợ P3 | Tổng phải trả |
|---|---|---:|---:|---:|---:|---:|---:|
| M01 | 2 A + B + C, cơ sở | 100.000đ | 900.000đ | 100.000đ | 800.000đ | 30.000đ | **1.035.000đ** |
| M02 | G1 nhưng khách không đủ P2, chấp nhận không mã | 100.000đ | 900.000đ | 0đ | 900.000đ | 30.000đ | **1.135.000đ** |
| M03 | A + B + C | 70.000đ | 630.000đ | 0đ | 630.000đ | 0đ | **895.000đ** |
| M04 | 2 A + C, bỏ B | 60.000đ | 540.000đ | 0đ | 540.000đ | 0đ | **805.000đ** |
| M05 | 3 B + C | 120.000đ | 1.080.000đ | 100.000đ | 980.000đ | 30.000đ | **1.215.000đ** |
| M06 | 2 A + B, không có C/F2 | 100.000đ | 900.000đ | 100.000đ | 800.000đ | 30.000đ | **810.000đ** |
| M07 | G1 nhưng F1 vùng X/tiêu chuẩn | 100.000đ | 900.000đ | 100.000đ | 800.000đ | 0đ | **1.085.000đ** |
| M08 | G1 nhưng F1 vùng N/nhanh | 100.000đ | 900.000đ | 100.000đ | 800.000đ | 0đ | **1.095.000đ** |
| M09 | 2 D + C | 0đ | 1.000.000đ | 100.000đ | 900.000đ | 30.000đ | **1.135.000đ** |

M03 có tổng tiền hàng trước giảm là 900.000đ nhưng Q2 chỉ 630.000đ; không được dùng tổng nhìn thấy để cho M100. M09 có P2 và P3 mà không có P1 vì D không thuộc P1; ba chương trình cùng hoạt động không đòi cả ba phải cùng hiện trong mọi đơn.

Giải thích M03: tiền A 270.000đ + B 360.000đ + C 200.000đ = 830.000đ; cộng 40.000đ + 25.000đ phí thành 895.000đ. M07 chỉ đổi phí F1 từ 10.000đ ròng sang 60.000đ, nên tăng 50.000đ so với M01. M08 tăng 60.000đ vì F1 ròng là 70.000đ.

### 7.2. Các biên tiền và thời gian không nên bỏ qua

Tạo bộ độc lập cho phép cung cấp cơ sở Q2 bằng cách thay tập hàng/giá thử nghiệm đã ghi rõ; không giả rằng mọi số tiền biên đều có thể tạo bằng số lượng nguyên của bốn SKU chính.

| Điểm kiểm | Đầu vào độc lập | Kỳ vọng |
|---|---|---|
| Ngưỡng P2 | Q2=899.999đ; các quyền khác đạt | Không P2 |
| Ngưỡng P2 | Q2=900.000đ; các quyền khác đạt và giữ được suất | P2=100.000đ |
| Ngưỡng P2 | Q2=900.001đ; các quyền khác đạt và giữ được suất | P2=100.000đ, phân bổ bảo toàn tổng |
| Ngưỡng P3 | Q3=799.999đ; đúng vùng/dịch vụ | Không hỗ trợ |
| Ngưỡng P3 | Q3=800.000đ; đúng vùng/dịch vụ | Hỗ trợ min(30.000đ, phí F1) |
| Trần phí P3 | Phí F1=20.000đ, Q3 đủ | Hỗ trợ 20.000đ, phí F1 ròng 0đ |
| Trần phí P3 | Phí F1=30.001đ, Q3 đủ | Hỗ trợ 30.000đ, phí F1 ròng 1đ |
| Bắt đầu nhận mới | Quyết định đúng 09:00 | Có thể xét cả ba |
| Kết thúc nhận mới | Quyết định đúng 21:00, chưa có quyền cũ | Không nhận quyền mới |
| Quyền trước đóng | Đơn nhận 20:58, tiền xác nhận 21:03, còn hạn | Giữ bộ quyền đã nhận, không tự tính lại bằng giá ngoài chương trình |

Không xê dịch ngưỡng để “làm tròn cho dễ đạt”. Nếu cơ sở chưa được lượng hóa theo hợp đồng tiền thì cần chốt phép làm tròn trước, không để các màn hình tự so sánh các con số khác nhau.

## 8. Từ bảng xem trước đến nhận đơn có quyền thật

### 8.1. Tách bốn thời điểm

1. **Khám phá:** trang sản phẩm giới thiệu chương trình và điều kiện; chưa có quyền giữ.
2. **Báo giá giỏ:** tính cho đúng khách, phiên bản giỏ, địa chỉ và lựa chọn dịch vụ; nêu hạn và phần chưa rõ.
3. **Nhận đơn:** đối chiếu xác nhận, quyết định nhận lượng hàng và giữ quyền P2 trong một kết quả nghiệp vụ nhất quán.
4. **Thanh toán/thực hiện:** ghi bằng chứng tiền và thực hiện quyền của đơn đã nhận, không biến mỗi thông báo thành lần đặt mới.

Với G1, kết quả nhận D1 phải gắn mã yêu cầu đặt R1, bản xác nhận tổng 1.035.000đ, 2 A + B + C, quyền P2 của K1, hạn trả tiền và phân bổ đã chốt. Không đủ chỉ lưu “đã dùng M100” vì khi hủy một chiếc không biết khoản giảm thuộc về phần nào.

### 8.2. Cuộc đua hàng cuối và suất cuối

Ca độc lập C1 có tồn A khả dụng đúng hai chiếc và P2 còn đúng một suất. Hai khách đủ quyền đồng thời gửi giỏ G1. Cả hai màn hình đều có thể từng thấy đủ hàng/đủ mã, nhưng kết quả cuối chỉ có tối đa một đơn được chấp nhận đủ G1 với P2.

Chính sách nhận trong bài là **nguyên giỏ**: nếu thiếu bất kỳ dòng hàng nào hoặc quyền ưu đãi của tổng đã xác nhận thì không nhận đơn đó. Việc chuẩn bị giữ từng phần không được để lại A, B, C hay suất mã treo khi toàn ý định không được nhận. Khách thua có thể được đề nghị phương án mới, nhưng hệ thống không tự đặt phương án đó.

Không được suy “P2 hết suất” thành “A hết hàng”; đây là hai tài nguyên độc lập. Trong ca C2 khác, A còn nhiều nhưng chỉ một suất mã: một khách có thể phải xác nhận mua không mã dù hàng vẫn còn. Trong ca C3, mã còn nhiều nhưng A hết: có mã không tạo ra hàng để giao.

```mermaid
flowchart TD
    A["Nhận ý định đặt và mã yêu cầu"] --> B{"Đã có cùng mã?"}
    B -->|"Có"| C{"Cùng nội dung?"}
    C -->|"Có"| D["Trả đơn và trạng thái thật đã có"]
    C -->|"Không"| E["Từ chối xung đột nội dung"]
    B -->|"Chưa"| F["Xác minh giỏ, khách, kênh, thời gian và nhóm giao"]
    F --> G{"Đủ dữ kiện và tổng còn đúng xác nhận?"}
    G -->|"Không"| H["Chưa nhận; giải thích và đề nghị xác nhận mới"]
    G -->|"Có"| I["Tính P1, quyền P2, Q3 và P3"]
    I --> J{"Nhận được đủ hàng và quyền P2 đã xác nhận?"}
    J -->|"Không"| K["Kết thúc chuẩn bị; không để giữ treo"]
    K --> H
    J -->|"Có"| L["Nhận một đơn, lưu phân bổ và hạn quyền"]
    L --> M["Theo dõi trả tiền và thực hiện theo đơn đã nhận"]
    M --> N["Hủy hoặc trả: dùng dòng, lượng và tiền lịch sử"]
```

Sơ đồ mô tả bất biến nghiệp vụ, không ép một công nghệ khóa cụ thể. Tiêu chí nghiệm thu phải chứng minh kết quả quan sát được: tổng lượng cam kết không vượt tồn và một suất không có hai chủ sở hữu đồng thời.

### 8.3. Gửi lại, thay giỏ và phản hồi cũ

Nếu R1 đã tạo D1 nhưng khách mất kết nối, gửi lại cùng R1/cùng nội dung trả D1, không tạo đơn mới. Trạng thái trả về phản ánh thực tế hiện tại: D1 có thể đang chờ tiền, đã trả tiền hoặc đã hết hạn; không nói “mới đặt thành công” cho một đơn đã hủy.

Nếu khách đổi 2 A thành 3 A hoặc đổi dịch vụ F1, đó không còn cùng nội dung R1. Mã cũ phải bị phát hiện xung đột, không dùng lại quyền một suất để bao phần tăng. Báo giá mới gắn phiên bản giỏ mới; phản hồi tính cho địa chỉ N cũ tới sau địa chỉ X mới không được ghi đè tổng hiện hành.

Một lần bấm gửi lại cũng không gia hạn hai phút báo giá hay mười phút quyền giữ. Quyền có hạn phải theo thời điểm gốc, trừ khi có nghiệp vụ gia hạn riêng được định nghĩa và kiểm tra tài nguyên lại.

## 9. Trả tiền, hết hạn và hoàn một phần không chạy lại ba chương trình

### 9.1. Vòng đời quyền P2

| Sự kiện | Hàng/quyền P2 | Tiền và thông tin cho khách |
|---|---|---|
| Nhận D1, chưa trả tiền | Giữ hàng và một suất P2 còn hạn | Có nghĩa vụ 1.035.000đ, chưa gọi là đã thu |
| Thanh toán thành công trong hạn | Chuyển quyền giữ sang quyền đã dùng, không trừ thêm suất | Ghi một khoản thu thực có tham chiếu |
| Một lần thanh toán bị từ chối chắc chắn nhưng D1 còn hạn | D1 có thể tiếp tục chờ/thử lại trong hạn gốc | Không nói đã trả; không tạo đơn mới chỉ để thử lại |
| Đơn kết thúc do hết hạn/chủ động hủy khi chưa thanh toán | Kết thúc quyền giữ đúng một lần | Nếu chưa có tiền thực thì không tạo khoản hoàn tưởng tượng |
| Đơn đã kết thúc rồi mới nhận tiền | Không phục hồi đơn, không giữ hàng hoặc suất lại | Ghi tiền thực đến, tạo/theo dõi nghĩa vụ hoàn tương ứng một lần |
| Hủy toàn đơn đã trả trước khi thực hiện, theo chính sách mẫu | Khôi phục một lượt P2 sau quyết định hủy toàn bộ; chống phục hồi lặp | Theo dõi nghĩa vụ hoàn riêng; hoàn đang chờ không được báo thành công |
| Hủy một phần hoặc trả sau giao | Không khôi phục lượt P2 | Khoản hoàn bám dòng/lượng và chính sách lịch sử |

Việc khôi phục lượt là quyết định của chương trình, không suy từ callback hoàn tiền. Callback đến hai lần không tạo thêm lượt, cũng không làm hàng trả tự trở thành tồn bán được. Hàng đã giao muốn nhận lại cần quy trình kiểm tra riêng.

### 9.2. Nhánh F1: trả một A sau giao

D1 cơ sở đã thu đủ 1.035.000đ và giao đủ. Chính sách sau mua của ca mẫu cho phép trả một A, **bảo lưu ưu đãi của hàng giữ lại**, không hoàn các phí giao đã thực hiện và không thu hồi giá trị ưu đãi như một khoản phạt. Chưa có lần hoàn nào trước đó.

Mỗi A có giá nền 300.000đ, P1 30.000đ, phần P2 30.000đ, thực trả **240.000đ**. Khi chấp thuận trả một A:

| Khoản đối chiếu | Giá trị |
|---|---:|
| Nghĩa vụ hoàn tiền hàng A | 240.000đ |
| Tiền A còn giữ | 240.000đ |
| Tiền B còn giữ | 320.000đ |
| Tiền C còn giữ | 200.000đ |
| Phí F1/F2 không hoàn trong nhánh đã giao | 10.000đ + 25.000đ |
| Tiền còn giữ sau hoàn thành công | 795.000đ |
| **Đã hoàn + còn giữ** | **240.000đ + 795.000đ = 1.035.000đ** |

Không lấy giỏ chỉ còn A+B+C để xét lại Q2=630.000đ rồi xóa P2/P3 của đơn cũ. Nếu đây là giỏ mới, P2 không đạt và Q3 mới cũng là 630.000đ; còn 560.000đ là thực trả lịch sử phần hàng S1 đang giữ sau hoàn, không phải một cơ sở để chạy lại ngưỡng. Các số này thuộc những quyết định khác nhau.

Nếu sau đó B cũng được chấp thuận trả, nghĩa vụ bổ sung là 320.000đ. Hoàn lũy kế thành công là 560.000đ; phần còn giữ là A 240.000đ + C 200.000đ + phí 35.000đ =475.000đ. Hai phép đối chiếu cùng bám phân bổ gốc, không chia lại 100.000đ mã trên các dòng còn lại.

Một yêu cầu hoàn RF1 đang chờ hoặc chưa rõ kết quả vẫn chiếm quyền tiền 240.000đ của nghĩa vụ đó. Không gửi một nghĩa vụ độc lập thứ hai chỉ vì lần đầu timeout. Kết quả thành công đến lặp chỉ cập nhật cùng tham chiếu, không tăng lũy kế.

### 9.3. Các nhánh hủy độc lập

Hai ca dưới khởi tạo từ D1 đã trả tiền nhưng chưa bàn giao hàng, **không nối tiếp nhánh trả hàng trên**. Chính sách mẫu bảo lưu ưu đãi phần còn lại khi cửa hàng hủy một phần và hoàn phí của nhóm giao bị hủy hoàn toàn trước thực hiện.

- **F2 — Hủy riêng C và toàn F2:** hoàn tiền C 200.000đ và phí F2 25.000đ, tổng 225.000đ. Phần S1 giữ nguyên 810.000đ. Không chuyển giảm P2 từ C vì C vốn không nhận P2.
- **F3 — Hủy toàn bộ S1/F1, S2 tiếp tục:** hoàn 800.000đ tiền hàng S1 và 10.000đ phí F1 thực trả, tổng 810.000đ. S2 còn 225.000đ. Không hoàn 40.000đ phí F1 gốc vì khách chỉ trả ròng 10.000đ.

F3 không phải hủy toàn đơn do C vẫn tiếp tục, nên theo luật vòng đời P2 ở mục 9.1, không tự khôi phục lượt. Nếu muốn khôi phục trong trường hợp này, đó là thay đổi chính sách cần được nêu rõ, không suy từ việc mọi dòng hưởng P2 đã bị hủy.

Thanh toán và vận chuyển chỉ được dùng ở đây tại các điểm thay đổi cam kết hoặc tiền của khách. Lệnh chặn giao gửi đi không đồng nghĩa hàng đã được thu hồi; yêu cầu hoàn gửi đi không đồng nghĩa khách đã nhận tiền.

## 10. Gói bằng chứng và tiêu chí nghiệm thu

Gói bàn giao nên chứa một bản chính sách có phiên bản, dữ liệu khởi tạo từng ca, bảng kỳ vọng, hồ sơ tính dòng và kết quả quan sát. Không dùng ảnh chụp một tổng cuối để thay cho bằng chứng về lượt giữ, phân bổ hoặc tiền thực tế.

1. **Đúng chào bán:** đổi từ A/S1 sang biến thể khác hoặc nhà bán khác không giữ quyền P1/P2 nếu không có luật tương ứng.
2. **Đúng tập ngưỡng:** M03 không được P2 dù tổng tiền hàng trước giảm là 900.000đ; C không góp Q2.
3. **Đúng thứ tự:** G1 dùng Q2=900.000đ và Q3=800.000đ; không lấy cùng một tổng để xét cả hai chương trình.
4. **Chồng có quyền:** T01 nhận cả ba; T02/T03 vẫn có P1/P3; M09 có P2/P3 không có P1.
5. **Không nhân trần:** P2 chỉ giảm 100.000đ cho một đơn; tách A thành hai dòng không tạo hai mức giảm cố định.
6. **Đúng nhóm phí:** P3 không giảm F2; phí F1 thấp hơn 30.000đ không tạo âm hoặc khoản hỗ trợ bằng tiền mặt.
7. **Biên tiền:** các bộ Q2/Q3 dưới, bằng và trên ngưỡng cho kết quả đúng dấu bằng đã chốt.
8. **Biên giờ:** đúng 09:00 được xét, đúng 21:00 không nhận quyền mới; đơn nhận trước đóng được bảo lưu theo hạn riêng.
9. **Thiếu dữ kiện:** thành viên chưa rõ hoặc phí chưa có không tạo tổng cuối mặc định; lý do thiếu và phần tiền đã biết tách rõ.
10. **Còn suất không phải đã giữ:** hai người thấy suất cuối chỉ có tối đa một quyền P2 được giữ; không bán vượt lượng hàng cuối.
11. **Nguyên giỏ:** khi một phần không nhận được, không để tồn hoặc suất của ý định thất bại bị giữ treo.
12. **Xác nhận thay đổi:** hết suất mã hoặc đổi N sang X không tự thu tổng mới; khách nhận báo giá khác và phải xác nhận lại.
13. **Gửi lại cùng nội dung:** trả cùng D1 và trạng thái thật, không tăng số đơn, hàng giữ, lượt mã hay tiền thu.
14. **Gửi lại khác nội dung:** trả xung đột, không dùng quyền R1 cho giỏ tăng lượng hoặc đổi nhà bán.
15. **Phản hồi cũ:** tính cho địa chỉ/giỏ cũ không ghi đè bản hiện hành và không làm P3 được áp sai vùng.
16. **Sau mua:** F1 hoàn một A đúng 240.000đ theo lịch sử, không truy thu P2/P3 bằng giỏ mới; F2/F3 hoàn đúng phí ròng.
17. **Không hoàn trùng:** RF1 chưa rõ rồi nhận thành công lặp vẫn chỉ là một nghĩa vụ và một kết quả 240.000đ; khoản đang xử lý được tính vào quyền chưa giải phóng.
18. **Bảo toàn tổng:** tổng phân bổ từng ưu đãi khớp số giảm được nhận; tổng đã hoàn, nghĩa vụ đang xử lý và phần quyền còn lại không vượt tiền thực thu của phạm vi tương ứng.

Với mỗi ca đồng thời, lưu đầu vào của hai yêu cầu, thứ tự quyết định hoặc bằng chứng tương đương, kết quả của cả hai và số dư hàng/quyền sau cùng. Chỉ có ảnh “khách A đặt thành công” chưa chứng minh khách B không cũng giữ cùng suất.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả quan sát được | Cách sửa đặc tả |
|---|---|---|
| Ba cột chương trình Có/Không nhưng không có cơ sở tiền | Hai đội triển khai dùng hai ngưỡng khác nhau | Lưu Q2, Q3, phạm vi và thứ tự của từng quyết định |
| Cùng chạy nghĩa là cả ba phải cùng được áp | Từ chối sai P3 của khách không đủ P2 | Xét độc lập quyền, giữ đúng quan hệ phụ thuộc phép tính |
| Tổng đơn có S2 làm đủ mã của S1 | Khách được giảm sai phạm vi | Xây tập góp ngưỡng theo nhà bán/chào bán trước cộng |
| Nhãn ứng dụng hoặc thành viên do khách tự khai | Sai quyền tham gia, có thể vượt giới hạn khách | Chỉ rõ nguồn bằng chứng, mốc chốt và UNKNOWN |
| Chỉ so giá trị giảm, bỏ qua quyền kết hợp | Áp các lớp không được phép hoặc giảm lặp | Khóa ma trận kết hợp cùng phiên bản của hợp đồng |
| Trần hỗ trợ phí áp một lần cho mọi kiện rồi chia tùy ý | Giảm sai F2 và hoàn sai phí khi hủy nhóm | Gắn P3 với F1 và phí ròng đã xác nhận |
| Báo giá đủ quyền được coi là đã giữ suất | Hai đơn cùng dùng lượt cuối | Chốt tài nguyên ở điểm nhận và lưu vòng đời quyền |
| Gửi lại tự tạo ý định mới hoặc gia hạn quyền | Nhân đôi đơn, giữ, thu và kéo dài suất vô hạn | Nối cùng mã/nội dung, giữ hạn gốc và phát hiện xung đột |
| Tổng thay đổi thì tự bỏ mã để đặt tiếp | Thu vượt số khách đã đồng ý | Trả báo giá mới và yêu cầu xác nhận có ý nghĩa |
| Sau trả hàng chạy lại ba chương trình như giỏ mới | Hoàn thiếu, truy thu ưu đãi trái chính sách mẫu | Dùng dòng/lượng, phân bổ và chính sách lịch sử |
| Hoàn phí gốc thay phí ròng khách đã trả | Hoàn vượt tiền của thành phần phí | Lưu nguồn giảm phí và số phí thực trả theo nhóm |
| Timeout hoàn là bằng chứng thất bại | Tạo lần hoàn thứ hai khi lần trước vẫn có thể thành công | Theo dõi nghĩa vụ, tham chiếu và trạng thái chưa rõ; đối soát trước tác động mới |

## Bài thực hành

### Bài 1. Lập bảng quyết định cho giỏ trộn không phải G1

Dùng đúng ba hợp đồng của bài. Một thành viên hợp lệ trên ứng dụng chọn M100 lúc 10:00; còn đủ tồn và suất. Giỏ có **1 A + 1 B + 1 D + 1 C**. F1 giao tiêu chuẩn vùng N, phí gốc 40.000đ; F2 phí 25.000đ. Không có khoản thu hoặc hoàn trước đó.

1. Xác định tập hưởng P1, tập góp/nhận P2 và cơ sở P3.
2. Tính P1, Q2, P2, Q3, P3 và tổng phải trả.
3. Phân bổ P2 xuống A/B/D theo quy tắc phần dư lớn nhất, đồng hạng theo A rồi B rồi D. Tính thực trả mỗi dòng và chứng minh tổng.
4. Lập ba dòng bảng quyết định: dữ kiện đầy đủ; thành viên chưa kiểm tra được; địa chỉ chưa biết. Nêu rõ trường hợp nào chưa được gọi là tổng cuối.

<details>
<summary>Hướng tự đối chiếu Bài 1</summary>

1. P1 hưởng A và B. P2 góp/nhận A, B, D của S1; C/S2 bị loại. P3 xét tiền S1 sau hai lớp giảm và chỉ giảm phí F1.
2. P1 là 30.000đ cho A, 40.000đ cho B, tổng 70.000đ. Q2=270.000+360.000+500.000=1.130.000đ, P2=100.000đ. Q3=1.030.000đ nên P3=30.000đ. Tiền hàng toàn giỏ=1.030.000+200.000=1.230.000đ; phí ròng=10.000+25.000=35.000đ; tổng **1.265.000đ**.
3. Các phần P2 chính xác xấp xỉ A 23.893,805đ, B 31.858,407đ, D 44.247,788đ. Sau lấy nguyên xuống còn hai đồng; A và D nhận. Kết quả P2: A **23.894đ**, B **31.858đ**, D **44.248đ**; tổng 100.000đ. Thực trả A **246.106đ**, B **328.142đ**, D **455.752đ**, C **200.000đ**; tổng hàng 1.230.000đ. C không nhận đồng dư.
4. Đủ dữ kiện: có thể đưa tổng cuối 1.265.000đ vào xác nhận, nhưng quyền tài nguyên chỉ có sau nhận. Thành viên chưa rõ: P2 chưa xác định; không dùng giá không mã để tự nhận. Địa chỉ chưa biết: tiền hàng có thể tính, phí/P3 chưa chốt; không gọi tổng chỉ gồm hàng là cuối cùng. Mỗi nhánh phải gắn phiên bản giỏ và dữ kiện tương ứng.

</details>

### Bài 2. Thay giỏ trước nhận khác trả hàng sau mua

Khởi tạo từ G1 cơ sở. Xét **hai nhánh độc lập**:

- Nhánh A: chưa có đơn, khách bỏ một A, còn A+B+C; vẫn chọn M100, F1 N/tiêu chuẩn, phí như cũ.
- Nhánh B: D1 đã nhận, thu đủ 1.035.000đ, giao đủ; khách được chấp thuận trả một A. Chính sách bảo lưu ưu đãi phần giữ và không hoàn phí giao đã thực hiện như mục 9.2.

1. Tính Q2, P2, Q3, P3 và tổng báo giá mới của nhánh A. Điều gì cần xảy ra trước khi đặt?
2. Tính nghĩa vụ hoàn và phần tiền giữ lại của nhánh B. Vì sao không dùng kết quả nhánh A để tính hoàn?
3. Nhánh B đã có RF1 240.000đ chưa rõ kết quả; khách bấm lại cùng yêu cầu. Sau đó bên thanh toán gửi hai xác nhận thành công cùng tham chiếu. Kết quả tiền và quyền yêu cầu phải thế nào?
4. Nếu hủy riêng C/F2 trước giao từ D1 gốc, số hoàn là bao nhiêu? Không nối ca này sau nhánh B.

<details>
<summary>Hướng tự đối chiếu Bài 2</summary>

1. P1 cho A/B còn 70.000đ; Q2=630.000đ, P2=0. Q3=630.000đ, P3=0. Tiền hàng 830.000đ, phí 65.000đ, tổng mới **895.000đ**. Mã không đạt và tổng mới phải được giải thích, khách quyết định bỏ mã/xác nhận phương án mới; không dùng xác nhận cũ để đặt.
2. Một A của D1 thực trả **240.000đ** nên nghĩa vụ hoàn là 240.000đ, phần giữ **795.000đ**. Hai nhánh dùng hai hợp đồng thời điểm khác nhau: giỏ mới phải xét lại quyền hiện hành; đơn cũ theo chính sách bảo lưu và phân bổ đã chấp nhận. Chênh giữa 1.035.000đ và 895.000đ không phải tiền hoàn của một A.
3. Cùng yêu cầu nối vào cùng RF1, không tạo nghĩa vụ thứ hai. Trước xác nhận chưa báo đã hoàn; quyền 240.000đ đang được xử lý không được dùng lại cho hoàn khác. Sau xác nhận, tổng hoàn thành công chỉ **240.000đ**; thông báo lặp không tăng lũy kế. Số lượng trả một A cũng không nhân đôi.
4. Hoàn C 200.000đ cộng phí F2 ròng 25.000đ, tổng **225.000đ**. Phần S1 còn 810.000đ. P2 vẫn theo S1; không phân bổ lại giảm sang C và không tự khôi phục lượt theo một ca chỉ hủy phần đơn.

</details>

### Bài 3. Thiết kế bằng chứng cho suất cuối và giờ đóng

Mỗi ca sau độc lập, dùng giỏ G1 và tổng đã xác nhận 1.035.000đ nếu đủ quyền:

- C-A: 20:57, hai khách thành viên khác nhau cùng đặt; A chỉ còn hai chiếc, P2 chỉ còn một suất, B/C đủ. Cửa hàng nhận nguyên giỏ.
- C-B: D1 của K1 nhận lúc 20:58, hạn quyền 21:08, đã thu thành công lúc 21:03; 21:05 khách gửi lại R1 cùng nội dung.
- C-C: ý định mới chưa được nhận tới đúng 21:00; giao diện vẫn hiện ba chương trình và báo giá tính lúc 20:59.
- C-D: D1 chờ tiền tới hạn, hết hạn và hủy có thẩm quyền tại 21:08; sau đó mới nhận bằng chứng tiền thực thu 1.035.000đ. Sự kiện tiền bị gửi hai lần.

1. Với từng ca, viết kết quả nhận/không nhận, hàng giữ, quyền P2 và nghĩa vụ tiền cần quan sát.
2. Nêu ít nhất bốn bằng chứng đủ mạnh hơn ảnh tổng tiền của một khách.
3. R1 được gửi lại nhưng đổi thành 3 A+B+C thì xử lý thế nào? Có được coi là mua thêm bằng suất P2 của D1 không?

<details>
<summary>Hướng tự đối chiếu Bài 3</summary>

1. C-A: tối đa một đơn nhận đủ G1 và một suất P2; ý định thua không để giữ hàng/suất treo, không được thu tổng tự bỏ mã. C-B: D1 giữ đúng bộ quyền và một khoản thu 1.035.000đ; gửi lại R1 trả D1 theo trạng thái hiện tại, không tạo giữ/thu/lượt mới dù đã qua giờ đóng nhận mới. C-C: không nhận quyền mới chỉ vì dữ liệu giao diện cũ; cần báo giá hiện hành và xác nhận phù hợp. C-D: đơn không sống lại, hàng/suất đã kết thúc không được giữ lại lần hai; ghi một khoản tiền thực đến và theo dõi một nghĩa vụ hoàn **1.035.000đ** cho khoản thu đến muộn. Chưa xác nhận hoàn thành công không báo đã hoàn; sự kiện lặp không tăng thu hoặc hoàn.
2. Bằng chứng gồm định danh/nội dung hai yêu cầu; phiên bản giỏ và xác nhận tổng; kết quả có thẩm quyền của cả hai khách; số dư tồn và chủ sở hữu quyền P2 sau cuộc đua; hạn gốc và chuyển trạng thái; tham chiếu khoản thu/hoàn cùng lũy kế; phân bổ từng dòng/nhóm phí. Có thể chọn ít nhất bốn nhưng phải đủ để kiểm bất biến đang xét.
3. Cùng R1 khác nội dung là xung đột. Không dùng quyền cũ bao thêm A, không sửa tổng D1 hoặc tự gia hạn suất. Nếu khách muốn mua thêm cần một ý định mới theo điều kiện hiện hành; giới hạn một quyền của K1 vẫn phải được bảo vệ.

</details>

### Bài 4. Thiết kế ba chương trình cho một bộ dữ liệu mới

Đây là cửa hàng và ca độc lập, không dùng P1–P3/M100 của các mục trước. Nhà bán S1 có E giá 200.000đ/chiếc và F giá 300.000đ/chiếc; S2 có G giá 150.000đ/chiếc. Giỏ V1 gồm 2 E + F + G; hai nhóm đều giao tiêu chuẩn tới vùng N. Giá cuối theo cơ sở mẫu, không cộng thuế khác. Khách đã được xác minh đủ quyền, kênh hợp lệ, giờ còn hiệu lực, tồn và suất đủ. Ba chương trình được phép kết hợp theo thứ tự sau:

- L1 giảm 20% chỉ tiền E, không có trần riêng.
- L2 giảm cố định 60.000đ một lần nếu tiền S1 sau L1 từ 500.000đ; chỉ E/F góp và nhận giảm, phân bổ theo tỷ trọng bằng phần dư lớn nhất, bước 1đ; suất tiền hai E chia bằng nhau nếu chia hết.
- L3 giảm tối đa 15.000đ phí S1 nếu tiền S1 sau L1/L2 từ 450.000đ và giao tiêu chuẩn vùng N. Phí gốc S1 25.000đ, S2 20.000đ; L3 không giảm phí S2.

Báo giá chưa giữ tài nguyên. Nhận nguyên giỏ và tổng đã xác nhận mới giữ hàng/suất; không được âm thầm xóa L2. Sau giao đủ, chính sách cho trả một E, bảo lưu ưu đãi phần giữ, không hoàn phí đã thực hiện và không khôi phục lượt L2 khi trả một phần. Chưa có hoàn trước đó.

1. Lập bảng quyết định ba dòng cho L2: cơ sở dưới ngưỡng, cơ sở đạt và còn suất, cơ sở đạt nhưng mất suất lúc nhận. Phân biệt kết quả xem trước và kết quả nhận đơn.
2. Tính L1, cơ sở L2, L2, cơ sở L3, L3 và tổng V1. Phân bổ L2 vào E/F rồi tính thực trả từng dòng.
3. Nhánh A độc lập: trước nhận đơn, khách bỏ một E. Tính tổng mới và điều kiện xác nhận lại.
4. Nhánh B độc lập: đơn V1 đã thu đủ/giao đủ rồi được chấp thuận trả một E. Tính nghĩa vụ hoàn, phần giữ và giải thích vì sao không lấy chênh tổng với nhánh A.
5. Ở nhánh B, RF-E chưa rõ kết quả nhưng khách gửi lại và sau đó hai xác nhận thành công cùng tham chiếu tới. Viết bất biến về nghĩa vụ, lượng trả, hoàn lũy kế và lượt L2.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. Dưới 500.000đ: L2 không đạt; chỉ đặt sau khi khách chấp nhận phương án không L2. Đạt ngưỡng/còn suất: xem trước đủ điều kiện, chỉ tại điểm nhận thành công mới có quyền. Đạt ngưỡng/mất suất: không nhận tổng có L2, không để giữ một phần treo; đề nghị báo giá khác và chờ xác nhận mới. Cả ba dòng phải lưu cơ sở sau L1, phiên bản giỏ và lý do riêng.
2. L1=80.000đ; E sau L1=320.000đ, F=300.000đ, cơ sở L2=620.000đ. L2=60.000đ, cơ sở L3=560.000đ; L3=15.000đ, phí S1 ròng 10.000đ, S2 20.000đ. Tổng V1=560.000+150.000+10.000+20.000=**740.000đ**. Phần chính xác của L2: E khoảng 30.967,742đ và F 29.032,258đ; E nhận đồng dư, nên giảm E **30.968đ**, F **29.032đ**. Thực trả E **289.032đ**, mỗi E **144.516đ**; F **270.968đ**, G **150.000đ**. Cộng hàng 710.000đ và phí 30.000đ khớp tổng; G không nhận phần giảm hay dư.
3. Một E sau L1 160.000đ cộng F 300.000đ tạo cơ sở 460.000đ, không đạt L2; L3 vẫn đạt vì 460.000≥450.000đ. Tổng mới=460.000+150.000+10.000+20.000=**640.000đ**. Phải giải thích L2 bị mất và chờ xác nhận phương án mới, không lấy xác nhận V1 để đặt V2 dù tổng giảm.
4. Nghĩa vụ hoàn **144.516đ** theo suất tiền lịch sử một E; phần giữ **595.484đ**, gồm E 144.516đ + F 270.968đ + G 150.000đ + phí 30.000đ. Tổng 740.000đ được bảo toàn. Chênh 100.000đ giữa hai tổng là tác động tái tính giỏ mới, không phải số thực trả của lượng hàng trả trong đơn cũ.
5. Giữ một nghĩa vụ và một phần lượng trả E; RF-E đang xử lý chiếm 144.516đ quyền tiền. Gửi lại không tạo khoản khác; khi thành công, hoàn lũy kế chỉ 144.516đ và phần giữ 595.484đ. Kết quả lặp không tăng lượng trả hoặc lượt được khôi phục. Theo chính sách nhánh trả một phần, L2 không tự được cấp lại; tách việc khôi phục lượt khỏi kết quả tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao P3 được tính sau P2 nhưng khách không đủ P2 vẫn có thể được P3?
2. Khi ba chương trình cùng có hiệu lực, bảng Có/Không còn thiếu những dữ liệu nào để kiểm số tiền?
3. Thành viên chưa kiểm tra được khác gì thành viên không hoạt động trong bảng quyết định?
4. Tại sao mã đủ điều kiện ở báo giá không chứng minh đã có quyền đối với suất cuối?
5. Nếu tách A thành hai dòng hoặc đổi thứ tự hiển thị thì mức giảm cố định và phần dư được phép thay đổi không?
6. Vì sao hủy trọn nhóm S1/F1 không đồng nghĩa hủy toàn đơn hoặc được hoàn phí F1 gốc?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Quan hệ trước/sau là phụ thuộc cơ sở tính, không phải điều kiện phải hưởng P2. Khi P2 bằng không có căn cứ, Q3 vẫn có thể đủ ngưỡng; nếu P2 chưa xác định thì không được tự giả định bằng không.
2. Cần đúng tập đóng góp/hưởng, giá và lượng, cơ sở từng ngưỡng, kết hợp/thứ tự, mức giảm và phân bổ, phí ròng, quyền tài nguyên và phiên bản ngữ cảnh. Tổng giảm gộp không chỉ ra phần hàng hay phí được giảm.
3. Chưa kiểm tra được là UNKNOWN, không có bằng chứng phủ nhận. Không hoạt động là FAIL đã có căn cứ. Nhánh chưa rõ phải chờ/làm rõ hoặc đề nghị phương án khác có xác nhận, không tự dùng tổng không mã để nhận.
4. Báo giá chỉ tính theo ảnh dữ kiện; khách khác có thể giữ suất trước điểm nhận. Phải có quyết định giữ có thẩm quyền gắn đơn, chủ thể và hạn, đồng thời không làm vượt tồn.
5. Không được nhân số lần giảm hoặc chuyển đồng dư theo giao diện. Gộp nhận diện cùng chào bán và dùng khóa ổn định; cùng quyền/cùng dữ kiện phải bảo toàn tổng và suất tiền đã chấp nhận.
6. C/S2 còn tiếp tục nên đó là hủy phần đơn; luật khôi phục lượt toàn đơn không tự áp. Khách chỉ trả 10.000đ phí F1 sau hỗ trợ nên nhánh hủy nhóm hoàn 10.000đ, không hoàn 40.000đ gốc hoặc chuyển hỗ trợ vào phí S2.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng của mỗi chương trình ghi rõ người/kênh, giờ, tập góp, tập hưởng, cơ sở ngưỡng, trần và quyền kết hợp.
- [ ] Từng ca khởi tạo độc lập hoặc nêu rõ chuỗi tiếp nối; không cộng trừ tồn/quỹ giữa các nhánh không liên quan.
- [ ] Q2 và Q3 có đầu vào cùng phiên bản; bảng chứng minh C/S2 và phí không góp sai ngưỡng S1.
- [ ] Phân biệt FAIL, UNKNOWN, đủ điều kiện xem trước và quyền đã giữ, kèm lý do và bằng chứng.
- [ ] Tái hiện đúng T01, ca không P2 vẫn P3 và ca D không P1 nhưng đủ P2/P3.
- [ ] Kiểm dưới/bằng/trên ngưỡng, giờ bắt đầu/kết thúc và quyền được nhận trước đóng nhưng còn hạn trả tiền.
- [ ] Tổng giảm phân bổ đúng tập nhận, không nhân 100.000đ theo dòng; khóa đồng dư ổn định khi đổi thứ tự hiển thị.
- [ ] Phí ròng theo đúng nhóm/dịch vụ; hỗ trợ không làm âm phí hoặc chuyển phần dư sang nhóm ngoài phạm vi.
- [ ] Hai khách tranh hàng/suất cuối có kết quả cả hai, không vượt tồn/lượt và không để giữ treo ở ý định thất bại.
- [ ] Gửi lại cùng mã/nội dung nối đúng đơn và hạn gốc; thay nội dung bị phát hiện, phản hồi cũ không ghi đè giỏ mới.
- [ ] Tổng hoặc quyền thay đổi trước nhận được giải thích và xác nhận lại; đơn đã nhận không bị viết lại bằng luật hiện hành.
- [ ] Ca trả/hủy đối chiếu đúng thực trả lịch sử, phí ròng, quyền tiền đang hoàn và lũy kế; sự kiện lặp không hoàn hay khôi phục lượt thêm.

## 11. Kết luận: một bảng quyết định phải nối được quyền với tiền

Bảng cho ba chương trình cùng chạy chỉ có giá trị khi mỗi kết quả trả lời được đúng người, đúng hàng, đúng cơ sở tiền và đúng thời điểm. Ba điều kiện cùng đúng ở báo giá chưa tạo ba quyền đã giữ; ba khoản giảm cộng đúng chưa chứng minh từng dòng có số thực trả đúng.

Gói thực hành hoàn chỉnh phải cho nhóm khác tự tái hiện ít nhất một giỏ nhận cả ba chương trình, một giỏ chỉ nhận một phần, một nhánh thiếu dữ kiện, các ca sát ngưỡng, cuộc đua hàng/suất cuối, yêu cầu gửi lại và một lần hoàn từng phần. Nếu từ khoản hoàn không truy ngược được dòng gốc, phần ưu đãi và phí thực trả, bảng quyết định vẫn còn thiếu phần quan trọng nhất của cam kết với khách.

## Tài liệu tham khảo

Các nguồn dưới dùng để đối chiếu cách nền tảng biểu diễn phạm vi, kết hợp và xử lý tiền; các ngưỡng, thời hạn giữ, khôi phục lượt và biểu phí của P1–P3 vẫn là chính sách giả định đã chốt trong bài, không phải mặc định Shopify.

1. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra cứu các lớp giảm sản phẩm, đơn và phí giao cùng cấu hình cho phép kết hợp.
2. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount). Đối chiếu giảm số tiền/tỷ lệ, phạm vi hàng và yêu cầu mua tối thiểu; không suy mọi luật mẫu có cùng cơ sở.
3. [Shopify Help Center — Free shipping discounts](https://help.shopify.com/en/manual/discounts/discount-types/free-shipping). Tra cứu điều kiện địa bàn, yêu cầu tối thiểu và quan hệ với giá hàng sau giảm khi thiết kế nhánh phí riêng.
4. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Đối chiếu hoàn toàn bộ/một phần và phí giao; giữ riêng quyết định trả hàng, hoàn tiền và nhập lại tồn trong bộ nghiệm thu.
