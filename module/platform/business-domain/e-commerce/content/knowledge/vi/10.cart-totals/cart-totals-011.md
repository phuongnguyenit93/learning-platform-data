# Thực hành tính lại giỏ có hai mã hàng, giảm phần trăm và phí giao

> **Trọng tâm:** Tính lại từng lớp tiền của giỏ hai SKU khi lượng, mã phần trăm hoặc địa chỉ thay đổi, rồi chứng minh kết quả bằng dữ liệu và tiêu chí nghiệm thu. **Nguyên tắc cốt lõi:** Ngưỡng mã, trần giảm và ngưỡng phí phải dùng đúng cơ sở; chỉ nhận tổng đã xác nhận, còn hoàn sau mua phải bảo toàn phân bổ của giao dịch gốc.

## Mục tiêu học tập

- Lập bảng kỳ vọng `M/D/N/F/T` cho các phiên bản giỏ hai SKU và giải thích được nguyên nhân chênh lệch.
- Kiểm chứng ngưỡng tối thiểu, trần phần trăm và miễn phí giao tại đúng dấu bằng bằng ca đối chứng phân biệt được cơ sở tiền.
- Phân bổ số giảm thực sau trần tới từng dòng và lượng, đối chiếu với tổng đã nhận và khoản hoàn từng phần.
- Thiết kế ca đổi địa chỉ, phản hồi cũ, hết hạn mã và tranh chiếc cuối mà không tự thay lựa chọn của khách.
- Phân biệt tái tính trước chấp nhận với nghĩa vụ hoàn lịch sử; phát hiện đơn, giữ tồn, lượt mã hoặc khoản tiền bị xử lý lặp.

## 1. Đầu ra của buổi thực hành

Một giỏ có hai mã hàng không chỉ cần một phép tính đúng tại thời điểm đầu. Khi khách giảm một chiếc, đổi địa chỉ, bỏ mã giảm hoặc quay lại sau lúc chương trình hết hiệu lực, hệ thống phải tính lại đúng những thành phần bị ảnh hưởng và giải thích được vì sao tổng thay đổi. Nếu khách đã chốt đơn và trả tiền, yêu cầu trả một chiếc lại là bài toán khác: hoàn theo phần thực trả của giao dịch cũ, không biến đơn đã mua thành giỏ mới.

Bài thực hành này dùng duy nhất hai SKU để làm rõ đường đi từ **giá và lượng → điều kiện giảm → tiền giảm có trần → tiền hàng sau giảm → phí giao → tổng phải trả**. Người học cần tạo ra một bộ dữ kiện, bảng tính tay và tiêu chí nghiệm thu mà đội phát triển lẫn kiểm thử có thể dùng chung. Không cần viết một dịch vụ tính tiền hoặc học lại phương pháp phân tích nghiệp vụ tổng quát.

Sau buổi thực hành, gói đầu ra gồm:

1. Một hợp đồng tính tiền ghi rõ đơn vị bán, phạm vi ưu đãi, cơ sở xét ngưỡng, thứ tự tính và cách làm tròn.
2. Một bảng kỳ vọng cho từng phiên bản giỏ, gồm cả các phiên bản không thể có tổng thanh toán cuối cùng.
3. Một bảng phân bổ tiền giảm xuống hai dòng và xuống từng đơn vị khi cần hoàn một phần.
4. Các ca đối chứng cho đổi lượng, đổi địa chỉ, bỏ mã, hết hạn chương trình, dữ liệu phản hồi đến muộn và tranh phần tồn cuối.
5. Bằng chứng rằng cùng một yêu cầu gửi lại không tạo thêm đơn, giữ tồn hoặc khoản thu; tiền hoàn sau mua vẫn đối chiếu được với số thực thu ban đầu.

Các mức giá, ngưỡng và thời hạn dưới đây là **chính sách giả định của cửa hàng Mộc**, không phải quy tắc chung của mọi nền tảng. Mỗi ca được ghi là độc lập phải khôi phục dữ kiện ban đầu trước khi chạy; không cộng dồn biến động tồn, tiền hoặc số lần dùng mã giữa các ca.

## 2. Khóa bộ dữ liệu và chính sách trước khi tính

### 2.1. Hai lựa chọn bán cụ thể

Cửa hàng chỉ có một nhà bán S1, một kho K1 và một nhóm giao trong bài này. Mỗi SKU xác định một biến thể và một đơn vị bán cụ thể; không gộp màu, cỡ hoặc dung tích khác vào cùng dòng.

| Ký hiệu dùng trong bài | SKU và lựa chọn bán | Đơn vị bán | Đơn giá áp dụng tại phiên bản P1 | Lượng của giỏ cơ sở G1 |
|---|---|---|---:|---:|
| A | A-TEE-BLK-M, áo đen cỡ M của S1 | Chiếc | 300.000đ | 2 |
| B | B-BOT-500, bình 500 ml của S1 | Chiếc | 200.000đ | 2 |

Giá P1 đã là giá bán dùng để tính dòng, đã bao gồm các thành phần tiền hàng thuộc phạm vi bài học. Không cộng thêm thuế, giảm riêng ở dòng, phụ phí thanh toán hoặc phí đóng gói trong bộ dữ kiện này. Không có đồng tiền thứ hai. Toàn bộ phép tính và khoản thu dùng VND, bước tiền 1đ.

Giỏ cơ sở có A × 2 và B × 2, tiền hàng trước ưu đãi bằng 1.000.000đ. Tồn khả dụng mặc định của mỗi SKU bằng 20 chiếc, chưa có giữ tồn của khách khác. Chỉ các ca tranh tồn mới thay tồn như đã nêu trong ca. Thêm giỏ và yêu cầu tính thử không giữ hàng.

### 2.2. Mã giảm phần trăm P10

| Thành phần chính sách | Giá trị đã chốt |
|---|---|
| Đối tượng áp dụng | Khách mua trên website, chọn cả hai SKU hoặc một SKU bất kỳ trong A/B |
| Tập góp vào ngưỡng | Tiền hàng của A và B đang được chọn mua trong phiên bản giỏ hiện tại |
| Cơ sở tiền của ngưỡng | Sau khi xác định giá bán và lượng hợp lệ, trước khi áp P10; không cộng phí giao |
| Ngưỡng tối thiểu | Từ 700.000đ, có bao gồm đúng bằng 700.000đ |
| Tỷ lệ giảm | 10% trên tiền hàng đủ điều kiện |
| Mức giảm tối đa | 120.000đ cho một lần đặt hàng |
| Cộng dồn | Không có chương trình giảm khác trong bài; không áp P10 hai lần |
| Thời gian của ca có xét hạn | Từ 09:00:00 đến trước 10:00:00 ngày giả định 20/12/2026, múi giờ UTC+07:00 |
| Lượng dùng mã | Mỗi yêu cầu đặt hàng được chấp nhận chỉ sử dụng một lượt; gửi lại cùng yêu cầu không dùng thêm lượt |
| Chính sách sau mua | Khi chấp thuận trả một phần, bảo lưu phần giảm của lượng giữ lại; không xét lại ngưỡng như giỏ mới |

Trừ khi ca nói khác, khách đã nhập P10, đúng đối tượng và chương trình còn hiệu lực; ngân sách/lượt mã đủ. Ngày giả định trên chỉ phục vụ kiểm thử mốc thời gian. Quyết định tại điểm chấp nhận dùng thời gian có thẩm quyền của cửa hàng, không dùng đồng hồ máy khách.

Nếu không đạt ngưỡng, mã ở trạng thái không được áp dụng và tiền giảm bằng 0đ. Khách vẫn có thể mua với tổng không giảm sau khi được trình bày và xác nhận đúng tổng. Nếu chưa xác định được quyền dùng mã do lỗi kiểm tra, không được giả làm mã chắc chắn hợp lệ hoặc chắc chắn không hợp lệ rồi tự thu một số khác với điều khách vừa xác nhận.

### 2.3. Phí giao của một nhóm hàng

| Vùng nhận hàng | Phí gốc một nhóm giao | Điều kiện miễn phí | Kết quả khi thiếu hoặc không hợp lệ |
|---|---:|---|---|
| D1, nội vùng | 30.000đ | Tiền hàng sau P10 từ 900.000đ | Cần địa chỉ hợp lệ trong D1 |
| D2, ngoại vùng có phục vụ | 50.000đ | Tiền hàng sau P10 từ 1.200.000đ | Cần địa chỉ hợp lệ trong D2 |
| D0, chưa đủ địa chỉ | Chưa xác định | Chưa đánh giá | Chỉ báo tiền hàng đã biết; chưa có tổng phải trả cuối |
| DX, ngoài vùng phục vụ | Không có phương án giao | Không áp dụng | Chặn chốt phương án giao hiện tại; không coi phí là 0đ |

Ngưỡng miễn phí giao dùng **tiền hàng sau giảm P10**, không phải tiền hàng trước giảm, không phải tổng gồm phí và không phải số tiền còn phải trả bằng một nguồn thanh toán. Trong bài này một địa chỉ ánh xạ đúng một vùng, một nhóm giao và một mức phí. Không tự tách kiện, thay dịch vụ giao hoặc thêm phí khác ngoài bảng.

