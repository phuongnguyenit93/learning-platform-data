# Nghiệm thu tính tiền tại các ngưỡng và trường hợp có sai số làm tròn

> **Trọng tâm:** Thiết kế bộ nghiệm thu để chứng minh đúng quyền áp dụng, cơ sở ngưỡng, cấp làm tròn và phân bổ của từng dòng mua. **Nguyên tắc cốt lõi:** Tổng cuối khớp chưa đủ; mọi ca biên, lần gửi lại và khoản hoàn từng phần phải truy được về đúng phiên bản và quyền tiền lịch sử.

## Mục tiêu học tập

- Xây hợp đồng tính tiền nêu rõ tập góp ngưỡng, dấu so sánh, cấp làm tròn và khóa nhận phần dư.
- Tính bộ kỳ vọng dưới, tại và trên từng ngưỡng từ đúng giá trị được xét, thay vì dùng một bộ tổng cho mọi quyết định.
- Kiểm chứng tổng nguồn, phân bổ dòng và suất lượng bằng các ca làm tròn độc lập có thể tái hiện.
- Thiết kế bằng chứng phân biệt giỏ tính lại trước cam kết với tiền của đơn đã nhận và quyền hoàn từng phần.
- Nghiệm thu tranh lượng cuối, gửi lại, phản hồi cũ và hoàn đang chờ mà không nhân đôi hàng hoặc tiền.

## 1. Bối cảnh của bộ nghiệm thu: đúng từng quyền lợi, không chỉ đúng tổng

Một giỏ ngay dưới ngưỡng mã giảm có thể phải trả nhiều hơn giỏ vừa đạt ngưỡng. Một đồng phân bổ dư có thể quyết định số tiền được hoàn khi khách trả một chiếc. Hai cách tính sai cũng có thể bù nhau để tổng cuối cùng trông đúng. Vì vậy, nghiệm thu tính tiền cần chứng minh cả **quyền áp dụng**, **thứ tự tính**, **tiền của từng dòng** và **căn cứ của giao dịch đã được nhận**.

Bài này xây một bộ nghiệm thu thương mại điện tử có dữ liệu cố định, kết quả tính tay và bằng chứng đủ để nhóm phát triển, kiểm thử và vận hành cùng đối chiếu. Phạm vi là giỏ hàng và các dòng đơn: ngưỡng ưu đãi, ngưỡng phí giao, giới hạn giảm, cấp làm tròn, phân bổ phần dư, yêu cầu đặt gửi lại, tranh lượng cuối và hoàn một phần. Không lấy giá đang bán hôm nay để tính lại quyền hoàn của một đơn cũ.

Đầu ra cần tạo gồm:

- Một hợp đồng tính tiền chỉ rõ cơ sở của từng ngưỡng, dấu bằng, cấp làm tròn và đơn vị tiền.
- Một bộ dữ liệu gốc cùng các ca độc lập ở ngay dưới, đúng tại và ngay trên mỗi biên.
- Bảng kỳ vọng cho tiền trước giảm, giảm từng phần, tiền sau giảm, phí và số phải trả theo từng nguồn.
- Bộ bằng chứng nối từ phiên bản giỏ được xác nhận đến dòng đơn và các lần hoàn.
- Các ca đồng thời chứng minh kết quả đúng không bị phá khi khách hoặc bên thanh toán gửi lại yêu cầu.

**Nguyên tắc nghiệm thu:** phép tính chỉ đạt khi đúng đối tượng, đúng phiên bản và đúng giai đoạn cam kết. Tổng đúng nhưng giảm nhầm dòng, dùng ngưỡng sai hoặc hoàn sai một chiếc vẫn là lỗi phải xử lý.

## 2. Khóa hợp đồng tính tiền trước khi sinh dữ liệu biên

### 2.1. Gọi tên từng mốc tiền

Dùng các ký hiệu sau cho bộ mẫu chính. Các giá trị đều là số đồng Việt Nam nguyên, không đổi tiền tệ và không cộng thêm thuế ở bộ mẫu này.

| Ký hiệu | Ý nghĩa | Không được nhầm với |
|---|---|---|
| `G_i` | Giá trị nền của dòng i sau khi chọn đúng SKU, nhà bán, giá và lượng | Giá thấp nhất của sản phẩm cha |
| `L_i` | Giảm trực tiếp của dòng i; bộ mẫu chính bằng 0 | Mã giảm của toàn giỏ |
| `E_i` | Tiền dòng đủ điều kiện góp ngưỡng, sau giảm dòng và trước mã giỏ | Tiền đã trừ mã giỏ |
| `S` | Tổng `E_i` của đúng tập dòng góp ngưỡng | Tổng bao gồm phí giao hoặc số dư dùng trả |
| `D` | Số tiền được giảm thực tế của mã giỏ | Giá trị danh nghĩa của mã hoặc nguồn thanh toán |
| `D_i` | Phần D được phân bổ cho dòng i | Một lần áp thêm ưu đãi ở dòng |
| `N_i` | Tiền hàng ròng của dòng: `G_i - L_i - D_i` | Số còn phải thu riêng bằng thẻ |
| `N` | Tổng tiền hàng ròng của giỏ | Tổng cuối gồm phí giao |
| `F` | Phí giao ròng phải trả theo địa bàn và ngưỡng đã chọn | Giá trị được dùng để xét mã giỏ |
| `T` | Nghĩa vụ phải trả của giỏ: `N + F` | Tiền thẻ khi khách còn dùng nguồn khác |

Nếu một chương trình chỉ tính hàng của một nhà bán, tập góp `S` phải loại các dòng ngoài phạm vi dù tổng toàn giỏ lớn hơn ngưỡng. Bộ mẫu chính chỉ có nhà bán S1 và cả hai SKU đều thuộc tập góp và tập nhận giảm. Ca mở rộng phải ghi rõ khi giả định này thay đổi.

### 2.2. Chính sách mẫu P1 có thể kiểm chứng

Các quy tắc dưới đây là **chính sách giả định của bài tập**, không phải mặc định của nền tảng bán hàng hay quy định thuế hiện hành.

1. Khách đã xác minh thuộc nhóm được dùng mã V10. Mã có hiệu lực từ 09:00 đến trước 10:00 ngày 21/12/2026, múi giờ Asia/Ho_Chi_Minh. Ca số học được cố định ở 09:30, chưa có lượt dùng trước đó và chương trình còn hạn mức.
2. V10 yêu cầu `S >= 500.000đ`. Cơ sở S là tiền hàng đủ điều kiện sau giảm trực tiếp của dòng, trước V10, không gồm phí và không trừ nguồn thanh toán.
3. Nếu đạt, số giảm là 10% S, tối đa 60.000đ và không vượt tiền hàng được hưởng. Giới hạn được áp vào giá trị giảm chưa làm tròn; sau đó làm tròn half-up tới một đồng. Nếu không đạt, D bằng 0 và lý do không đạt được lưu riêng.
4. D được tính **một lần ở cấp giỏ**, sau đó phân bổ theo E_i bằng phương pháp phần dư lớn nhất. Đồng hạng nhận dư theo mã dòng ổn định tăng dần, không theo vị trí hiển thị.
5. Địa bàn Z1 có phí cơ sở 30.000đ. Miễn phí khi `N >= 500.000đ`, tức xét tiền hàng **sau mã giỏ**. Nếu chưa đủ địa chỉ để xác định địa bàn, F là chưa xác định, không phải 0.
6. Giá và lượng đã dùng để nhận đơn được lưu cùng phân bổ. Trước nhận đơn, thay giỏ phải tính lại và xác nhận đúng tổng mới. Sau nhận đơn, đổi bảng giá không tự sửa tiền của giao dịch đó.
7. Trong ca trả hàng mẫu, ưu đãi của phần giữ lại được bảo lưu. Phí giao đã thực hiện không được hoàn. Hoàn tiền hàng bám số thực trả của lượng gốc; không xét lại ngưỡng V10 bằng phần hàng còn giữ.
8. Số lượng A và B là số nguyên, từ 1 đến 10 cho mỗi SKU trong một lần mua; các dòng trùng cùng SKU/nhà bán/quy tắc giá phải được gộp khi kiểm giới hạn. Không tự sửa 1,5 thành 1 hoặc 2.