Giỏ rỗng không phát sinh phí giao và không có hành động đặt hàng. Nếu khách chưa chọn mua dòng nào, tổng đang chọn bằng 0đ, nhưng đây không phải một đơn 0đ được phép tạo.

### 2.4. Điểm chấp nhận và quyền sau mua

Cửa hàng tính lại ở lúc mở giỏ, đổi lượng, chọn/bỏ dòng, nhập/bỏ mã, đổi địa chỉ và trước khi chấp nhận đặt hàng. Báo giá là ảnh chụp của một phiên bản giỏ, không tự giữ giá, giữ tồn hoặc gia hạn mã.

Điểm chấp nhận nhận đúng bộ dòng, lượng, địa chỉ, kết quả ưu đãi và tổng khách đã xác nhận. Trong ca chính, cửa hàng chọn **nhận toàn bộ phần khách đã chọn hoặc không nhận phần nào**. Nếu một SKU không giữ đủ lượng, không tự đặt SKU còn lại; cửa hàng phải trình bày phương án mua lại để khách quyết định và xác nhận tổng mới.

Sau khi đơn được nhận, nguồn giá, phân bổ giảm, phí giao và tổng đơn đã cam kết được lưu riêng. Thanh toán phải thu đúng tổng đã được nhận; kết quả trả một phần dựa vào chính sách lịch sử đã chốt. Hàng trả chưa kiểm tra không tự trở thành tồn bán được.

## 3. Đặt tên từng mốc tiền và viết công thức

### 3.1. Các đại lượng của một phiên bản giỏ

Gọi `qA`, `qB` là lượng được chọn mua và `pA`, `pB` là giá của đúng hai lựa chọn bán. Trong bộ dữ kiện chuẩn, giá và lượng đều là số nguyên theo đơn vị bán chiếc.

```text
LA = qA × pA
LB = qB × pB
M  = LA + LB

Nếu P10 đủ quyền, còn hiệu lực và M >= 700.000:
    D_raw = M × 10%
    D = min(làm_tròn(D_raw, 1đ, half-up), 120.000đ)
Ngược lại nếu đã xác định chắc chắn không áp P10:
    D = 0đ

N = M - D

Với D1:
    F = 0đ nếu N >= 900.000đ; nếu không F = 30.000đ
Với D2:
    F = 0đ nếu N >= 1.200.000đ; nếu không F = 50.000đ

T = N + F
```

- `LA`, `LB`: tiền hàng trước P10 của từng dòng đang chọn.
- `M`: tổng tiền hàng trước P10, đồng thời là cơ sở xét ngưỡng mã trong bài.
- `D`: tiền P10 thực sự được áp, đã chịu trần; không phải tổng “tiết kiệm” từ giá tham chiếu.
- `N`: tiền hàng sau P10, cơ sở xét miễn phí giao.
- `F`: phí giao cuối sau quyết định miễn phí; chỉ có giá trị khi phương án giao xác định.
- `T`: nghĩa vụ phải trả của giỏ đã đầy đủ dữ kiện. Trong ca thanh toán một nguồn, đây là số cần thu.

Không dùng cùng một tên “tạm tính” cho cả `M` và `N`. Khi mô tả ngưỡng bằng một tên giao diện mơ hồ, hai đội có thể dùng hai cơ sở khác nhau nhưng vẫn cho ra bảng nhìn hợp lý.

### 3.2. Thứ tự không được đảo

Ngưỡng P10 được xét trên `M`, sau đó tính `D`, rồi mới lấy `N` để xét phí. Không lấy `T` xét P10 vì phí lại phụ thuộc `N`; cách đó tạo vòng tính ngược. Cũng không xét miễn phí giao trên `M` rồi giữ kết quả khi ưu đãi làm tiền hàng giảm xuống dưới ngưỡng.

Ví dụ giỏ A × 2, B × 1 có `M = 800.000đ`. P10 giảm 80.000đ, `N = 720.000đ`. Ở D1 phí là 30.000đ và `T = 750.000đ`. Nếu lấy 800.000đ để xét ngưỡng 900.000đ thì ca này tình cờ vẫn không miễn, nên nó **không chứng minh** được đã dùng đúng cơ sở. Cần một ca phân biệt được hai cách hiểu, chẳng hạn A × 1, B × 3: `M = 900.000đ`, giảm 90.000đ, `N = 810.000đ`, vẫn phải có phí D1 30.000đ.

### 3.3. Khi chưa thể đi hết công thức

Với D0, vẫn có thể tính `LA`, `LB`, `M`, `D`, `N` khi các đầu vào đó đã đủ. `F` và `T` cuối cùng phải để trạng thái chưa xác định, không gán số 0 làm chỗ trống. Giao diện có thể ghi “Tiền hàng sau giảm 900.000đ, phí giao sẽ được tính sau khi có địa chỉ”. Không gọi 900.000đ là “tổng cần thanh toán” trong chính trạng thái này.

Với DX, kết quả phải nêu không có phương án giao cho địa chỉ hiện tại. Không đánh đồng “chưa có phí” với “được miễn phí”, và không tạo đơn theo một lời hứa giao không tồn tại. Nếu khách đổi về D1/D2 thì tính một phiên bản mới, không sửa lén địa chỉ để giữ tổng thấp.

## 4. Sản phẩm mẫu: bộ tính giỏ hai SKU từ xác nhận đến hoàn từng phần

### 4.1. Từ hai dòng đến tổng cuối

Giỏ G1 dùng giá P1, P10 còn hiệu lực, địa chỉ D1.

| Bước | Phép tính hoặc điều kiện | Kết quả |
|---|---|---:|
| Dòng A | 2 × 300.000đ | 600.000đ |
| Dòng B | 2 × 200.000đ | 400.000đ |
| M | 600.000đ + 400.000đ | 1.000.000đ |
| Quyền P10 | 1.000.000đ ≥ 700.000đ; mã đúng đối tượng, còn hạn | Được áp |
| Giảm theo tỷ lệ | 1.000.000đ × 10% | 100.000đ |
| Kiểm trần | 100.000đ ≤ 120.000đ | D = 100.000đ |
| N | 1.000.000đ − 100.000đ | 900.000đ |
| Phí D1 | N đúng bằng 900.000đ, thuộc điều kiện miễn | F = 0đ |
| T | 900.000đ + 0đ | 900.000đ |

Đầu ra không chỉ là số cuối 900.000đ. Người học phải chứng minh được vì sao mã hợp lệ, vì sao giảm 100.000đ chứ không phải 120.000đ, và vì sao miễn phí ở **đúng bằng** ngưỡng. Trần là giới hạn tối đa, không phải số giảm cố định.

### 4.2. Các đẳng thức đối chiếu

```text
Tổng tiền dòng trước mã = M = 1.000.000đ
M - D = N = 900.000đ
N + F = T = 900.000đ
0đ <= D <= min(M, 120.000đ)
```

Trong cùng một lần tính phải dùng cùng bộ dòng và cùng phiên bản giá. Không lấy `M` của giỏ mới ghép với `D` hoặc `F` của phản hồi cũ. Hai sai sót có thể bù nhau để tổng cuối đúng, nên cần đối chiếu từng thành phần, không chỉ `T`.

### 4.3. Đổi địa chỉ mà không đổi tiền hàng

Giữ nguyên G1 nhưng đổi từ D1 sang D2: `M`, `D`, `N` không đổi vì chính sách P10 của bài không phụ thuộc vùng. Tuy nhiên `N = 900.000đ < 1.200.000đ`, nên phí D2 bằng 50.000đ và `T = 950.000đ`.

Kết quả cần nói rõ: “Phí giao tăng từ 0đ lên 50.000đ do địa chỉ mới; tiền hàng sau giảm vẫn 900.000đ”. Không nói giá A hoặc giá B tăng, và không phân bổ 50.000đ thành giá sản phẩm mà không có một thành phần phí riêng.

### 4.4. Bộ quy tắc đầu-cuối có thể bàn giao

Để nghiệm thu một luồng hoàn chỉnh, chọn **nhánh G1 ở D1**: P1, P10 còn hạn tại điểm nhận, A/B đủ tồn, chưa có đơn của yêu cầu R-G1. Sau chấp nhận, một nguồn thanh toán xác nhận thu 900.000đ và đơn được giao đủ. Đây là dữ kiện riêng cho chuỗi dưới, không nối thêm ca đổi địa chỉ ở mục 4.3 hoặc ca tranh B ở mục 9.2.