Phải chốt thêm chính sách khi đổi địa bàn, dùng nhiều mã, hủy trước giao hoặc có nhiều nhà bán. Không tự dùng kết quả của một nhánh cho nhánh chưa được định nghĩa.

Trong bài này, **half-up** cho số tiền không âm nghĩa là phần đúng nửa bước tiền được làm tròn lên: 0,5đ thành 1đ, còn 0,4đ thành 0đ. **Phần dư lớn nhất** nghĩa là chia tổng theo tỷ trọng, lấy phần nguyên theo bước tiền trước, rồi phát từng bước tiền còn thiếu cho các phần có dư lớn hơn; đồng hạng dùng khóa ổn định đã công bố. Không cộng tổng các phần được làm tròn tùy ý để thay thế tổng nguồn có thẩm quyền.

### 2.3. Thứ tự tính đã chọn

```text
Chọn đúng dòng và lượng hợp lệ
→ Chọn giá hợp lệ của cùng ngữ cảnh
→ Tính G_i, giảm dòng L_i và tiền đủ điều kiện E_i
→ Tính S, xét quyền/ngưỡng V10
→ Tính D một lần, áp trần, làm tròn
→ Phân bổ D_i tới dòng và phần lượng
→ Tính N_i và N
→ Xác định địa bàn, xét miễn phí bằng N, tính F
→ Tính T
→ Phân bổ nguồn trả theo lựa chọn được xác nhận
```

Thứ tự này không cho phép dùng T để xét mã, dùng số còn lại trên thẻ để xét phí hoặc dùng D_i đã làm tròn độc lập để suy ngược D. Nếu giao diện và dịch vụ giá dùng hai thứ tự khác nhau, bảng kiểm ở phần 5 sẽ phát hiện ngay cả khi một vài giỏ cho cùng tổng.

## 3. Sản phẩm mẫu: bộ nghiệm thu từ giỏ gốc đến hoàn từng phần

### 3.1. Giỏ G0

| Dòng ổn định | SKU và nhà bán | Đơn vị bán | Lượng | Đơn giá hợp lệ | G_i | L_i | E_i |
|---|---|---|---:|---:|---:|---:|---:|
| A | A-RED-M, S1 | Chiếc | 3 | 100.001đ | 300.003đ | 0đ | 300.003đ |
| B | B-BAG, S1 | Chiếc | 1 | 199.997đ | 199.997đ | 0đ | 199.997đ |
| Tổng | Cùng VND, địa bàn Z1 | | 4 | | 500.000đ | 0đ | 500.000đ |

Tồn khả dụng cơ sở đủ cho cả hai dòng, không có giữ chỗ trước đó. Khách xác nhận G0 ở 09:30 theo P1. Các ca tranh chiếc cuối ở phần 9 là các ca **độc lập**, không làm giảm tồn cơ sở của ca số học này.

Bản tính tay:

```text
S = 300.003 + 199.997 = 500.000đ
V10 đạt vì S bằng ngưỡng 500.000đ
D thô = 500.000 × 10% = 50.000đ
D = 50.000đ, chưa chạm trần 60.000đ
N = 500.000 - 50.000 = 450.000đ
F = 30.000đ vì N < 500.000đ tại Z1
T = 450.000 + 30.000 = 480.000đ
```

### 3.2. Phân bổ mã, không làm tròn hai dòng độc lập

| Dòng | Phần giảm lý tưởng | Phần nguyên ban đầu | Phần dư | Đồng dư được nhận | D_i cuối | N_i |
|---|---:|---:|---:|---:|---:|---:|
| A | 30.000,3đ | 30.000đ | 0,3 | 0đ | 30.000đ | 270.003đ |
| B | 19.999,7đ | 19.999đ | 0,7 | 1đ | 20.000đ | 179.997đ |
| Tổng | 50.000đ | 49.999đ | | 1đ | 50.000đ | 450.000đ |

Dòng A có ba chiếc giống nhau, mỗi chiếc được phân bổ giảm 10.000đ và có thực trả 90.001đ. Không phát sinh phần dư ở cấp lượng trong chính G0. Việc bộ này không có dư ở cấp lượng không có nghĩa được bỏ kiểm cấp lượng; phần 6 có một bộ riêng để bắt lỗi đó.

### 3.3. Hai nguồn trả không làm thay đổi quyền ưu đãi

Giả sử khách chọn dùng 40.000đ số dư và phần còn lại bằng thẻ. Số dư là nguồn trả, không phải một mã giảm thứ hai. Theo chính sách phân bổ nguồn của ca này, 40.000đ số dư được gắn vào dòng B; các phần còn lại dùng thẻ.

| Thành phần | Thực trả | Số dư | Thẻ |
|---|---:|---:|---:|
| Ba chiếc A | 270.003đ | 0đ | 270.003đ |
| Một B | 179.997đ | 40.000đ | 139.997đ |
| Phí giao | 30.000đ | 0đ | 30.000đ |
| Tổng | 480.000đ | 40.000đ | 440.000đ |

V10 vẫn giảm 50.000đ, N vẫn 450.000đ và F vẫn 30.000đ. Nếu màn hình ghi “được giảm 90.000đ” do cộng số dư vào V10 thì cách giải thích sai, dù thẻ thực sự chỉ bị thu 440.000đ.

### 3.4. Đầu ra hoàn chỉnh nối với vòng đời giao dịch

Gói mẫu dùng chính P1, G0 và các số đã tính ở mục 3.1–3.3. Nhận đơn O0 hợp lệ lúc 09:30, sau đó có bằng chứng đã thu đủ hai nguồn và giao đủ trước khi phát sinh trả hàng. Mỗi quy tắc dưới đây là một quan sát phải có trong hồ sơ nghiệm thu, không phải lời khẳng định rằng gửi lệnh đã tạo kết quả tiền.

| Quy tắc | Given — điều kiện đã có | When — hành động | Then — đầu ra và bằng chứng phải đối chiếu |
|---|---|---|---|
| NT-01 — Chọn đúng căn cứ | G0, P1, Z1 và quyền V10 hợp lệ | Tính và xác nhận giỏ | S = 500.000đ, D = 50.000đ, N = 450.000đ, F = 30.000đ, T = 480.000đ; lưu D_A = 30.000đ và D_B = 20.000đ cùng phiên bản |
| NT-02 — Nhận đúng một giao dịch | Khách xác nhận G0; tồn và lượt V10 đủ ở điểm nhận | Nhận K0 cùng bộ dòng/lượng đã xác nhận | Một O0 gắn ba A, một B, giá và phân bổ đã chấp nhận; quyền tồn/lượt mã được ghi đúng một lần |
| NT-03 — Gửi lại cùng ý định | O0 đã được nhận với K0 | Nhận lại K0 cùng nội dung | Trả O0 và trạng thái hiện tại; không nhân đôi đơn, giữ tồn, lượt mã hay yêu cầu thu. K0 đổi nội dung phải bị nhận diện xung đột |
| NT-04 — Thu theo nguồn đã chọn | O0 đã nhận với bảng nguồn mục 3.3 | Nhận bằng chứng thu thành công từ hai nguồn | Ghi 40.000đ số dư cho B và 440.000đ thẻ cho phần còn lại, đối chiếu đủ 480.000đ; thông báo lặp không cộng thu lần nữa |
| NT-05 — Trả đúng chiếc sau giao | O0 đã thu đủ/giao đủ, một A được chấp thuận trả và chưa có hoàn cho chiếc đó | Lập RT0 theo lượng và phân bổ gốc | Một nghĩa vụ hoàn 90.001đ từ thẻ; giữ 389.999đ gồm phí. Giữ quyền đang xử lý cho đúng chiếc, chưa ghi đã hoàn khi chưa có kết quả |
| NT-06 — Kết quả hoàn đến lặp | RT0 đang chờ cùng tham chiếu xử lý | Nhận xác nhận thành công rồi nhận lại cùng kết quả | Tổng hoàn chỉ 90.001đ, lượng trả một A; 90.001đ + 389.999đ = 480.000đ, không chuyển nguồn số dư của B sang A |

**Bốn quyết định thiết kế cần giải thích:**

1. **Khóa riêng S và N:** V10 xét S, phí xét N; ca G0 và M08/M09 phát hiện lỗi dùng nhầm cơ sở mà một tổng duy nhất không giải thích được.
2. **Tách tổng nguồn khỏi phân bổ:** D được tính một lần; D_i và suất lượng chỉ chia tổng ấy, nhờ đó R01/R02 bắt được lệch một đồng khi hoàn từng chiếc.
3. **Lưu phiên bản và khóa lượng ổn định:** xác nhận G0 không cho phép ghép tổng từ G1, còn đổi bố cục không được chuyển đồng dư hoặc quyền hoàn giữa hai chiếc.
4. **Tách nghĩa vụ khỏi kết quả tiền:** tiền đã thu, quyền đang hoàn và khoản hoàn thành công cần bằng chứng riêng; nếu chỉ xem cột đã hoàn, yêu cầu đang chờ có thể bị cấp trùng.

**Nhánh ngoại lệ độc lập — thiếu địa bàn:** trở lại dữ kiện G0 nhưng chưa đủ địa chỉ xác định Z1. Khi ấy vẫn chứng minh được S = 500.000đ, D = 50.000đ và N = 450.000đ, nhưng F và T cuối còn chưa xác định; không chạy NT-02/NT-04 với giả định miễn phí. Sau khi đủ địa chỉ, tính bộ tiền đầy đủ, cho khách xác nhận đúng phiên bản rồi mới xét nhận đơn. Nhánh này không cộng dồn vào chuỗi O0; ca tranh chiếc cuối ở C01 cũng khôi phục dữ liệu riêng.

## 4. Sinh ca biên từ quyết định, không chỉ từ một con số tổng

### 4.1. Chọn đơn vị bước ở từng biên

Với S và N của P1, bước nhỏ nhất là 1đ. Vì vậy, ba điểm quanh ngưỡng 500.000đ là 499.999đ, 500.000đ và 500.001đ. Với lượng, bước là một chiếc; với tỷ lệ giảm, vẫn phải tính phần lẻ phát sinh trước khi làm tròn; với thời gian, phải dùng độ chính xác của nguồn quyết định được chấp thuận.

Ca dưới đây sử dụng giá trị S được chuẩn bị trực tiếp bằng các dòng thử có tổng đúng theo bảng. Đây là bộ dữ liệu số học độc lập, không phải sửa trái phép đơn giá của G0 trong khi giữ nguyên phiên bản báo giá. Khi chạy qua giao diện thật, người chạy phải khai báo các mức giá thử có thẩm quyền để tạo đúng S.

### 4.2. Một biên có thể làm thay đổi nhiều thành phần

Ngay dưới ngưỡng V10, khách chưa được giảm. Vừa chạm ngưỡng, mã được áp nhưng tiền hàng sau giảm lại thấp hơn ngưỡng miễn phí. Đây là kết quả phù hợp chính sách P1, không tự động là lỗi “mua nhiều mà trả ít”. Cần kiểm giải thích và tổng mới trước xác nhận.

Biên miễn phí giao là biên của N, không phải của S. Để chọn được S ở ngay quanh biên này, phải đi qua công thức D và làm tròn. Không nên chỉ chọn S bằng 499.999/500.000/500.001 rồi tuyên bố đã phủ cả hai ngưỡng.

### 4.3. Giữ các điều kiện khác cố định

Mỗi ca số học phải cố định nhóm khách, mã còn lượt, thời gian 09:30, địa bàn Z1, nhà bán, đồng tiền và chính sách P1. Nếu một ca mất giảm vì mã hết hạn, nó không còn chứng minh đúng logic ngưỡng tiền. Ca quyền khách, thời gian và hạn mức phải có mã riêng.

Tách các nhánh sau:

- **Không đạt:** có đủ dữ kiện nhưng giá trị không thỏa.
- **Chưa xác định:** thiếu địa chỉ hoặc chưa xác minh nhóm khách.
- **Lỗi tính:** nguồn giá/phí gặp lỗi, không có kết quả đáng tin.
- **Đạt và bằng 0:** một khoản hợp lệ thật sự bằng 0, chẳng hạn phí được miễn.

Không dùng một giá trị 0 cho cả bốn trạng thái rồi chỉ kiểm tổng cuối.

## 5. Ma trận kỳ vọng tại ngưỡng ưu đãi, giới hạn giảm và miễn phí giao

### 5.1. Ba điểm quanh ngưỡng dùng mã

| Ca | S | Quyền theo ngưỡng V10 | D | N | F ở Z1 | T |
|---|---:|---|---:|---:|---:|---:|
| M01 | 499.999đ | Không đạt | 0đ | 499.999đ | 30.000đ | 529.999đ |
| M02 | 500.000đ | Đạt đúng biên | 50.000đ | 450.000đ | 30.000đ | 480.000đ |
| M03 | 500.001đ | Đạt | 50.000đ | 450.001đ | 30.000đ | 480.001đ |

M03 có D thô 50.000,1đ nhưng D cam kết là 50.000đ. Nếu hệ thống hiển thị D là 50.000đ nhưng ghi N bằng 450.000,9đ trong đơn thì chưa dùng cùng hợp đồng tiền giao dịch.

### 5.2. Quanh điểm làm tròn lên trần giảm

| Ca | S | 10% S trước trần/làm tròn | D cuối | N | F | T |
|---|---:|---:|---:|---:|---:|---:|
| M04 | 599.994đ | 59.999,4đ | 59.999đ | 539.995đ | 0đ | 539.995đ |
| M05 | 599.995đ | 59.999,5đ | 60.000đ | 539.995đ | 0đ | 539.995đ |
| M06 | 600.000đ | 60.000đ | 60.000đ | 540.000đ | 0đ | 540.000đ |
| M07 | 600.001đ | 60.000,1đ | 60.000đ sau trần | 540.001đ | 0đ | 540.001đ |

M04 và M05 có **cùng T nhưng khác S và D**. Chỉ chụp tổng phải trả sẽ bỏ sót hệ thống dùng sai mức giảm. Bằng chứng phải cho thấy giảm thô, giới hạn đã dùng, D cuối và nguồn của quy tắc.

### 5.3. Chọn S để đưa N sát ngưỡng miễn phí

| Ca | S | D thô | D sau half-up | N | F | T |
|---|---:|---:|---:|---:|---:|---:|
| M08 | 555.555đ | 55.555,5đ | 55.556đ | 499.999đ | 30.000đ | 529.999đ |
| M09 | 555.556đ | 55.555,6đ | 55.556đ | 500.000đ | 0đ | 500.000đ |
| M10 | 555.557đ | 55.555,7đ | 55.556đ | 500.001đ | 0đ | 500.001đ |

M09 chứng minh miễn phí có dấu bằng. M08 chứng minh không dùng S thay N: S đã vượt 500.000đ nhưng vẫn phải trả phí vì N chưa đạt.

### 5.4. Bổ sung biên quyền và dữ kiện, không cộng dồn vào M01–M10

| Ca | Thay đổi duy nhất so với điều kiện tương ứng | Kết quả cần thấy |
|---|---|---|
| M11 | M02 nhưng khách không thuộc nhóm dùng mã | D = 0; lý do không đủ quyền, không nói thiếu tiền đạt ngưỡng; N = 500.000đ nên F = 0 và T = 500.000đ |
| M12 | G0 chưa có địa chỉ đủ xác định địa bàn | S = 500.000đ, D = 50.000đ, N = 450.000đ; F/T cuối chưa xác định, không tự hiển thị miễn phí |
| M13 | G0 đặt mới đúng 10:00, không có quyền đã nhận trước đó | V10 hết hiệu lực; D = 0, N = 500.000đ, F = 0, T = 500.000đ; khách phải xác nhận kết quả hiện hành |
| M14 | Hai dòng A cùng SKU, mỗi dòng hiển thị lượng 6 | Tổng lượng A là 12, vượt giới hạn 10; không nhận đơn bằng cách kiểm riêng từng dòng |
| M15 | Lượng A bằng 0, âm hoặc 1,5 trong ba ca riêng | Từ chối lượng không hợp lệ; không tạo giữ tồn, không thu và không âm thầm sửa thành lượng khác |

## 6. Bộ độc lập để bắt lỗi cấp làm tròn và phần dư

Các bộ R bên dưới không kế thừa V10, phí hoặc tồn của G0. Mỗi bộ công bố tổng nguồn và hợp đồng riêng để người chạy không cộng tiền của các ví dụ độc lập.