| Quy tắc | Given — dữ kiện trước sự kiện | When — hành động | Then — kết quả và bằng chứng phải có |
|---|---|---|---|
| TH-01 — Tính và trình bày | A × 2, B × 2; P1/P10 hợp lệ; D1 | Khách yêu cầu tính phiên bản G1 | `M/D/N/F/T = 1.000.000/100.000/900.000/0/900.000đ`; lưu phiên bản và phân bổ giảm A 60.000đ, B 40.000đ; chưa giữ tồn |
| TH-02 — Nhận giao dịch | Khách xác nhận đúng G1; giá, quyền mã, địa chỉ và tồn vẫn hợp lệ | Cửa hàng xử lý R-G1 tại điểm chấp nhận | Một đơn O1 có hai A, hai B và tổng 900.000đ; quyền tồn/lượt mã được ghi đúng một lần cùng quyết định nhận, không tạo đơn thiếu dòng |
| TH-03 — Gửi lại | R-G1 cùng nội dung đã có O1 | Phản hồi đầu bị mất và khách gửi lại | Trả lại O1 và trạng thái hiện có; không giữ thêm hai A/hai B, không dùng thêm lượt P10 hoặc tạo nghĩa vụ thu mới |
| TH-04 — Thu và giao | O1 đang chờ trả tiền, một giao dịch thu liên kết O1 | Nhận bằng chứng thu thành công rồi hoàn tất giao | Ghi đã thu 900.000đ theo tham chiếu thực; giữ nguyên căn cứ P1/P10 và phân bổ; không gọi yêu cầu thu là thành công trước bằng chứng |
| TH-05 — Trả đúng phần | O1 đã thu/giao đủ; chưa có hoàn; một A được chấp thuận trả | Tạo RT1 và yêu cầu hoàn RF1 | Một nghĩa vụ 270.000đ theo thực trả của A; chưa ghi đã hoàn; B và A giữ lại vẫn có tiền hàng 630.000đ, không cộng lại phí 30.000đ |
| TH-06 — Khép nghĩa vụ | RF1 được bên thanh toán xác nhận thành công | Nhận kết quả thành công rồi nhận lại cùng kết quả | Tổng đã hoàn vẫn 270.000đ, thu ròng 630.000đ; đối chiếu `900.000 = 270.000 + 630.000`; lượng A đã trả bằng một, hàng trả chờ kiểm tra riêng |

**Bốn điểm thiết kế cần giải thích được:**

1. **Lưu các mốc thay vì chỉ tổng:** V07 và G1 có thể cùng chạm một mốc nhìn trên giao diện nhưng không có cùng cơ sở miễn phí. Bảng `M/D/N/F/T` cho biết chính xác quyết định nào sai khi tổng lệch.
2. **Phân bổ số giảm sau trần:** P10 ở V08 chỉ giảm 120.000đ; lưu tỷ lệ 10% mà không lưu tiền phân bổ sẽ làm sai quyền hoàn. Bộ đầu ra phải chứng minh tổng phần giảm bằng số giảm thực.
3. **Chốt một phiên bản tại điểm nhận:** Mã còn hạn trong lúc tính thử chưa phải quyền được giữ tới lần gửi sau. Liên kết xác nhận, mã yêu cầu và quyết định nhận giúp bảo vệ cả trường hợp qua hạn lẫn gửi lại sau thành công.
4. **Tách các vòng đời tiền và hàng:** Nghĩa vụ hoàn không đồng nghĩa đã nhận lại hàng hoặc tiền đã về. Theo dõi riêng lượng trả, kết quả kiểm tra và kết quả thanh toán tránh vừa bán lại hàng chưa đạt vừa báo đã hoàn sai sự thật.

### 4.5. Ngoại lệ độc lập: chưa xác định được quyền P10

Giữ đầu vào G1/D1 nhưng dịch vụ xác minh mã không trả kết luận có thẩm quyền. Khi ấy `M = 1.000.000đ` là dữ kiện đã biết; không được mặc định `D = 100.000đ`, cũng không được tự bỏ mã rồi thu 1.000.000đ dựa trên xác nhận 900.000đ. Giao diện giữ trạng thái đang kiểm tra quyền ưu đãi và chưa có tổng cuối được chấp nhận. Không giữ tồn hoặc dùng lượt mã chỉ vì yêu cầu tính thử.

Nếu sau đó xác minh P10 hợp lệ trong hạn, công bố một kết quả cùng phiên bản có tổng 900.000đ. Nếu tại lần quyết định mới mã đã hết hạn, trình bày tổng 1.000.000đ và yêu cầu xác nhận lại. Khách có thể chọn mua không mã hoặc dừng; không tự đổi lựa chọn để khép ca. Bộ nghiệm thu cần lưu cả kết quả chưa rõ lẫn kết quả xử lý cuối, không biến timeout thành bằng chứng mã không hợp lệ.

## 5. Tính lại khi khách thay đổi lượng hoặc quyền áp mã

### 5.1. Bảng phiên bản độc lập

Mỗi hàng dưới đây bắt đầu lại từ dữ kiện chuẩn, giá P1, P10 còn hạn, địa chỉ D1, trừ điều được ghi trong cột tình huống.

| Mã ca | Tình huống và lượng đang chọn | M | D | N | F | T |
|---|---|---:|---:|---:|---:|---:|
| V01 | A × 2, B × 2 | 1.000.000đ | 100.000đ | 900.000đ | 0đ | 900.000đ |
| V02 | Giảm B: A × 2, B × 1 | 800.000đ | 80.000đ | 720.000đ | 30.000đ | 750.000đ |
| V03 | Giảm A: A × 1, B × 2 | 700.000đ | 70.000đ | 630.000đ | 30.000đ | 660.000đ |
| V04 | A × 1, B × 1 | 500.000đ | 0đ | 500.000đ | 30.000đ | 530.000đ |
| V05 | Bỏ A, chỉ B × 2 | 400.000đ | 0đ | 400.000đ | 30.000đ | 430.000đ |
| V06 | Bỏ B, chỉ A × 2 | 600.000đ | 0đ | 600.000đ | 30.000đ | 630.000đ |
| V07 | A × 1, B × 3 | 900.000đ | 90.000đ | 810.000đ | 30.000đ | 840.000đ |
| V08 | A × 4, B × 2 | 1.600.000đ | 120.000đ | 1.480.000đ | 0đ | 1.480.000đ |
| V09 | A × 2, B × 2; khách bỏ P10 | 1.000.000đ | 0đ | 1.000.000đ | 0đ | 1.000.000đ |
| V10 | A × 2, B × 2; P10 đã hết hạn và đã xác định không áp | 1.000.000đ | 0đ | 1.000.000đ | 0đ | 1.000.000đ |
| V11 | Không còn dòng được chọn mua | 0đ | 0đ | 0đ | 0đ | 0đ, không cho đặt |

V02 cho thấy bỏ một bình không chỉ trừ giá bình. Từ 900.000đ xuống 750.000đ là giảm 150.000đ: tiền hàng sau giảm mất 180.000đ nhưng phí giao tăng 30.000đ. Nếu chỉ lấy tổng cũ trừ 200.000đ sẽ ra 700.000đ, sai cả tiền giảm lẫn phí.

V03 đạt ngưỡng P10 ở đúng 700.000đ nhưng không còn miễn phí D1. V04 thấp hơn ngưỡng nên không được giảm 10%; không tính giảm 50.000đ rồi mới phát hiện rằng giỏ không đủ điều kiện.

V08 kiểm trần: 10% của 1.600.000đ là 160.000đ, nhưng thực giảm chỉ 120.000đ. Nếu bỏ trần, tổng sai thành 1.440.000đ. Việc cửa hàng cho nhiều đơn mới để tránh trần là chính sách khác, không được tự tạo bằng cách chia một lần đặt thành nhiều đơn.

### 5.2. Thay lượng và xóa dòng không phải một thao tác mơ hồ

Quy định đầu vào của bài: lượng mua phải là số nguyên dương, tối đa 20 chiếc/SKU trong một giỏ; cùng SKU và chào bán bị tách nhiều dòng phải được gộp khi tính các giới hạn và tiền. Nút xóa hoặc bỏ chọn mới làm dòng ngừng góp vào giỏ đang mua. Nhập 0, số âm, 1,5 chiếc hoặc chuỗi không hợp lệ phải báo lỗi, không âm thầm đổi thành 1 hoặc coi là đã xóa.

Một SKU còn lưu trong giỏ nhưng bị bỏ chọn không góp vào `M`, không giúp đạt P10 và không nhận phân bổ giảm. Nếu khách chọn lại, đó là một lần tính mới theo giá và điều kiện hiện hành; không khôi phục số tiền giảm đã cũ chỉ vì dòng còn được lưu.

### 5.3. Giá thay đổi trong lúc khách sửa giỏ

Ca độc lập P2: trước chấp nhận, giá A đổi từ 300.000đ lên 320.000đ, giá B vẫn 200.000đ. Khách đang chọn A × 2 và B × 1, địa chỉ D1, P10 còn hiệu lực. Kết quả mới:

- `M = 2 × 320.000đ + 200.000đ = 840.000đ`.
- `D = 84.000đ`, `N = 756.000đ`, `F = 30.000đ`.
- `T = 786.000đ`, thay cho 750.000đ của V02 ở P1.

Phản hồi phải nêu tổng và giá dòng thay đổi, yêu cầu xác nhận phiên bản mới trước chấp nhận. Không thu 786.000đ dựa trên một màn hình mà khách chỉ xác nhận 750.000đ. Ngược lại, đơn đã được nhận ở P1 không tự bị nâng giá chỉ vì bảng giá mới xuất hiện.

## 6. Dựng ma trận ngưỡng và vùng giao để bắt lỗi thứ tự