### 6.1. R01: làm tròn ở dòng khác làm tròn ở đơn giá

Đồng tiền thử U có bước giao dịch 0,01 U. Một dòng có ba chiếc, đơn giá nguồn 0,335 U; không giảm, thuế hay phí. Chính sách R01 nhân lượng bằng giá nguồn, sau đó half-up ở cấp dòng tới hai chữ số thập phân.

```text
Giá trị dòng nguồn = 3 × 0,335 = 1,005 U
Tiền dòng được cam kết = 1,01 U
Không lấy đơn giá hiển thị 0,34 × 3 = 1,02 U
Không dùng half-even để ra 1,00 U
```

Nếu cần chia cho hoàn từng chiếc, phân bổ 101 đơn vị nhỏ nhất cho ba suất lượng có khóa ổn định Q1, Q2, Q3. Theo phần dư lớn nhất và đồng hạng tăng dần: Q1 = 0,34 U, Q2 = 0,34 U, Q3 = 0,33 U. Tổng đúng 1,01 U. Trả Q3 trước không được tự đổi Q3 thành 0,34 U chỉ vì đây là lần hoàn đầu.

Nếu chương trình thử R01 đặt ngưỡng trên **tiền dòng giao dịch đã làm tròn** là 1,01 U, dòng này đạt đúng biên. Không so ngưỡng với giá nguồn 1,005 U, và cũng không dùng 1,02 U từ đơn giá hiển thị.

### 6.2. R02: một đồng giảm dư đi tới dòng rồi tới phần lượng

Giỏ độc lập có dòng A gồm hai chiếc giá 300.000đ/chiếc và dòng B một chiếc giá 400.000đ. Tổng nguồn 1.000.000đ. Một mã cố định được phép giảm đúng 100.001đ cho cả hai dòng, không có thuế/phí, trả hoàn toàn bằng thẻ. Các điều kiện quyền đã được xác minh.

| Dòng | Cơ sở chia | Giảm lý tưởng | Giảm cuối | Tiền hàng ròng |
|---|---:|---:|---:|---:|
| A | 600.000đ | 60.000,6đ | 60.001đ | 539.999đ |
| B | 400.000đ | 40.000,4đ | 40.000đ | 360.000đ |
| Tổng | 1.000.000đ | 100.001đ | 100.001đ | 899.999đ |

Chia 60.001đ giảm của A xuống hai suất A1 và A2: A1 nhận 30.001đ giảm, A2 nhận 30.000đ giảm theo khóa đồng hạng đã chốt. Vì vậy, A1 thực trả 269.999đ và A2 thực trả 270.000đ. Dòng B thực trả 360.000đ.

Chuỗi nghiệm thu độc lập:

1. Đơn được nhận và đã thu 899.999đ, giao đủ.
2. Trả A2 được chấp thuận: nghĩa vụ hoàn 270.000đ.
3. Nhận kết quả hoàn thành công rồi nhận lại cùng thông báo: tổng hoàn vẫn 270.000đ.
4. Trả A1 được chấp thuận: nghĩa vụ mới 269.999đ; sau thành công tổng hoàn 539.999đ.
5. Nếu B cũng được chấp thuận trả toàn bộ, tổng hoàn tiền hàng cuối cùng là 899.999đ, không dư hoặc thiếu một đồng.

Không chia lại 539.999đ cho “một chiếc còn lại” ở bước 4. Quyền của A1 đã được xác định từ phân bổ lịch sử.

### 6.3. R03: đồng hạng, dòng 0đ và dòng ngoài tập hưởng

Ba dòng A, B, C, mỗi dòng có cơ sở hợp lệ 1đ. Giảm nguồn đúng 1đ, chia tỷ trọng như nhau, khóa A < B < C. Kết quả giảm là A = 1đ, B = 0đ, C = 0đ. Đổi vị trí hiển thị C lên đầu vẫn giữ kết quả này.

Thêm một dòng quà G có tiền đủ điều kiện 0đ hoặc một dòng X nằm ngoài tập hưởng không được làm thay đổi mẫu chia. G không có cơ sở dương, X không có quyền nhận phần giảm. Nếu toàn bộ tập nhận có cơ sở bằng 0 trong khi tổng cần chia dương, phải trả kết quả không thể phân bổ theo chính sách, không chia đều tùy tiện hay tạo tiền âm.

### 6.4. R04: làm tròn thuế theo nhóm khác theo từng dòng

Đây là **bộ thuế giả định để kiểm công thức**, không mô tả mức thuế hay nghĩa vụ pháp lý ở bất kỳ thị trường nào. Đồng U có bước 0,01 U. Ba dòng A, B, C cùng nhóm thuế mẫu 10%, mỗi dòng có cơ sở sau giảm 0,05 U. Không phí và không giảm thêm.

Hợp đồng chọn tính thuế của cả nhóm rồi half-up: `(0,05 + 0,05 + 0,05) × 10% = 0,015 U`, làm tròn thành 0,02 U. Chia thuế nhóm theo tỷ trọng, đồng hạng A < B < C: A = 0,01 U, B = 0,01 U, C = 0 U. Tiền dòng cuối là 0,06 U; 0,06 U; 0,05 U, tổng 0,17 U.

Nếu làm tròn riêng từng dòng `0,005 → 0,01 U`, tổng thuế thành 0,03 U và tổng đơn thành 0,18 U. Cách đó không phải sai với mọi chính sách, nhưng **sai với hợp đồng R04 đã chọn**. Bằng chứng phải chỉ ra nhóm thuế và cấp làm tròn thay vì chỉ ghi “lệch một xu”.

## 7. Nghiệm thu đường đi từ giỏ tới đơn và hoàn một phần

### 7.1. Không có hai bộ tiền khác phiên bản trong một lần nhận đơn

Một hồ sơ tính tiền phải nối được: mã giỏ và phiên bản; dòng/SKU/nhà bán/lượng; nguồn giá và phiên bản chính sách; kết quả xét quyền; D và D_i; địa bàn và F; tổng T; nguồn trả. Khi khách đổi một chiếc A trước nhận đơn, hồ sơ mới phải tính lại S, V10 và phí theo dữ kiện mới.

Ví dụ bỏ một A khỏi G0 trước nhận đơn:

```text
S mới = 2 × 100.001 + 199.997 = 399.999đ
Không đạt V10, D mới = 0đ
N mới = 399.999đ; F mới = 30.000đ
T mới = 429.999đ
```

Tổng mới giảm 50.001đ so với 480.000đ chứ không giảm 90.001đ, bởi khách bỏ hàng **trước cam kết** và mất quyền V10. Hệ thống phải giải thích được điều này, không dùng số hoàn của đơn cũ để cập nhật giỏ mới.

### 7.2. Trả một A sau mua G0 là một nghiệp vụ khác

Giả sử đơn O0 đã được nhận theo G0, thu đủ 480.000đ bằng hai nguồn ở mục 3.3, giao đủ. Khách trả một A và được chấp thuận theo chính sách mẫu bảo lưu ưu đãi, phí giao không hoàn.

- Nghĩa vụ hoàn tiền hàng của chiếc A đó là 90.001đ, từ nguồn thẻ đã dùng cho A.
- Nguồn số dư 40.000đ gắn B không bị chuyển sang A để tùy tiện hoàn theo một tỷ lệ mới.
- Phần giữ lại gồm hai A 180.002đ, B 179.997đ và phí 30.000đ, tổng 389.999đ.
- Khi khoản hoàn thực sự thành công, `90.001 + 389.999 = 480.000đ`.
- Không xét lại ngưỡng V10 theo lượng còn giữ và không thu thêm phí vì một lần trả sau giao.

Nếu yêu cầu hoàn bị chậm, cần giữ riêng **nghĩa vụ đã chấp thuận**, **khoản đang xử lý** và **khoản thành công**. Một khoản đang chờ không được coi là đã hoàn, nhưng cũng không được giải phóng quyền đó để tạo yêu cầu hoàn thứ hai cho cùng chiếc.

### 7.3. Giữ giá và hạn thanh toán không phải quyền hồi sinh giao dịch

Một báo giá còn hiệu lực chưa chắc giữ được chiếc cuối hoặc lượt mã cuối. Tại điểm nhận đơn phải giải quyết đủ các quyền cần cam kết. Sau khi đơn đã được nhận hợp lệ trước 10:00, việc thanh toán trong hạn đã cam kết không tự chạy lại V10 theo đồng hồ hiện tại.

Ngược lại, nếu quyền chờ thanh toán đã kết thúc và đơn bị hủy đúng chính sách, tiền đến muộn phải được ghi nhận và đối soát riêng. Không dùng số tiền trùng với báo giá cũ để tự phục hồi đơn, giữ tồn lại hoặc chiếm thêm lượt mã. Ca tiền muộn phải có kết quả tiền rõ ràng và tham chiếu chống lặp.

## 8. Chuẩn bị và thu bằng chứng để nhóm khác tái hiện được

### 8.1. Một bản ghi kết quả cho từng ca

| Nhóm bằng chứng | Nội dung cần lưu | Mục đích đối chiếu |
|---|---|---|
| Đầu vào | Mã ca, dữ liệu giá/giỏ, quyền khách, địa bàn, mốc thời gian có thẩm quyền | Biết ca đang chứng minh ngưỡng nào |
| Ngữ cảnh | Phiên bản giỏ và P1/R01/R02/R03/R04, tập góp/tập hưởng | Không ghép dữ liệu hai nhánh |
| Quyết định | Đạt/không đạt/chưa xác định; cơ sở và dấu so sánh | Phát hiện dùng sai mốc tiền |
| Số học | S, giảm thô, trần, D, phân bổ D_i, N_i, N, F, T | Phát hiện hai lỗi bù nhau |
| Giao dịch | Mã yêu cầu, mã đơn, lượng giữ, lượt mã được giữ, nguồn tiền | Chứng minh không tạo trùng |
| Sau mua | Dòng/lượng trả, phân bổ gốc, nghĩa vụ/khoản hoàn, tham chiếu kết quả | Bảo toàn quyền khi trả từng phần |

Không cần ghi đầy đủ thông tin cá nhân hay dữ liệu thẻ để chứng minh công thức. Dùng định danh thử và tham chiếu giao dịch ở mức cần thiết.

### 8.2. Phân biệt ca độc lập và chuỗi tiếp nối

M01–M15 là các ca độc lập trừ khi có chỉ định khác. Trước mỗi ca khôi phục đúng giá, lượng giữ, lượt mã và ngữ cảnh khách. Không để M02 dùng lượt mã rồi khiến M03 thất bại vì hết lượt; lúc ấy số liệu không còn kiểm được biên 500.001đ.

Chuỗi hoàn R02 là chuỗi có chủ đích. Phải giữ nguyên mã đơn, phân bổ và kết quả hoàn từ bước trước. Khôi phục trắng giữa từng lần trả sẽ xóa mất điều mà chuỗi cần kiểm: số tiền lũy kế và quyền của phần lượng còn lại.

### 8.3. Trình tự chạy hợp lý

Chạy trước bản tính tiền tĩnh để xác nhận bộ kỳ vọng. Sau đó chạy cùng hợp đồng trên giỏ, bước xác nhận và đơn đã nhận. Cuối cùng chạy tranh quyền, phản hồi cũ và hoàn nhiều lần. Nếu ngay ca số học cơ sở sai, chưa thể dùng một kiểm thử đồng thời để kết luận nguyên nhân là tranh tồn.

```mermaid
flowchart TD
    A["Khóa chính sách, tiền tệ và bộ dữ liệu"] --> B["Tính tay từng mốc và phần phân bổ"]
    B --> C["Chạy dưới biên, tại biên, trên biên"]
    C --> D{"Đúng quyền và từng thành phần?"}
    D -- "Không" --> E["Ghi đầu vào, kỳ vọng, thực tế và dừng nhận định đạt"]
    D -- "Có" --> F["Đổi giỏ và kiểm phiên bản xác nhận"]
    F --> G["Chạy tranh tồn hoặc lượt mã cuối"]
    G --> H{"Chấp nhận hợp lệ đúng một lần?"}
    H -- "Không" --> E
    H -- "Có" --> I["Đối chiếu đơn, nguồn thu và phân bổ lịch sử"]
    I --> J["Trả một phần, gửi lại và kết quả hoàn đến muộn"]
    J --> K{"Tổng, lượng và quyền còn lại khớp?"}
    K -- "Không" --> E
    K -- "Có" --> L["Lưu bằng chứng nghiệm thu có thể chạy lại"]
```

## 9. Ca đồng thời và gửi lại để bảo vệ kết quả tại biên

### 9.1. C01: hai khách tranh chiếc cuối

Bộ độc lập có một A khả dụng và ít nhất sáu B khả dụng. Mỗi khách chọn một A và ba B theo đơn giá mục 3, đủ quyền V10 ở 09:30 và địa bàn Z1; không có nguồn trả đặc biệt. Với mỗi giỏ, S = 699.992đ, D chạm trần 60.000đ, N = 639.992đ, F = 0đ và T = 639.992đ. Hai khách cùng nhìn thấy bộ tiền hợp lệ nhưng chưa ai được giữ A trước. Một lần nhận giỏ phải chấp nhận nguyên giỏ, không tự mua phần còn lại nếu khách chưa chọn.

Kết quả được chấp nhận là tối đa một khách giữ một A. Bên không nhận được A không có đơn mới đã chấp nhận, không thu tiền, không chiếm lượt mã và không để lại giữ tạm B ngoài quy trình bù hợp lệ. Nếu cửa hàng cho phép đề nghị chỉ mua B, phải đưa ra giỏ và tổng mới để khách lựa chọn, không coi đó là cùng lần xác nhận.

Đừng chỉ kiểm “có một phản hồi lỗi”. Cần cộng lượng giữ hợp lệ của cả hai yêu cầu, đối chiếu số đơn, lượt mã và khoản thu để bắt lỗi bên thua vẫn bị ảnh hưởng.

### 9.2. C02: cùng một khách gửi lại yêu cầu nhận đơn

Với yêu cầu K0, phiên bản G0 và cùng nội dung, lần gửi lại phải nối đúng kết quả đã có. Nếu O0 đã được nhận, trả lại định danh và trạng thái hiện tại của O0; không tạo đơn, giữ thêm tồn, dùng thêm lượt V10 hay thu thêm lần nữa.

Nếu khách giữ mã K0 nhưng đổi lượng hoặc tổng xác nhận, đó là xung đột nội dung, không phải một lần thử lại tương đương. Hệ thống phải yêu cầu xử lý theo hợp đồng mới, không tùy chọn dữ liệu nào đến cuối để ghi đè O0.

### 9.3. C03: phản hồi tính tiền cũ tới sau phản hồi mới

Khách đổi G0 thành G1 bằng cách bỏ một A. Phản hồi G1 có T = 429.999đ tới trước, rồi phản hồi G0 có T = 480.000đ tới muộn. Giao diện không được lấy tổng G0 ghép vào hai A của G1; thao tác xác nhận phải chỉ rõ phiên bản và tổng được khách chấp thuận.

Ngay cả khi hai phiên bản tình cờ có cùng T, việc ghép sai dòng/phân bổ vẫn phải bị phát hiện. Đồng nhất tổng tiền không thay thế nhận diện phiên bản.

### 9.4. C04: lượt mã cuối và hoàn đang chờ

Hai khách cùng đủ S nhưng chương trình chỉ còn một lượt V10. Chỉ tối đa một giao dịch nhận được lượt ấy. Giao dịch không còn quyền mã phải hiển thị kết quả mới và chỉ nhận khi khách xác nhận; không lặng lẽ thu tổng cao hơn.

Sau mua, một yêu cầu hoàn cho A1 ở R02 đang xử lý mà kết quả chưa rõ. Khách gửi lại hoặc một tác vụ khác yêu cầu hoàn cùng A1 phải nối nghĩa vụ đang mở, không cấp thêm 269.999đ. Bằng chứng phải đối chiếu cả quyền hoàn đã giữ và số tiền đã thành công, không chỉ cột “đã hoàn”.

## 10. Bộ tiêu chí nghiệm thu trọng tâm