### 6.1. Những ca không thể thay bằng giỏ “bình thường”

| Mã ca | Dữ kiện độc lập | Kết quả cần chứng minh |
|---|---|---|
| B01 | Cơ sở xét P10 được cung cấp là 699.999đ trong ca kiểm hàm ngưỡng | Không đạt; D = 0đ |
| B02 | Cơ sở xét P10 là 700.000đ, quyền và hạn đều đạt | Đạt; D = 70.000đ |
| B03 | M = 1.200.000đ, P10 hợp lệ | D = 120.000đ, đúng tại trần |
| B04 | M = 1.600.000đ, P10 hợp lệ | D vẫn 120.000đ, không thành 160.000đ |
| B05 | N được cung cấp là 899.999đ, địa chỉ D1 | F = 30.000đ |
| B06 | N = 900.000đ, địa chỉ D1 | F = 0đ |
| B07 | N = 1.199.999đ, địa chỉ D2 | F = 50.000đ |
| B08 | N = 1.200.000đ, địa chỉ D2 | F = 0đ |
| B09 | A × 2, B × 3; D1 | M = 1.200.000đ, D = 120.000đ, N = 1.080.000đ, F = 0đ, T = 1.080.000đ |
| B10 | Cùng lượng B09 nhưng D2 | M/D/N không đổi, F = 50.000đ, T = 1.130.000đ |
| B11 | A × 4, B × 2; D2 | N = 1.480.000đ, đủ miễn phí D2, T = 1.480.000đ |
| B12 | G1 nhưng D0 | N = 900.000đ; F/T cuối chưa xác định; chưa cho xác nhận tổng cuối |
| B13 | G1 nhưng DX | Không có phương án giao; không tạo đơn 900.000đ với phí 0đ |

B01, B05 và B07 là **đầu vào thành phần độc lập** để kiểm phép so sánh tại biên, không phải tuyên bố hai SKU giá chuẩn tự tạo được mọi số nguyên đó. Bộ nghiệm thu cần tách phép kiểm thành phần với ca đầu-cuối dùng đúng danh mục. Không đổi lén đơn giá chuẩn để làm một ca “trông như” đúng dữ liệu.

### 6.2. Chạy lại khi ưu đãi hết hạn

Ca thời gian độc lập: G1 ở D1 được tính lúc 09:59:50 nhưng khách gửi xác nhận lúc 10:00:00. Vì không có quyền giữ mã sau hạn, lần chấp nhận mới không được áp P10. Tổng mới 1.000.000đ phải được trình bày và xác nhận lại; không tạo đơn hoặc thu tiền theo tổng mới nếu khách chưa đồng ý.

Nếu yêu cầu đã được nhận lúc 09:59:59 với P10, việc khách đọc lại kết quả lúc 10:00:05 không làm mất giảm của đơn ấy. Phân biệt **thời điểm có quyết định chấp nhận** với thời điểm nhận lại phản hồi. Không cho yêu cầu gửi lại đóng vai trò đặt hàng mới để thay giá đã được nhận.

### 6.3. Phí giao không phải khoản có thể giữ từ địa chỉ cũ

Khi đổi từ D1 sang D2, phản hồi phí phải gắn với địa chỉ mới. Nếu kết quả D1 đến muộn sau D2, không được ghi đè phí 50.000đ thành 0đ. Người kiểm thử phải đổi địa chỉ đủ nhanh hoặc điều khiển thứ tự phản hồi để quan sát cả hai khả năng, thay vì chỉ kiểm thao tác lần lượt chậm và kết luận không có lỗi.

## 7. Phân bổ mã xuống từng dòng để giữ được căn cứ hoàn

### 7.1. Phân bổ theo giá trị tiền hàng trước P10

P10 giảm ở cấp giỏ, nhưng cửa hàng cần biết phần thực trả của từng lượng. Chính sách mẫu phân bổ `D` theo tỷ trọng `LA/M`, `LB/M`, chỉ trong các dòng đủ điều kiện. Tính phần chính xác, lấy phần nguyên tới 1đ, rồi phân phần dư theo phần lẻ lớn nhất; nếu bằng nhau dùng khóa dòng ổn định. Không dùng vị trí hàng cuối trên màn hình để nhận dư.

Với G1:

| Dòng | Tiền trước P10 | Tỷ trọng | P10 được phân bổ | Tiền hàng thực trả | Thực trả một chiếc |
|---|---:|---:|---:|---:|---:|
| A × 2 | 600.000đ | 60% | 60.000đ | 540.000đ | 270.000đ |
| B × 2 | 400.000đ | 40% | 40.000đ | 360.000đ | 180.000đ |
| Tổng | 1.000.000đ | 100% | 100.000đ | 900.000đ | Không dùng giá bình quân toàn giỏ |

Bộ dữ liệu này chia hết nên không có dư; điều đó không cho phép bỏ quy tắc làm tròn khỏi hợp đồng. Một ca thành phần độc lập với hai dòng có trọng số bằng nhau và tổng giảm 1đ phải cho phân bổ 1đ/0đ theo khóa ổn định, không 1đ/1đ và không mất đồng giảm. Ca này kiểm cơ chế phân bổ, không bổ sung mã hàng thứ ba vào tình huống chính.

Với V08 đã chạm trần, phân bổ phải dựa trên số giảm thực 120.000đ: A nhận 90.000đ, B nhận 30.000đ. Tiền A là 1.110.000đ cho bốn chiếc, B là 370.000đ cho hai chiếc; tổng 1.480.000đ. Không phân bổ 10% cho từng dòng rồi mới chỉ sửa `D` ở tổng, vì khi ấy dòng và giỏ không còn khớp.

### 7.2. Lưu căn cứ không chỉ lưu tỷ lệ

Dòng đơn cần giữ mã SKU/chào bán, lượng, giá P1 đã nhận, tiền trước giảm, mã chương trình và phiên bản chính sách, số giảm phân bổ, tiền thực trả, quy tắc/phần dư và lượng đã hủy/trả. Cấp đơn giữ địa chỉ/vùng, phí giao đã cam kết và tổng. Một tỷ lệ “10%” không đủ tái hiện số giảm khi có trần hoặc làm tròn.

Không cần chuyển phí giao thành tiền hàng một cách ngầm định. Ở G1 phí gốc 30.000đ được miễn và phí thực thu bằng 0đ; không tồn tại 30.000đ tiền giao đã thu để hoàn. Với đơn có phí thực thu, quyền hoàn phí phải được chốt riêng; bài mẫu quy định trả một phần do khách không hoàn phí giao đã thu và không thu thêm phí mới.

### 7.3. Lượng trả trong cùng một dòng

Nếu một dòng có nhiều chiếc và số tiền không chia đều tới 1đ, cửa hàng cần một cách ổn định xác định phần được hoàn của từng lượng. Có thể lưu các phần tiền theo đơn vị hoặc một quy tắc phân bổ tích lũy có cùng kết quả; điều bắt buộc là tổng mọi phần không vượt tiền dòng, không tính lại phần dư độc lập cho mỗi lần trả.

Trong G1, A/B đều chia hết nên mỗi chiếc có số tiền nêu ở bảng. Trả một A hai lần sẽ dùng hai phần 270.000đ khác nhau; gửi lại cùng yêu cầu trả một A không được coi là lần trả thứ hai.

## 8. Tách giỏ tính lại khỏi đơn đã trả tiền

### 8.1. Hai câu hỏi giống lượng nhưng khác căn cứ

So sánh hai nhánh độc lập:

| Nhánh | Sự kiện | Cách tính | Kết quả |
|---|---|---|---|
| Trước chấp nhận | G1 bỏ một A, còn A × 1 và B × 2 ở D1 | Chạy lại chính sách hiện hành cho giỏ mới | M = 700.000đ, D = 70.000đ, N = 630.000đ, F = 30.000đ, T = 660.000đ |
| Sau mua | O1 đã nhận G1, đã thu 900.000đ, đã giao đủ; khách được chấp thuận trả một A | Dùng thực trả lịch sử của một A, bảo lưu ưu đãi phần giữ | Nghĩa vụ hoàn 270.000đ, phần tiền hàng giữ lại 630.000đ, không phát sinh thêm 30.000đ phí |

Sau mua, 630.000đ là số tiền hàng khách còn chịu cho lượng giữ lại từ giao dịch gốc. Nó không phải tổng của một giỏ mới 660.000đ. Sự khác nhau xuất phát từ chính sách đã cam kết, không phải lỗi cộng hoặc việc cửa hàng “quên tính phí”.

### 8.2. Chuỗi hoàn có kiểm soát

Tiếp tục duy nhất nhánh O1 sau mua: lúc đầu chưa có khoản hoàn nào, chỉ một nguồn thu đã thành công 900.000đ, không có bù chênh hay nghĩa vụ khác.

| Sự kiện kế tiếp | Lượng được chấp thuận trả thêm | Nghĩa vụ hoàn thêm | Tổng hoàn sau khi các khoản liên quan đều thành công | Thu ròng còn lại |
|---|---|---:|---:|---:|
| RT1 | Một A | 270.000đ | 270.000đ | 630.000đ |
| RT2 | Một B | 180.000đ | 450.000đ | 450.000đ |
| RT3 | Một A còn lại và một B còn lại | 450.000đ | 900.000đ | 0đ |