1. **Ngưỡng mã đúng cơ sở:** M01 không đạt, M02 đạt tại dấu bằng, M03 đạt; quyết định dùng S sau giảm dòng, trước V10, không dùng phí hoặc nguồn trả.
2. **Làm tròn giảm đúng cấp:** M03 giảm 50.000đ, không ghi số lẻ dưới một đồng vào tiền giao dịch hoặc tự tăng giảm từng dòng lần nữa.
3. **Trần giảm đúng:** M04–M07 cho đúng cả S, D và T; M04/M05 cùng tổng nhưng khác giảm vẫn phân biệt được trong bằng chứng.
4. **Ngưỡng phí đúng sau giảm:** M08 vẫn có phí, M09 được miễn đúng biên, M10 được miễn; không dùng S thay N.
5. **Quyền khác ngưỡng:** M11 có đủ tiền nhưng không đủ quyền V10, kết quả và lý do khác M01.
6. **Chưa xác định không phải 0:** M12 chưa biết phí không được kết luận T cuối hay miễn phí; đủ địa chỉ mới có kết quả cuối đáng tin.
7. **Biên thời gian có thẩm quyền:** M13 không nhận V10 cho giao dịch mới tại 10:00; ca đơn đã được nhận hợp lệ trước mốc giữ căn cứ cam kết riêng.
8. **Lượng được xét đúng cấp:** M14/M15 không vượt giới hạn qua tách dòng, không tự làm tròn hoặc sửa lượng để nhận đơn.
9. **Tổng phân bổ khớp:** G0 có tổng D_i đúng 50.000đ và N_i đúng 450.000đ; không lấy phần hiển thị làm đầu vào ngầm khác với đơn.
10. **Nguồn trả không giảm thêm:** Dùng số dư ở G0 giữ T = 480.000đ, chỉ chia thành 40.000đ số dư và 440.000đ thẻ.
11. **Cấp làm tròn kiểm được:** R01 ghi 1,01 U cho cả dòng, không 1,00 hoặc 1,02 U; tổng các suất lượng cũng đúng 1,01 U.
12. **Dư ổn định qua đổi thứ tự:** R02/R03 giữ tiền của dòng/suất theo khóa đã chốt khi đổi cách sắp xếp hoặc thứ tự nhận kết quả.
13. **Nhóm thuế có hợp đồng riêng:** R04 có thuế nhóm 0,02 U và tổng 0,17 U, không trộn cách làm tròn từng dòng để ra 0,18 U.
14. **Giỏ mới khác đơn cũ:** Bỏ A trước nhận G0 cho T mới 429.999đ; trả A sau mua O0 tạo nghĩa vụ 90.001đ theo lịch sử và chính sách đã chốt.
15. **Tranh chiếc cuối không vượt quyền:** C01 không có tổng giữ A lớn hơn một và bên không được nhận không có thu/lượt mã sai.
16. **Gửi lại không tính thành giao dịch mới:** C02 có cùng đơn và không lặp tồn/lượt mã/thu; mã cũ khác nội dung bị nhận diện xung đột.
17. **Phản hồi cũ không thắng phiên bản mới:** C03 không cho tổng G0 ghi đè giỏ G1 hay chấp nhận nhầm bộ dòng/phân bổ dù tổng bằng nhau.
18. **Hoàn đúng phần và đúng một lần:** R02/O0/C04 bảo toàn lượng, nguồn tiền và lũy kế; đang xử lý không được báo đã hoàn hoặc dùng để tạo hoàn trùng.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả trong giao dịch | Cách sửa bộ nghiệm thu |
|---|---|---|
| Chỉ thử đúng tại ngưỡng | Không bắt sai dấu bằng hoặc việc làm tròn đưa giá trị qua biên | Dùng đủ dưới/tại/trên theo bước tiền và giai đoạn đã chốt |
| Dùng cùng ba S để đại diện mọi ngưỡng | Tưởng phủ miễn phí nhưng chưa đưa N sát biên | Suy dữ liệu từ công thức tới chính giá trị được xét |
| Chỉ kiểm T cuối | Hai sai sót bù nhau, M04/M05 bị coi như một ca | So từng mốc và từng phần phân bổ |
| Tự làm tròn đơn giá hiển thị rồi nhân lượng | R01 bị thu 1,02 U thay vì 1,01 U | Chỉ dùng cấp tính mà hợp đồng cho phép |
| Gộp mọi khoản vào cơ sở mã | Phí hoặc số dư làm khách được giảm sai | Gắn tập dòng và thành phần được góp/được hưởng rõ ràng |
| Làm tròn D_i riêng rồi bỏ chênh lệch | Tổng giảm ở dòng lệch D, hoàn từng phần sai | Tính tổng nguồn một lần và có quy tắc nhận dư |
| Dòng cuối màn hình luôn nhận dư | Đổi sắp xếp đổi quyền thực trả và tiền hoàn | Kiểm khóa ổn định không phụ thuộc bố cục |
| Cho ca trước dùng mất mã/tồn của ca sau | Ca số học lỗi vì dữ liệu bẩn, khó tái hiện | Khôi phục ca độc lập; chỉ giữ trạng thái trong chuỗi có chủ đích |
| Lấy tổng giỏ mới để xử lý trả hàng | Thu hồi mã ngoài chính sách hoặc hoàn sai một chiếc | Tách kiểm trước cam kết và quyền lịch sử sau mua |
| Gửi lại chỉ kiểm thông báo thành công | Vẫn có thể nhân đôi giữ, lượt mã hoặc khoản tiền | Đối chiếu các tác động nghiệp vụ ở cả lần đầu và lần lặp |
| Kết quả thu/hoàn đang chờ được tính như đã xong | Báo sai và tạo thêm yêu cầu tiền khi chưa rõ kết quả | Theo dõi nghĩa vụ, khoản đang xử lý và kết quả có bằng chứng |
| Gọi mọi lệch một đồng là lỗi số thực | Bỏ qua việc dùng sai cơ sở hoặc chính sách làm tròn | Chỉ ra mốc đầu tiên lệch và hợp đồng bị vi phạm |

## Bài thực hành

### Bài 1. Chọn dữ liệu thật sự sát hai ngưỡng

Dùng P1, khách hợp lệ ở 09:30, địa bàn Z1. Chuẩn bị bốn giỏ độc lập có S lần lượt 499.999đ, 500.001đ, 555.555đ và 555.556đ. Mọi điều kiện khác giữ nguyên, không có giảm dòng hoặc nguồn thanh toán đặc biệt.

1. Tính quyền V10, D, N, F và T của từng giỏ.
2. Giỏ nào đủ S trên 500.000đ nhưng vẫn phải trả phí? Vì sao?
3. Chọn thêm một ca để bắt lỗi dấu bằng của ngưỡng V10 và nêu kỳ vọng.
4. Vì sao kiểm T cuối không đủ cho cặp S = 599.994đ và S = 599.995đ?

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. S = 499.999đ không đạt, D = 0đ, N = 499.999đ, F = 30.000đ, T = 529.999đ. S = 500.001đ đạt, D = 50.000đ, N = 450.001đ, F = 30.000đ, T = 480.001đ. S = 555.555đ đạt, D = 55.556đ, N = 499.999đ, F = 30.000đ, T = 529.999đ. S = 555.556đ đạt, D = 55.556đ, N = 500.000đ, F = 0đ, T = 500.000đ.
2. Cả S = 500.001đ và S = 555.555đ đều lớn hơn 500.000đ nhưng N sau V10 vẫn dưới ngưỡng miễn phí. Phí xét N, không xét S.
3. Thêm S = 500.000đ: đạt V10, D = 50.000đ, N = 450.000đ, F = 30.000đ, T = 480.000đ. Đây là ca phân biệt `>=` với `>`.
4. Cặp đó cùng T = 539.995đ nhưng D lần lượt 59.999đ và 60.000đ. Chỉ T đúng không chứng minh đúng số giảm, trần và căn cứ tiền của từng dòng.

</details>

### Bài 2. Phần dư thuộc về dòng nào và chiếc nào?

Giỏ độc lập có dòng A hai chiếc, mỗi chiếc 300.000đ; dòng B một chiếc 400.000đ. Mã giảm cố định 100.001đ hợp lệ cho cả hai dòng. Không thuế/phí, toàn bộ tiền bằng thẻ. Phân bổ theo tỷ trọng, phần dư lớn nhất, khóa đồng hạng A1 < A2. Chính sách sau mua bảo lưu giảm của phần giữ.

1. Tính D_A, D_B và tiền ròng của A/B.
2. Tính thực trả A1 và A2.
3. Sau thu và giao đủ, A2 được chấp thuận trả trước. Khoản hoàn đã thành công và thông báo thành công tới hai lần. Tổng hoàn là bao nhiêu?
4. Sau đó A1 được chấp thuận trả. Nghĩa vụ mới và tổng hoàn sau thành công là bao nhiêu? Còn giữ bao nhiêu tiền hàng B?
5. Đổi vị trí hiển thị B lên đầu có được đổi chiếc nhận đồng giảm dư không?

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. Giảm lý tưởng A = 60.000,6đ, B = 40.000,4đ; A nhận đồng dư nên D_A = 60.001đ, D_B = 40.000đ. A ròng 539.999đ, B ròng 360.000đ; tổng 899.999đ.
2. Giảm của A1/A2 lần lượt 30.001đ/30.000đ. Thực trả A1 = 269.999đ, A2 = 270.000đ.
3. Một khoản hoàn 270.000đ. Thông báo lặp không làm tổng thành 540.000đ và không trả lại cùng lượng lần hai.
4. Nghĩa vụ mới cho A1 là 269.999đ. Sau thành công tổng hoàn 539.999đ; B giữ 360.000đ. Tổng hai phần vẫn 899.999đ.
5. Không. Vị trí màn hình không đổi khóa phân bổ hay lịch sử dòng. Nếu đồng dư đổi theo thứ tự hiển thị thì bộ nghiệm thu phải báo lỗi ngay cả khi tổng đơn vẫn khớp.

</details>

### Bài 3. Giỏ thay đổi, giao dịch gửi lại và quyền hoàn

G0 theo mục 3 đã được tính T = 480.000đ, khách chọn 40.000đ số dư gắn vào B và 440.000đ thẻ cho phần còn lại. Xét **ba nhánh độc lập**, không cộng các kết quả với nhau:

- Nhánh A: trước nhận đơn, khách bỏ một A và xác nhận giỏ mới tại 09:30; địa bàn Z1 không đổi.
- Nhánh B: G0 đã thành O0, thu đủ, giao đủ. Một A được chấp thuận trả; ưu đãi phần giữ được bảo lưu, phí giao không hoàn.
- Nhánh C: dùng bộ độc lập C01 ở mục 9.1, mỗi khách một A và ba B, tranh một A cuối, B đủ tồn. Chính sách nhận nguyên giỏ; cùng một khách còn gửi lại cùng mã yêu cầu/cùng nội dung sau khi đã nhận được kết quả. Chưa có thay đổi giá trong nhánh này.

1. Tính T mới của nhánh A và chỉ ra các thành phần đổi.
2. Tính nghĩa vụ hoàn ở nhánh B, nguồn hoàn và tổng giá trị còn giữ gồm phí.
3. Nêu ít nhất bốn tác động cần đối chiếu ở nhánh C để chứng minh không tạo trùng hoặc vượt quyền.
4. Ở nhánh B, bên thanh toán chưa trả kết quả hoàn nhưng khách gửi lại. Có được tạo một khoản hoàn mới không? Vì sao?
5. Nếu phản hồi tính tiền G0 tới muộn sau phản hồi giỏ mới ở nhánh A, cần kiểm điều gì ngoài tổng hiện trên màn hình?

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. S mới = 399.999đ, V10 không đạt nên D = 0đ, N = 399.999đ, F = 30.000đ, T = 429.999đ. Lượng A, quyền mã, phân bổ và tổng phải được cập nhật cùng phiên bản; không lấy 480.000 - 90.001 để cập nhật giỏ trước mua.
2. Hoàn 90.001đ từ nguồn thẻ gắn chiếc A. Phần giữ gồm hai A 180.002đ, B 179.997đ và phí 30.000đ, tổng 389.999đ. Số dư 40.000đ của B không chuyển nguồn sang A.
3. Đối chiếu tối đa một A được giữ hợp lệ; tối đa một giỏ nguyên bộ được nhận; bên không được nhận không bị thu và không chiếm lượt mã; gửi lại cùng yêu cầu nối đúng đơn cũ, không giữ B thêm, không dùng thêm mã hay tạo thêm khoản thu. Cần bằng chứng ở cả hai yêu cầu, không chỉ số phản hồi lỗi.
4. Không. Cùng nghĩa vụ phải nối yêu cầu đang xử lý và giữ quyền hoàn tương ứng tới khi rõ kết quả. Chưa biết thành công không phải bằng chứng thất bại để cấp hoàn mới.
5. Kiểm mã/phiên bản giỏ, bộ dòng và lượng, quyết định V10, phân bổ tiền, tổng được xác nhận và mã yêu cầu nhận đơn. Tổng cũ không được ghép với lượng mới; hai tổng trùng nhau cũng không cho phép bỏ kiểm phiên bản.

</details>

### Bài 4. Thiết kế nghiệm thu khi một đồng làm đổi quyền miễn phí

Dùng **bộ độc lập P2**, không kế thừa P1, V10, Z1 hoặc các bộ R. Dòng A gồm hai chiếc A1/A2 giá 166.667đ mỗi chiếc; dòng B một chiếc giá 166.666đ. Tất cả cùng VND, cả hai dòng góp ngưỡng và hưởng giảm, không thuế hoặc giảm trực tiếp. Khách có quyền và mã còn lượt tại điểm nhận. Mã VFIX giảm cố định 50.001đ khi S >= 500.000đ. Phân bổ giảm theo tỷ trọng tiền nền, phần dư lớn nhất; xuống A1/A2 theo lượng bằng nhau và khóa ổn định A1 < A2. Địa bàn Z2 có phí 20.000đ, miễn khi N sau mã >= 450.000đ.

Giỏ cơ sở đã được nhận thành O2, thu đủ và giao đủ. Theo lựa chọn được xác nhận, 100.000đ số dư gắn A1; toàn bộ phần còn lại dùng thẻ. Chính sách trả hàng bảo lưu giảm phần giữ, không hoàn phí đã thực hiện. Các nhánh đổi giỏ, đổi giá và trả sau mua dưới đây **độc lập**, không sửa lịch sử O2.