Tổng hoàn tối đa trong chuỗi đúng bằng 900.000đ đã thu. Phí giao gốc đã được miễn nên không có khoản hoàn phí. Hàng đã trả được theo dõi lượng riêng, chưa được cộng về tồn có thể bán trước khi kiểm tra.

Nghĩa vụ hoàn, yêu cầu gửi bên thanh toán và kết quả thành công là ba trạng thái khác nhau. Khi RT1 được chấp thuận nhưng chưa có xác nhận tiền, chỉ được nói “cần hoàn/đang hoàn 270.000đ”. Nếu kết quả chưa rõ, giữ tham chiếu để đối soát, không tạo một khoản hoàn 270.000đ mới chỉ vì khách bấm lại. Chỉ khi có kết quả thành công mới tăng tổng đã hoàn; sự kiện thành công lặp không tăng lần hai.

### 8.3. Hủy trước thu và tiền đến muộn

Nếu O1 chưa thu tiền mà được hủy hợp lệ, giải phóng các quyền giữ đúng một lần; không ghi một khoản hoàn thành công cho số tiền chưa thu. Nếu tiền đến sau khi đơn đã kết thúc, ghi đúng khoản thu có thật, không tự phục hồi đơn hoặc giữ lại tồn. Chính sách mẫu đưa tiền đến muộn vào nghĩa vụ hoàn riêng theo số thực thu; kết quả chưa rõ phải được theo dõi đến cùng.

Không áp chuỗi trả hàng của mục 8.2 đồng thời lên nhánh hủy trước giao. Chúng là các đường đời khác nhau của đơn; cộng cả hai sẽ làm hoàn trùng cùng lượng và cùng số tiền.

## 9. Tính lại an toàn khi phiên bản giỏ, tồn và yêu cầu thay đổi

### 9.1. Phản hồi phải mang đúng phiên bản

Khách đổi G1 thành G2 bằng cách giảm B từ hai xuống một. G2 có tổng 750.000đ ở D1. Nếu phản hồi tính G1 đến sau phản hồi G2, giao diện không được hiện lại 900.000đ hoặc dùng phân bổ của G1 cho lượng G2. Tính toán có thể vẫn chính xác cho G1 nhưng sai ngữ cảnh hiện tại.

Cần theo dõi mã giỏ, phiên bản, bộ dòng/lượng, mã giảm, ngữ cảnh giao và nguồn giá đã dùng. Điểm chấp nhận xác minh đúng phiên bản khách xác nhận; một tổng số đơn lẻ không phải bằng chứng rằng mọi điều kiện của giỏ khớp.

### 9.2. Hai khách tranh bình cuối

Ca độc lập C1: tồn B còn một chiếc, A đủ; hai khách K1 và K2 đều chọn A × 2, B × 1 ở D1, P10 còn hạn. Mỗi giỏ tính thử đều có `T = 750.000đ`; việc thấy cùng tổng này không bảo đảm cả hai được nhận.

Tại điểm nhận đơn, chỉ một khách được giữ B. Kết quả quan sát phải thỏa:

- Tổng lượng B được chấp nhận bằng tối đa một, không âm tồn khả dụng.
- Khách thắng nhận đúng hai A, một B và tổng 750.000đ; chỉ một lần giữ quyền và một nghĩa vụ thu tương ứng.
- Với khách thua, theo chính sách nhận toàn bộ hoặc không nhận, không tạo đơn A × 2 và không thu một khoản tiền cho giỏ đã thất bại.
- Nếu khách thua tự chọn bỏ B rồi đặt lại A × 2, mã P10 không đạt ngưỡng, phí D1 30.000đ, tổng mới 630.000đ. Phải có lựa chọn và xác nhận mới; không tự gọi 630.000đ là “giữ nguyên đơn cũ”.

Nếu công việc nhận đơn mới đang giữ tạm A mà thất bại ở B, quyền giữ tạm của lần thất bại phải kết thúc đúng một lần. Không giải phóng quyền của đơn khác chỉ vì cùng SKU.

### 9.3. Gửi lại cùng yêu cầu đặt hàng

Khách thắng gửi lại mã yêu cầu R1 với cùng nội dung vì không thấy phản hồi. Hệ thống trả cùng đơn và kết quả đã có, không tính lại P10 sau hạn như một giao dịch mới, không giữ thêm B hoặc thu 750.000đ lần hai. Nếu đơn đã chuyển trạng thái thanh toán kể từ phản hồi đầu, kết quả cần phản ánh đúng đơn đó, không nhân đôi giao dịch.

Nếu R1 được gửi lại với B × 2 thay vì B × 1, đây là xung đột nội dung dưới cùng mã, không phải bản sao hợp lệ. Không âm thầm tăng lượng của đơn đã nhận hoặc gia hạn giữ. Khách cần một yêu cầu mới cho thay đổi được phép theo chính sách.

### 9.4. Luồng nghiệp vụ cần kiểm chứng

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và lựa chọn mua"] --> B{"Lượng, giá và chào bán hợp lệ?"}
    B -->|"Không"| X["Báo lỗi đúng dòng, không chấp nhận"]
    B -->|"Có"| C["Tính M và xác minh quyền P10"]
    C --> D{"Đủ dữ kiện và có phương án giao?"}
    D -->|"Chưa đủ hoặc không có"| Y["Nêu trạng thái, chưa có tổng cuối để nhận"]
    D -->|"Có"| E["Tính D, phân bổ, N, F và T cùng phiên bản"]
    E --> F["Trình bày thành phần và nhận xác nhận"]
    F --> G{"Phiên bản và điều kiện vẫn còn hợp lệ?"}
    G -->|"Thay đổi"| A
    G -->|"Còn hợp lệ"| H{"Chấp nhận toàn bộ cùng quyền giữ tồn?"}
    H -->|"Không"| X
    H -->|"Có"| I["Lưu đơn, giá và phân bổ lịch sử"]
    I --> J["Thu đúng tổng; yêu cầu gửi lại dùng cùng kết quả"]
    J --> K["Sau mua: xét lượng trả và thực trả lịch sử"]