1. Tính S, D, D_A/D_B, thực trả A1/A2/B, N, F và T của giỏ cơ sở. Lập bảng nguồn cho O2.
2. Ở một ca trước nhận độc lập, chỉ đơn giá B đổi thành 166.667đ và được khách xác nhận. Tính lại N, F, T; nêu ca này chứng minh biên nào và vì sao không chỉ xem S.
3. Ở nhánh trước nhận, bỏ A1 khỏi giỏ cơ sở. Tính tổng mới. So với nhánh sau giao O2 chấp thuận trả A1: nghĩa vụ theo từng nguồn và giá trị còn giữ gồm phí là bao nhiêu?
4. Khoản hoàn A1 của O2 chưa rõ kết quả, tác vụ khác đề nghị hoàn cùng A1; sau đó nhận xác nhận thành công hai lần. Viết hai tiêu chí Given–When–Then và nêu ba loại bằng chứng cần lưu.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. S = 333.334 + 166.666 = 500.000đ; mã đạt, D = 50.001đ. Phần giảm lý tưởng A là 33.334,066668đ, B là 16.666,933332đ, nên B nhận đồng dư: D_A = 33.334đ và D_B = 16.667đ. A ròng 300.000đ, mỗi A1/A2 thực trả 150.000đ; B ròng 149.999đ. N = 449.999đ chưa đạt 450.000đ; F = 20.000đ, T = 469.999đ. Nguồn A1 là 100.000đ số dư + 50.000đ thẻ; A2 dùng thẻ 150.000đ, B dùng thẻ 149.999đ, phí dùng thẻ 20.000đ. Tổng nguồn 100.000đ số dư + 369.999đ thẻ = 469.999đ; số dư không tăng D.
2. S = 500.001đ, D vẫn 50.001đ; N = 450.000đ đúng biên, F = 0đ, T = 450.000đ. Cơ sở chia A/B lần lượt đúng hai phần ba/một phần ba, nên giảm 33.334đ/16.667đ. Đây là ca phân biệt N >= 450.000đ với N > 450.000đ; S của cả hai ca đều đã đạt mã, không đại diện cho cơ sở miễn phí.
3. Bỏ A1 trước nhận làm S = 166.667 + 166.666 = 333.333đ, VFIX không đạt, D = 0, N = 333.333đ, F = 20.000đ và T = 353.333đ; cần xác nhận tổng mới. Trả A1 sau giao O2 tạo nghĩa vụ 150.000đ gồm 100.000đ về nguồn số dư và 50.000đ về thẻ. Giữ A2 150.000đ, B 149.999đ và phí 20.000đ, tổng 319.999đ. Sau hoàn thành công, 150.000 + 319.999 = 469.999đ; không xét lại ngưỡng bằng giỏ còn lại.
4. **Given** nghĩa vụ trả A1 đang có một yêu cầu chưa rõ kết quả, **When** nhận yêu cầu thứ hai cho cùng chiếc, **Then** nối nghĩa vụ/tham chiếu đang mở, không cấp thêm 150.000đ hay giải phóng quyền đang giữ. **Given** nghĩa vụ đó và kết quả của hai nguồn đã được đối chiếu thành công, **When** nhận lại cùng thông báo thành công, **Then** tổng hoàn vẫn 150.000đ, đúng 100.000đ số dư và 50.000đ thẻ, lượng trả một chiếc. Bằng chứng gồm (a) dòng/suất lượng và phân bổ lịch sử, (b) nghĩa vụ cùng các khoản đang chờ và giới hạn theo nguồn, (c) tham chiếu/trạng thái thực tế của từng kết quả tiền và xử lý sự kiện lặp. Nếu mới một nguồn thành công, chỉ ghi đúng phần đó, không tuyên bố toàn nghĩa vụ đã xong.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ba tổng S dưới/tại/trên 500.000đ chưa chứng minh đã phủ ngưỡng miễn phí giao của P1?
2. Hai ca có cùng T nhưng khác D có thể được gộp thành một kết quả đạt không?
3. Tại sao khóa nhận đồng dư phải ổn định thay vì theo dòng cuối đang hiển thị?
4. R01 làm tròn ở dòng khác làm tròn ở đơn giá như thế nào, và cần kiểm thêm gì khi trả từng chiếc?
5. Vì sao không khôi phục trắng trạng thái giữa các lần trả liên tiếp của R02?
6. Một khoản hoàn chưa có kết quả thành công có đồng nghĩa còn toàn quyền tạo yêu cầu hoàn mới không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. V10 xét S trước mã, còn miễn phí xét N sau mã. Phải suy ngược qua công thức giảm để đưa chính N đến 499.999/500.000/500.001đ; M08–M10 mới kiểm được biên phí.
2. Không. M04/M05 có cùng T nhưng khác cơ sở và mức giảm; gộp sẽ che lỗi xét trần, phân bổ hoặc tiền lịch sử dùng cho hoàn.
3. Vì bố cục không được đổi quyền của dòng hoặc chiếc đã mua. Khóa ổn định cho phép chạy lại, hoán vị hiển thị và hoàn theo thứ tự khác mà vẫn bảo toàn phân bổ.
4. R01 nhân giá nguồn rồi làm tròn một lần cho dòng thành 1,01 U, không nhân đơn giá hiển thị 0,34 để thành 1,02 U. Cần lưu ba suất 0,34/0,34/0,33 U và chứng minh đổi thứ tự trả không tự làm tròn lại mỗi chiếc.
5. R02 là chuỗi có chủ đích để kiểm lượng và hoàn lũy kế. Xóa trạng thái sẽ làm mất nghĩa vụ trước, quyền còn lại và bằng chứng chống hoàn trùng; chỉ các ca độc lập mới khôi phục dữ liệu ban đầu.
6. Không. Nghĩa vụ đã chấp thuận và quyền đang xử lý vẫn cần được giữ cho đúng lượng/nguồn; chưa biết kết quả không chứng minh thất bại. Phải đối soát cùng tham chiếu trước quyết định tiếp theo.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định ghi rõ cơ sở tiền, tập góp, tập hưởng, đơn vị bước và dấu bằng; có ca độc lập dưới/tại/trên đúng cơ sở ấy.
- [ ] Ngưỡng mã và ngưỡng phí có bộ dữ liệu riêng; M08–M10 thật sự đưa N tới biên sau làm tròn.
- [ ] Bằng chứng so đủ giảm thô, trần, D, phân bổ dòng và T; không bỏ ca khác thành phần nhưng trùng tổng.
- [ ] R01 phân biệt đúng 1,01 U ở cấp dòng với 1,00/1,02 U; đơn giá hiển thị không lén trở thành nguồn tính.
- [ ] R02/R03 kiểm tổng nguồn bằng tổng phân bổ và khóa nhận dư không đổi khi đảo bố cục hoặc thứ tự xử lý.
- [ ] Dòng 0đ/ngoài phạm vi không nhận giảm sai; tập cơ sở bằng 0 với tổng dương có kết quả chặn rõ, không tạo dòng âm.
- [ ] R04 có nhóm thuế và cấp làm tròn được công bố; dữ kiện thuế giả định không bị trình bày thành quy định hiện hành.
- [ ] Nguồn số dư/thẻ tách khỏi tiền giảm; lịch sử dòng và giới hạn nguồn hoàn đối chiếu với tiền thực thu.
- [ ] Ca thiếu địa chỉ, thiếu quyền hoặc lỗi nguồn không bị gộp với không đạt hoặc khoản hợp lệ bằng 0.
- [ ] Phiên bản giỏ và tổng xác nhận gắn cùng bộ dòng; phản hồi cũ không thắng phiên bản mới dù hai tổng trùng nhau.
- [ ] C01/C02/C04 chứng minh không vượt tồn/lượt mã và không nhân đơn/thu; đối chiếu tác động ở cả bên thành công lẫn bên không được nhận.
- [ ] Chuỗi trả từng phần giữ nguyên phân bổ và quyền đang chờ; sự kiện lặp không tăng lượng hoặc hoàn lũy kế, chỉ báo đã hoàn theo bằng chứng tiền.

## 11. Kết luận và gói bằng chứng bàn giao

Một bộ nghiệm thu tốt không dừng ở nhận xét “lệch một đồng” hay “đúng tổng”. Nó phải chỉ ra được đầu vào, quyết định ngưỡng, cấp làm tròn, nơi nhận phần dư và tác động tới quyền của từng dòng. Ba điểm dưới/tại/trên chỉ có ý nghĩa khi được đặt trên đúng cơ sở tiền của chính quyết định đang xét.

Gói bàn giao cuối của bài này gồm hợp đồng P1, bộ G0, ma trận M01–M15, các bộ làm tròn R01–R04, các ca đồng thời C01–C04 và bộ tiêu chí nghiệm thu. Khi chạy, giữ rõ ca nào độc lập và chuỗi nào tiếp nối; lưu đủ phiên bản để người khác tái hiện cùng kết quả. Trước nhận đơn, bảo vệ lựa chọn của khách bằng tổng mới được xác nhận. Sau nhận đơn, bảo vệ quyền lợi bằng lượng, phân bổ và nguồn tiền lịch sử, kể cả khi yêu cầu gửi lại hoặc chỉ trả một phần đơn.


## Tài liệu tham khảo

Các nguồn dùng để tra cứu khái niệm và so sánh hợp đồng nghiệp vụ. P1, P2, cách half-up/phần dư và các bộ thuế R trong bài là chính sách mẫu để nghiệm thu, không được coi là mặc định chung của các nền tảng dưới đây.

- [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount): Tra cứu phạm vi giảm, cơ sở yêu cầu tối thiểu và phân biệt nguồn trả với ưu đãi khi lập ca biên.
- [Shopify Help Center — Free shipping discounts](https://help.shopify.com/en/manual/discounts/discount-types/free-shipping): Tra cứu điều kiện địa bàn và yêu cầu tối thiểu riêng của ưu đãi giao hàng, để không đồng nhất mọi ngưỡng.
- [Stripe Documentation — Supported currencies](https://docs.stripe.com/currencies): Tra cứu đơn vị tiền nhỏ nhất, độ chính xác và các trường hợp tiền tệ đặc biệt trước khi chốt hợp đồng số tiền.
- [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn từng phần, trạng thái xử lý và giới hạn tổng hoàn theo khoản thu khi chuẩn bị bằng chứng sau mua.