```

Sơ đồ không nói rằng bước tính thử đã giữ tồn, cũng không coi gửi lệnh thu là đã thu thành công. Các nhánh thu, hủy và hoàn cần bằng chứng trạng thái riêng. Nếu mất phản hồi tại điểm nhận, phải xác định yêu cầu đã được nhận hay chưa trước khi tạo một giao dịch mới.

## 10. Bộ tiêu chí nghiệm thu và bằng chứng bàn giao

### 10.1. Tiêu chí theo kết quả quan sát

| Mã | Cho trước / Khi | Thì |
|---|---|---|
| AC01 | G1, D1, P10 hợp lệ; yêu cầu tính | M = 1.000.000đ, D = 100.000đ, N = 900.000đ, F = 0đ, T = 900.000đ; hai dòng khớp dữ kiện |
| AC02 | G1; giảm B còn một rồi tính | Đúng V02: 750.000đ; không chỉ trừ 200.000đ từ tổng cũ |
| AC03 | A × 1, B × 2 | Đúng bằng ngưỡng P10 vẫn được giảm 70.000đ; phí 30.000đ; tổng 660.000đ |
| AC04 | A × 1, B × 1 | Không đạt ngưỡng; D = 0đ, T = 530.000đ; lý do mã không áp rõ ràng |
| AC05 | A × 4, B × 2 | Giảm thực đúng trần 120.000đ, không 160.000đ; tổng D1 1.480.000đ |
| AC06 | A × 1, B × 3 ở D1 | Phí 30.000đ dù M = 900.000đ; chứng minh ngưỡng phí dùng N = 810.000đ |
| AC07 | G1 đổi D1 sang D2 | Tiền hàng/giảm không đổi; phí 50.000đ, tổng 950.000đ; kết quả D1 đến muộn không ghi đè |
| AC08 | G1 chưa có đủ địa chỉ | N vẫn hiển thị đúng; F/T cuối chưa xác định; không gọi 900.000đ là tổng cuối hoặc cho chốt thiếu dữ kiện |
| AC09 | G1 ở DX | Không có phương án giao, không tạo đơn với phí mặc định 0đ |
| AC10 | Nhập lượng âm, số lẻ chiếc hoặc vượt 20; hoặc bỏ chọn dòng | Lượng sai được báo lỗi, không tự sửa; dòng bỏ chọn không góp M/giảm/ngưỡng |
| AC11 | G1 bỏ P10 hoặc được xác định mã đã hết hạn trước chấp nhận | T mới 1.000.000đ được trình bày; không thu khác tổng cũ nếu chưa có xác nhận lại |
| AC12 | Khách xác nhận V02 ở P1 nhưng A đã đổi lên 320.000đ trước nhận | Đưa ra tổng P2 786.000đ và yêu cầu xác nhận; không tự nhận theo 750.000đ hoặc thu 786.000đ không có đồng ý |
| AC13 | C1 hai khách tranh B cuối | Tối đa một B được nhận; bên thua không phát sinh đơn/thu một phần ngoài lựa chọn, không để giữ tạm treo |
| AC14 | R1 thành công rồi gửi lại cùng mã và nội dung | Cùng đơn/kết quả, không giữ/thu hoặc dùng lượt P10 lần hai; đổi nội dung dưới R1 được phát hiện xung đột |
| AC15 | Phản hồi G1 đến muộn sau G2 | Không ghi đè tiền hoặc phân bổ của G2; điểm nhận bảo vệ đúng phiên bản đã xác nhận |
| AC16 | O1 đã thu/giao G1; chấp thuận RT1 trả một A | Nghĩa vụ hoàn 270.000đ, phần giữ 630.000đ, không thu lại phí giao hoặc chạy lại ngưỡng P10 |
| AC17 | RT1 chưa rõ kết quả rồi nhận thành công lặp | Theo dõi một nghĩa vụ/tham chiếu; chỉ ghi đã hoàn 270.000đ một lần, không hoàn trùng |
| AC18 | Chuỗi RT1, RT2, RT3 và ca phân bổ dư độc lập | Tổng hoàn O1 không quá 900.000đ, hoàn hết đúng 900.000đ; tổng phân bổ dư thành phần bảo toàn số giảm gốc |

### 10.2. Bằng chứng không chỉ là ảnh tổng tiền

Một ca đầu-cuối cần lưu đầu vào giỏ, giá/phiên bản chính sách, vùng giao, thời điểm quyết định, thành phần `LA/LB/M/D/N/F/T`, phân bổ và trạng thái quyết định. Ca chốt đơn bổ sung mã yêu cầu, mã đơn và quyền giữ; ca thanh toán/hoàn bổ sung nghĩa vụ, tham chiếu và kết quả thực tế. Chỉ lưu dữ liệu người nhận tối thiểu cần để chứng minh vùng giao, không đưa địa chỉ thật không cần thiết vào báo cáo học tập.

Với ca đồng thời, cần kết quả của cả hai phía cùng lượng tồn được cam kết, không chỉ ảnh của khách thắng. Với ca phản hồi cũ, cần bằng chứng thứ tự phát/nhận và phiên bản hiện trên giao diện. Với ca tiền, phải phân biệt số dự kiến, số đã yêu cầu xử lý và số đã thành công.

## Lỗi thường gặp và cách sửa

| Lỗi đặc tả hoặc kiểm thử | Hậu quả trong bài | Cách sửa |
|---|---|---|
| Chỉ trừ giá niêm yết khi bỏ một chiếc | V02 thành 700.000đ thay vì 750.000đ | Tính lại quyền giảm và phí từ phiên bản mới, đối chiếu từng mốc |
| Gọi cả M và N là “tạm tính” | Xét nhầm ngưỡng mã hoặc miễn phí | Gắn tên, công thức và thời điểm rõ cho từng lớp tiền |
| Xét P10 trên tổng gồm phí | Phí giúp một giỏ thiếu tiền hàng đạt mã, có thể tạo vòng tính | Chốt M là tiền hàng trước P10, loại phí |
| Xét miễn phí D1 trên M | V07 được miễn sai dù N chỉ 810.000đ | Chứng minh ngưỡng phí bằng ca phân biệt được M và N |
| Luôn giảm 120.000đ | G1 bị giảm quá mức 10% | Tính tỷ lệ rồi chặn ở trần, không coi trần là lợi ích cố định |
| Phân bổ 10% mỗi dòng dù giỏ đã chạm trần | Dòng không cộng về tổng giảm 120.000đ | Phân bổ số giảm thực sau trần theo trọng số đã chọn |
| Chưa biết địa chỉ thì phí bằng 0đ | Khách tưởng được miễn và có thể bị thu thêm không được xác nhận | Dùng trạng thái chưa xác định, tách tiền hàng đã biết khỏi tổng cuối |
| Dùng phản hồi cũ cho giỏ hoặc địa chỉ mới | Hiện sai phí/tổng, khách xác nhận nhầm | Gắn phiên bản đầu vào và loại bỏ kết quả cũ khỏi trạng thái hiện hành |
| Coi tổng tính thử là quyền giữ chiếc cuối | Cả hai khách cùng được nhận dù chỉ một B | Kiểm và nhận cam kết tại điểm có thẩm quyền, kiểm tổng lượng hai phía |
| Gửi lại là một đơn mới | Giữ tồn, lượt mã và thu tiền trùng | Nối cùng ý định/nội dung vào kết quả cũ; phát hiện mã cũ với nội dung khác |
| Trả sau mua thì chạy lại giỏ hiện tại | Thu thêm phí hoặc hoàn sai thực trả | Bám phân bổ và chính sách gốc, tách trước/sau điểm chấp nhận |
| Gửi lệnh hoàn là đã hoàn | Báo sai kết quả và dễ tạo hoàn trùng khi chờ lâu | Tách nghĩa vụ/yêu cầu/kết quả, theo dõi tham chiếu chưa rõ |

## Bài thực hành

### Bài 1. Lập bảng tiền và giải thích một tổng tăng phí

Dùng hai SKU A giá 300.000đ/chiếc, B giá 200.000đ/chiếc tại P1; P10 hợp lệ giảm 10% từ M ≥ 700.000đ, trần 120.000đ. Phí D1 30.000đ và miễn khi N ≥ 900.000đ; phí D2 50.000đ và miễn khi N ≥ 1.200.000đ. M là tiền hàng trước mã, N là tiền hàng sau mã; phân bổ giảm theo tỷ trọng tiền trước mã. Không có thuế tách riêng hoặc thành phần khác. Các giỏ dưới đây độc lập:

1. G-A có A × 3, B × 1 ở D1. Tính M, D, N, F, T và phần giảm phân bổ mỗi dòng.
2. G-B có A × 2, B × 3 ở D2. Tính cùng các mốc; giải thích vì sao tổng tiền hàng trước giảm 1.200.000đ chưa đủ miễn phí D2.
3. G-C có A × 2, B × 2 ở D1 rồi khách bỏ một B **trước chấp nhận**. Mức giảm tổng từ trước đến sau là bao nhiêu, và vì sao không bằng 200.000đ?
4. Viết một ca nghiệm thu bắt được lỗi xét miễn phí giao trên M thay vì N, dùng đúng hai SKU và giá P1.

<details>
<summary>Hướng tự đối chiếu Bài 1</summary>

1. G-A có M = 1.100.000đ, D = 110.000đ, N = 990.000đ, F = 0đ, T = 990.000đ. A nhận giảm 90.000đ trên 900.000đ, B nhận 20.000đ trên 200.000đ; thực trả A 810.000đ, B 180.000đ. Không chạm trần.
2. G-B có M = 1.200.000đ, D = 120.000đ, N = 1.080.000đ, F = 50.000đ, T = 1.130.000đ. Ngưỡng phí D2 xét N, không M; 1.080.000đ còn thấp hơn 1.200.000đ. A/B mỗi dòng 600.000đ, mỗi dòng nhận giảm 60.000đ và còn 540.000đ.
3. Trước đổi là G1 tổng 900.000đ; sau đổi V02 tổng 750.000đ. Tổng giảm 150.000đ vì tiền hàng sau giảm bớt 180.000đ nhưng phát sinh phí giao 30.000đ. Không dùng hoàn lịch sử ở ca trước nhận này.
4. Một ca phù hợp: A × 1, B × 3, P10 hợp lệ, D1. M = 900.000đ nhưng N = 810.000đ; kỳ vọng F = 30.000đ và T = 840.000đ. Kết quả F = 0đ chỉ vì M đạt 900.000đ phải bị đánh trượt.

</details>

### Bài 2. Cùng lượng giữ lại, giỏ mới khác hoàn sau mua

Một đơn O2 đã nhận A × 4, B × 2 tại P1: A 300.000đ/chiếc, B 200.000đ/chiếc. P10 hợp lệ giảm 10% trên tiền hàng trước mã từ 700.000đ, tối đa 120.000đ; địa chỉ D1 thu phí 30.000đ và miễn khi tiền hàng sau mã từ 900.000đ. Không có thành phần khác. O2 đã thu đủ 1.480.000đ và giao đủ; tiền giảm thực 120.000đ phân bổ theo giá trị tiền hàng trước giảm: A 90.000đ, B 30.000đ. Phí thực thu 0đ. Không có khoản hoàn, bù hoặc tranh chấp trước đó. Khi khách được chấp thuận trả một phần, bảo lưu giảm của lượng giữ lại, không tính lại ngưỡng và không truy thu phí giao.

1. Tính thực trả một A và một B của O2.
2. Khách trả một A và một B, cả hai được chấp thuận. Tính nghĩa vụ hoàn và tiền hàng còn giữ.
3. Một người khác tạo **giỏ mới độc lập** A × 3, B × 1 ở D1, cùng P1 và P10. Tính tổng mới và giải thích chênh lệch với tiền giữ của O2.
4. Bên thanh toán chưa trả kết quả lần hoàn thứ nhất, khách gửi lại cùng yêu cầu. Kết quả cần theo dõi là gì? Nếu thành công được báo hai lần thì tổng đã hoàn bằng bao nhiêu?

<details>
<summary>Hướng tự đối chiếu Bài 2</summary>

1. A thực trả 1.200.000đ − 90.000đ = 1.110.000đ cho bốn chiếc, tức 277.500đ/chiếc. B thực trả 400.000đ − 30.000đ = 370.000đ cho hai chiếc, tức 185.000đ/chiếc.
2. Nghĩa vụ hoàn 277.500đ + 185.000đ = 462.500đ. Tiền hàng giữ lại 1.480.000đ − 462.500đ = 1.017.500đ, gồm ba A 832.500đ và một B 185.000đ. Không có phí thực thu để hoàn.
3. Giỏ mới M = 1.100.000đ, D = 110.000đ, N = 990.000đ, F = 0đ, T = 990.000đ. O2 từng chạm trần nên tỷ lệ giảm hiệu dụng của nó thấp hơn 10%; tiền giữ lịch sử không được thay thành giá của giỏ mới. Chênh lệch 27.500đ không tự trở thành khoản thu/hoàn bổ sung.
4. Một nghĩa vụ hoàn 462.500đ được gắn với đúng dòng/lượng và một chuỗi xử lý có tham chiếu, trạng thái chưa rõ/đang xử lý. Gửi lại không tạo nghĩa vụ mới. Sau xác nhận thành công lặp, tổng đã hoàn vẫn chỉ 462.500đ; tiền giữ còn 1.017.500đ.

</details>

### Bài 3. Đặc tả phiên bản, chiếc cuối và hạn mã

Dùng P1: A 300.000đ/chiếc, B 200.000đ/chiếc; P10 giảm 10% trên tiền hàng M từ 700.000đ, tối đa 120.000đ. Tiền sau mã N dùng xét phí: D1 thu 30.000đ, miễn từ N ≥ 900.000đ; D2 thu 50.000đ, miễn từ N ≥ 1.200.000đ. Không có khoản khác, tồn A đủ, mã đúng quyền. Trong ca C-A độc lập, B chỉ còn một chiếc. K1/K2 đều có A × 2, B × 1 ở D1 và cùng xác nhận khi P10 còn hiệu lực; cửa hàng chỉ nhận toàn bộ hoặc không nhận gì. Trong ca C-B độc lập, G1 có A × 2, B × 2 ở D1 được báo giá lúc 09:59:50, nhưng cửa hàng chưa chấp nhận; P10 có hiệu lực tới trước 10:00:00 cùng ngày giả định, múi giờ UTC+07:00. Không có quyền giữ mã qua hạn. Ca đổi địa chỉ ở câu 5 độc lập và P10 còn hiệu lực.

1. Viết kết quả tiền của giỏ tính thử trong C-A và bất biến lượng B được chấp nhận của cả hai khách.
2. Khách thua C-A chọn bỏ B rồi xác nhận một yêu cầu mới khi P10 vẫn còn hạn. Tính tổng và nêu việc nào không được tự thực hiện trước lựa chọn ấy.
3. Khách thắng gửi lại đúng mã/cùng nội dung sau 10:00:00. Kết quả có phải bị bỏ P10 và tính lại hay không? Nếu đổi lượng bằng mã cũ thì xử lý khác gì?
4. C-B được gửi tới điểm chấp nhận đúng 10:00:00. Tổng nào phải trình bày lại và trước khi khách xác nhận có được thu tiền không?
5. Trong một ca D1→D2 của G1, phản hồi D2 về trước phản hồi D1. Viết kết quả cuối cần hiển thị và hai dữ kiện tối thiểu giúp phát hiện phản hồi cũ.

<details>
<summary>Hướng tự đối chiếu Bài 3</summary>

1. M = 800.000đ, D = 80.000đ, N = 720.000đ, F = 30.000đ, T = 750.000đ. Tổng lượng B của các đơn được nhận không vượt một; chỉ tối đa một khách nhận đủ giỏ, khách thua không có đơn một phần hoặc khoản thu ngoài ý muốn.
2. Chỉ A × 2 có M = 600.000đ, không đạt ngưỡng mã, N = 600.000đ, F = 30.000đ, T = 630.000đ. Không tự bỏ B, đặt A, thu 630.000đ hoặc gọi đó là đơn cũ trước khi khách chọn và xác nhận bộ tiền mới.
3. Không tính lại giao dịch thành công như mua mới. Trả cùng đơn và kết quả đã được nhận, không giữ/thu/dùng lượt thêm. Cùng mã nhưng đổi lượng là xung đột nội dung cần nhận diện; không âm thầm tăng lượng hoặc gia hạn quyền.
4. Mã không còn hợp lệ ở điểm quyết định mới; G1 không P10 có M/N = 1.000.000đ, D = 0đ, phí D1 vẫn 0đ, T = 1.000.000đ. Cần trình bày và xác nhận lại; chưa có xác nhận thì không tự thu tổng mới.
5. D2 cuối có M = 1.000.000đ, D = 100.000đ, N = 900.000đ, F = 50.000đ, T = 950.000đ. Phiên bản giỏ/ngữ cảnh và định danh vùng/phiên bản địa chỉ giúp loại phản hồi D1 cũ; kết quả D1 không được ghi đè trạng thái hiện hành thành 900.000đ.

</details>

### Bài 4. Thiết kế bộ tính khi trần giảm và phí vùng cùng thay đổi

Ca độc lập của cửa hàng Nắng, **không dùng P1/P10 hoặc D1/D2 của bài mẫu**: A giá 320.000đ/chiếc, B giá 180.000đ/chiếc, cùng nhà bán, cùng nhóm giao. Mã P12 đúng quyền, còn hạn, giảm 12% trên M là tiền hai dòng trước mã khi M ≥ 800.000đ, tối đa 100.000đ. Không có thuế tách riêng hay giảm khác. Phân bổ số giảm thực theo tỷ trọng tiền trước mã; bước tiền 1đ, half-up, phần dư lớn nhất và khóa dòng ổn định. N = M − D. Vùng X thu 25.000đ, miễn từ N ≥ 1.000.000đ; vùng Y thu 45.000đ, miễn từ N ≥ 1.200.000đ. Chưa rõ địa chỉ thì phí/tổng cuối chưa xác định. Hai SKU đủ tồn, chỉ nhận toàn bộ giỏ đã xác nhận, yêu cầu tính thử không tạo cam kết.

1. Giỏ N1 gồm A × 2, B × 2 ở X. Lập bảng M/D/N/F/T và phân bổ giảm, thực trả mỗi dòng và mỗi chiếc. Nêu một dấu hiệu chứng minh đã áp trần chứ không giảm đều 12% từng dòng.
2. N1 đổi sang Y, sau đó giảm B còn một **trước chấp nhận**. Lập hai bộ tiền nối tiếp. Phản hồi X của N1 đến cuối cùng có được thay phí hiện tại không? Nêu tối thiểu hai dữ kiện để quyết định.
3. Nhánh độc lập O-N: A × 2, B × 2 được nhận ở Y với P12, thu đủ một nguồn và giao đủ. Sau mua, bảo lưu giảm của phần giữ, không thu thêm và không hoàn phí giao đã thu; chưa có hoàn/bù khác. Chấp thuận trả một A. Tính nghĩa vụ hoàn, tiền hàng giữ, phí giữ và thu ròng sau hoàn thành công. Giải thích vì sao không chạy lại ngưỡng.
4. Viết ba Given–When–Then: tổng hiển thị cũ nhưng địa chỉ mới; cùng mã đặt hàng/cùng nội dung gửi lại sau thành công; kết quả RF-N hoàn một A đến hai lần. Mỗi tiêu chí phải nêu tác động tiền hoặc cam kết không được phát sinh.
5. Trong ca khác chưa nhận đơn, quyền P12 không xác minh được. Đề xuất trạng thái tiền và hành động của khách; phân biệt với kết quả chắc chắn không đạt ngưỡng. Không tự đặt một tổng khác thay khách.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. N1 có A 640.000đ, B 360.000đ, M = 1.000.000đ. Giảm thô 120.000đ bị chặn ở 100.000đ; N = 900.000đ, F-X = 25.000đ, T = 925.000đ. Giảm phân bổ A 64.000đ, B 36.000đ; thực trả A 576.000đ/2 = 288.000đ mỗi chiếc, B 324.000đ/2 = 162.000đ mỗi chiếc. Tổng giảm dòng bằng 100.000đ, không phải 76.800đ + 43.200đ = 120.000đ; đây là bằng chứng trần tác động xuống dòng chứ không chỉ sửa số ở tổng.
2. Đổi sang Y nhưng giữ lượng: M/D/N giữ 1.000.000/100.000/900.000đ; F = 45.000đ, T = 945.000đ. Sau giảm B còn một: M = 820.000đ, D = 98.400đ chưa chạm trần, N = 721.600đ, F = 45.000đ, T = 766.600đ. Phản hồi X cũ không được ghi đè; phải so phiên bản giỏ/lượng cùng định danh vùng hoặc phiên bản địa chỉ, không chọn theo thứ tự phản hồi tới sau. Tổng được xác nhận phải thuộc ngữ cảnh hiện tại.
3. O-N đã thu 945.000đ. Một A có thực trả lịch sử 288.000đ nên nghĩa vụ hoàn là 288.000đ. Tiền hàng giữ = 900.000 − 288.000 = 612.000đ; phí giữ 45.000đ; sau xác nhận hoàn, thu ròng = 657.000đ. Đối chiếu `945.000 = 288.000 + 612.000 + 45.000`. Chính sách sau mua bảo lưu phân bổ; giá trị của giỏ mới hay ngưỡng phí mới không được viết lại giao dịch đã nhận.
4. Có thể viết: **(a)** Given N1 cũ ở X có tổng 925.000đ nhưng vùng hiện tại đã là Y; When gửi xác nhận cũ; Then yêu cầu xác nhận tổng 945.000đ, không nhận/thu 925.000đ như ngữ cảnh Y và không tự thu 945.000đ khi chưa có đồng ý. **(b)** Given một mã yêu cầu đã tạo đúng O-N; When gửi lại cùng mã/cùng nội dung; Then trả O-N với trạng thái hiện có, không thêm đơn, giữ tồn, lượt mã hoặc nghĩa vụ thu 945.000đ. **(c)** Given RF-N của một A được xác nhận thành công; When nhận lại cùng kết quả; Then tổng đã hoàn vẫn 288.000đ, thu ròng 657.000đ, lượng trả vẫn một và không tạo hoàn mới. Các ca (a) và (b)/(c) là nhánh riêng, không ép đi qua một giao dịch đã bị từ chối.
5. Khi chưa rõ quyền, có thể công bố M đã biết nhưng đánh dấu ưu đãi đang kiểm tra, chưa cho xác nhận tổng cuối với mã. Cho thử lại hoặc khách chủ động bỏ mã để nhận một báo giá mới và xác nhận. Không gọi D = 0đ là kết luận chắc chắn từ timeout. Ngược lại, khi có bằng chứng M dưới 800.000đ thì mã không áp, D = 0đ có căn cứ; nếu địa chỉ hợp lệ có thể trình bày tổng không giảm để khách quyết định mua.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một tên “tạm tính” cho M và N làm bộ nghiệm thu mất khả năng bắt lỗi ngưỡng?
2. Trần phần trăm khác ngưỡng tối thiểu ở đầu vào và kết quả nào? Vì sao chỉ kiểm giỏ cơ sở chưa đủ?
3. D0 có phí chưa xác định, còn D1 có phí 0đ do miễn. Hai trạng thái đó khác gì ở quyền xác nhận đơn?
4. Vì sao một lần tính thử đúng chưa chứng minh khách đã giữ được hàng hoặc giữ được mã tới sau hạn?
5. Lượng hàng giữ lại sau trả bằng lượng của một giỏ mới có bắt buộc chịu cùng số tiền không? Cần căn cứ nào để giải thích?
6. Tại sao báo hoàn thành công lặp và hai lần trả hàng khác nhau phải được nhận diện khác nhau, kể cả khi số tiền bằng nhau?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. M là tiền trước P10 dùng xét mã, N là tiền sau mã dùng xét phí. Tên chung che mất thời điểm và thành phần; cần lưu cả hai và dùng ca M đạt ngưỡng nhưng N chưa đạt để phát hiện lấy sai cơ sở.
2. Ngưỡng quyết định có quyền giảm hay không; trần giới hạn số giảm sau tính tỷ lệ. Giỏ cơ sở chỉ dùng 100.000đ dưới trần 120.000đ nên không bắt được lỗi bỏ trần; phải có ca đúng trần, vượt trần và thiếu ngưỡng riêng.
3. D0 chưa có bằng chứng để chốt phí/tổng cuối; D1 đã có phương án giao và kết luận miễn hợp lệ. Gán cả hai là 0đ biến thiếu dữ kiện thành lời hứa miễn, làm khách xác nhận một tổng không có căn cứ.
4. Tính thử không tạo quyền giữ theo chính sách mẫu; tồn và hạn mã có thể đổi trước điểm nhận. Ca chấp nhận cần chứng minh thời gian có thẩm quyền, phiên bản khách đồng ý và lượng cam kết, không dùng ảnh báo giá làm bằng chứng giữ.
5. Không. Giỏ mới dùng điều kiện hiện hành trên lượng mới, còn giao dịch cũ giữ phân bổ/chính sách đã cam kết. Cần nguồn giá, số giảm sau trần, phân bổ từng lượng, phí thực thu và chính sách sau mua để giải thích khoản giữ, không tự truy thu chênh lệch.
6. Kết quả lặp cùng nghĩa vụ/tham chiếu không làm tăng tiền hoặc lượng trả; hai yêu cầu trả khác nhau có thể dùng hai phần lượng còn quyền riêng. Chỉ so số tiền sẽ hoặc hoàn trùng, hoặc chặn nhầm lần trả hợp lệ; phải đối chiếu dòng/lượng, mã yêu cầu và lũy kế quyền đã dùng/đang xử lý.

</details>

## Checklist nghiệm thu

- [ ] Gói dữ liệu ghi đúng hai SKU, đơn vị chiếc, giá/phiên bản, lượng và ca độc lập cần khôi phục; không tự sửa giá để dựng biên giả.
- [ ] Bảng mỗi phiên bản đối chiếu được `LA + LB = M`, `M − D = N`, `N + F = T` khi đủ dữ kiện.
- [ ] Quyền P10, cơ sở M, dấu bằng 700.000đ, trần 120.000đ và hạn UTC+07:00 có ca kiểm riêng.
- [ ] Miễn phí D1/D2 dùng N sau giảm, có ca M đạt nhưng N không đạt và ca đúng bằng từng ngưỡng.
- [ ] D0 chưa xác định và DX không phục vụ không bị biến thành miễn phí hoặc đơn được phép nhận.
- [ ] Đổi lượng, bỏ chọn, bỏ mã hoặc đổi địa chỉ tạo kết quả đúng phiên bản và giải thích đúng thành phần thay đổi.
- [ ] Phản hồi giá/giỏ/địa chỉ cũ không ghi đè trạng thái hiện hành; xác nhận cũ không được dùng để tự thu tổng mới.
- [ ] Tổng phân bổ giảm bằng số giảm thực sau trần; phân bổ dòng/lượng và phần dư có khóa ổn định để tái hiện.
- [ ] Ca tranh B cuối chứng minh kết quả cả hai phía, tối đa một B được nhận và không để giữ tạm hoặc đơn một phần trái chính sách.
- [ ] Cùng mã/cùng nội dung gửi lại không thêm đơn, giữ, lượt mã hoặc khoản thu; cùng mã/khác nội dung được nhận diện xung đột.
- [ ] Trả sau mua dùng đúng thực trả từng lượng, bảo lưu chính sách đã chốt; không tự tính lại ngưỡng hay thu thêm phí của giỏ mới.
- [ ] Nghĩa vụ, yêu cầu và kết quả hoàn được tách riêng; lũy kế lượng/tiền không tăng khi nhận lại kết quả và hoàn hết không vượt số thực thu.

## 11. Kết luận và gói bàn giao

Bài thực hành đạt yêu cầu khi một người khác có thể dùng đúng hai SKU, cùng giá, cùng lượng, cùng ngưỡng và cùng vùng để tái hiện mọi số tiền, rồi giải thích được chênh lệch giữa các phiên bản. Tổng cuối đúng nhưng không truy được tiền giảm, phí giao hoặc phần hoàn chưa đủ chứng minh giỏ đúng.

Gói bàn giao cần đặt cạnh nhau bảng dữ kiện chuẩn, công thức có tên mốc tiền, ma trận V/B, phân bổ dòng/lượng, tiêu chí AC và bằng chứng trạng thái. Ghi rõ ca độc lập nào phải khôi phục dữ liệu và chuỗi nào được phép nối tiếp. Trước chấp nhận, tính lại để bảo vệ lựa chọn hiện tại của khách; sau chấp nhận, giữ lịch sử để bảo vệ tiền của từng phần đã mua. Đó là ranh giới giúp một giỏ đơn giản không biến thành tranh chấp khó đối soát.

## Tài liệu tham khảo

Các tài liệu sau dùng để đối chiếu cấu phần nghiệp vụ và đặt câu hỏi kiểm thử. Giá, ngưỡng, trần, P10/P12, chính sách bảo lưu sau mua và quyền giữ trong bài là hợp đồng giả định, không phải tuyên bố mặc định của Shopify.

1. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount). Tra cứu phạm vi giảm phần trăm/tiền cố định và yêu cầu tối thiểu để phân biệt tiền hàng với phí giao.
2. [Shopify Help Center — Free shipping discounts](https://help.shopify.com/en/manual/discounts/discount-types/free-shipping). Đối chiếu điều kiện miễn phí giao, ngưỡng mua và quan hệ với các khoản giảm khác.
3. [Shopify Help Center — Setting up shipping zones and rates](https://help.shopify.com/en/manual/fulfillment/setup/shipping-rates/setting-up-shipping-rates). Tra cứu vùng và biểu phí để thiết kế ca đổi địa chỉ, ngưỡng phí và phương án giao.
4. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Đối chiếu hoàn một phần và xử lý phí giao riêng; dùng để rà bằng chứng tiền sau mua.
