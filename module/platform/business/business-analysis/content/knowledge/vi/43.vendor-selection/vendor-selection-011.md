# Kiểm tra độ nhạy của xếp hạng khi đổi giả định về chi phí và mức đáp ứng

Trong lựa chọn nhà cung cấp, đứng đầu bảng điểm chưa đủ để kết luận phương án đó vững chắc. Hai bên có thể chỉ hơn nhau vài phần trăm điểm, trong khi phí bàn giao chưa rõ hoặc điểm demo còn phụ thuộc vào bằng chứng. Phân tích độ nhạy giúp BA chỉ ra điều gì có thể làm khuyến nghị thay đổi, trước khi hội đồng ra quyết định.

Bài này sử dụng một đợt mua CRM giả lập cho doanh nghiệp tư nhân, độc lập với bài Fit-Gap ở chương 25. BA chuẩn bị yêu cầu, bằng chứng và phân tích; bộ phận mua hàng quản lý chào giá, hợp đồng; hội đồng chốt lựa chọn. Đây không phải hướng dẫn áp dụng quy định mua sắm công.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Tách điều kiện bắt buộc khỏi tiêu chí được chấm điểm.
- Lập phương án cơ sở và các kịch bản thay đổi có thể kiểm tra lại.
- Tính lại chi phí, điểm giá và điểm tổng mà không đổi quy tắc giữa chừng.
- Tìm ngưỡng hòa điểm, giải thích đảo hạng và nêu việc cần xác minh trước quyết định.
- Giữ phân tích độ nhạy ở vai trò kiểm tra rủi ro, không dùng nó để hợp thức hóa một nhà cung cấp đã được thích sẵn.

## 2. Phân tích độ nhạy trả lời câu hỏi gì?

**Phương án cơ sở** là kết quả tính từ dữ kiện đang được chấp nhận và bộ tiêu chí đã công bố. **Phân tích độ nhạy** là tính lại kết quả khi thay một hoặc vài giả định, có ghi rõ giả định nào đổi và các yếu tố nào giữ nguyên.

Có ba nhóm thay đổi khác nhau:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Chi phí | Phí năm tăng, phí xuất dữ liệu được làm rõ | Tính lại tổng chi phí, sau đó tính lại điểm giá của tất cả hồ sơ hợp lệ |
| Mức đáp ứng có thể chấm điểm | Một tính năng đã đạt nhưng chất lượng vận hành được đánh giá thấp hơn sau kiểm chứng | Chấm lại theo cùng thang đo và bằng chứng; giữ các điểm khác nếu không bị ảnh hưởng |
| Điều kiện bắt buộc | Chưa chứng minh được tách người đề nghị và người duyệt | Xử lý tại vòng điều kiện; không lấy điểm giá hoặc hỗ trợ bù cho phần chưa đạt |

Trọng số là một nhóm giả định riêng: nó phản ánh mức ưu tiên của bên mua, không phải năng lực của nhà cung cấp. Đổi trọng số để thử độ nhạy không có nghĩa là đã thay tiêu chí ra quyết định.

Một kết quả chỉ đảo hạng dưới giả định rất khó xảy ra thường vững hơn kết quả đảo hạng ngay khi một khoản phí nhỏ được điều chỉnh. Tuy nhiên, phân tích kịch bản không tự cho biết xác suất xảy ra. Không gọi một kịch bản là “khả năng cao” nếu chưa có căn cứ.

## 3. Đóng băng quy tắc trước khi thử thay đổi

### 3.1. Vòng điều kiện đi trước vòng điểm

Bài giả lập yêu cầu nhà cung cấp chứng minh cả ba kịch bản CRM:

| Mã | Điều kiện cần chứng minh |
|---|---|
| M1 | Nhân viên Bắc chỉ tìm và xuất được hai hồ sơ Bắc; quản lý vùng xem đủ ba hồ sơ của Bắc và Nam trước khi gộp |
| M2 | B01 và B03 cùng mã thành viên TV20 được đề nghị gộp; người khác có thẩm quyền duyệt; từ chối tự duyệt và gộp nhầm N02 của Nam; sau gộp còn hai khách, đủ chín tương tác; ghi nhật ký cả lần từ chối |
| M3 | Xuất dữ liệu khi kết thúc hợp đồng rồi nhập vào môi trường kiểm tra, đủ khóa cũ, tương tác, lịch sử gộp và phê duyệt |

Dữ liệu M2 gồm B01 có ba tương tác, B03 có bốn, N02 có hai. N02 mang mã TV21 nhưng dùng chung số liên hệ với B01. Dùng chung liên hệ không đủ để kết luận là cùng khách. Sau gộp đúng, khách hợp nhất B01–B03 có bảy tương tác và N02 còn hai.

**Đạt cả M1–M3 mới được xếp hạng.** “Có trong lộ trình”, “sẽ tùy chỉnh” hoặc slide mô tả không thay cho kết quả chạy thử theo bằng chứng yêu cầu. Một yêu cầu bắt buộc chưa được chứng minh không được biến thành một điểm trừ nhỏ.

### 3.2. Khóa phạm vi so sánh

Cùng một lần tính phải dùng:

- 100 tài khoản, 50.000 hồ sơ, hai chi nhánh.
- Thời hạn 36 tháng.
- Phí ban đầu gồm phần triển khai và di chuyển dữ liệu trong phạm vi báo giá.
- Ba lần phí năm, gồm hỗ trợ theo phạm vi thống nhất.
- Một lần phí rời hệ thống, gồm bàn giao dữ liệu theo phạm vi thống nhất.
- Đơn vị triệu đồng; chưa thuế; không chiết khấu.

Trong bài, dùng đúng các khoản đã cho. Trong công việc thực tế, BA cần phối hợp mua hàng kiểm tra xem di chuyển, hỗ trợ và bàn giao đã được bao gồm hay chưa. Khoản chưa rõ phải được đánh dấu cần làm rõ, không tự coi là bằng không và cũng không cộng lần hai nếu đã nằm trong giá.

Không ghép chi phí của bài Fit-Gap vào lần mua sắm này.

### 3.3. Khóa quy tắc tính

Gọi:

- (C_i): tổng chi phí ba năm của bên (i).
- (C_{min}): chi phí thấp nhất **trong nhóm đủ điều kiện**.
- (T_i), (H_i): điểm kỹ thuật và hỗ trợ, mỗi điểm trên thang 100.
- (P_i): điểm giá trên thang 100.
- (w_T), (w_H), (w_P): trọng số dạng số thập phân, tổng bằng 1.

Công thức:

```text
C_i = Phí ban đầu_i + 3 × Phí mỗi năm_i + Phí rời hệ thống_i
C_min = min(C_i của các bên đủ điều kiện)
P_i = 100 × C_min / C_i
S_i = w_T × T_i + w_H × H_i + w_P × P_i
```

Giữ nguyên độ chính xác trong quá trình tính, chỉ làm tròn điểm cuối đến hai chữ số thập phân. Xếp hạng theo giá trị chưa làm tròn. Nếu xuất hiện hòa điểm thực sự hoặc chỉ bằng nhau khi hiển thị, phải phân biệt hai trường hợp và kiểm tra quy tắc xử lý hòa đã thống nhất, không tự đặt thêm tiêu chí sau khi xem kết quả.

## 4. Quy trình kiểm tra độ nhạy của BA

### Bước 1: Ghi phương án cơ sở có phiên bản

Lưu ngày chốt hồ sơ, phiên bản RFP/RFQ, kết quả demo, danh sách đủ điều kiện, bảng chi phí và bộ trọng số chính thức. Mọi kịch bản sau đó đều dẫn về phiên bản này.

Ví dụ nhãn bảng tính:

```text
BASE-v1: chi phí 36 tháng, đủ điều kiện theo demo đã xác nhận,
trọng số kỹ thuật/hỗ trợ/giá = 50%/20%/30%.
```

### Bước 2: Chọn biến có lý do để kiểm tra

Ưu tiên biến vừa chưa chắc chắn vừa có thể ảnh hưởng quyết định:

- Phí năm có thể thay đổi theo điều khoản gia hạn.
- Phí xuất dữ liệu có ngoại lệ chưa được báo giá.
- Điểm kỹ thuật phụ thuộc vào cách thực hiện một tác vụ đã đạt điều kiện bắt buộc.
- Mức ưu tiên kỹ thuật so với giá cần được hội đồng nhìn rõ.

Ghi nguồn của khoảng thay đổi: điều khoản báo giá, phát hiện demo hoặc giả định đào tạo. Không trình bày một con số tự đặt như một báo giá mới đã nhận.

### Bước 3: Thay từng biến trước

Kiểm tra một yếu tố mỗi lần giúp giải thích nguyên nhân đảo hạng:

```text
Kịch bản COST-A: chỉ thay phí năm của A.
Kịch bản TECH-C: chỉ thay điểm kỹ thuật của C.
Kịch bản WEIGHT: chỉ thay bộ trọng số.
```

Nếu cần kịch bản kết hợp, đặt mã riêng và ghi toàn bộ thay đổi. Không âm thầm mang phí giảm ở kịch bản trước sang kịch bản sau.

### Bước 4: Tính lại theo đúng chuỗi phụ thuộc

Thứ tự phải là:

**Bằng chứng điều kiện → tập hợp lệ → chi phí → chi phí nhỏ nhất → điểm giá → điểm tổng → thứ hạng.**

Khi một nhà cung cấp bị loại hoặc quay lại sau kiểm chứng, mẫu số so sánh có thể đổi. Vì vậy, không chỉ sửa điểm của riêng bên đó. Khi mức đáp ứng bắt buộc thay đổi, phải chạy lại vòng điều kiện trước khi xếp hạng.

### Bước 5: Tìm ngưỡng, không chỉ thử vài số đẹp

Nếu hai bên gần nhau, xác định giá trị làm hai điểm tổng bằng nhau. Ngưỡng cho thấy cần chính xác đến đâu khi xác minh dữ liệu.

Một ngưỡng hòa điểm không phải bằng chứng rằng nhà cung cấp sẽ chấp nhận mức phí đó. Nó là thông tin để BA đánh giá tác động của sai số và yêu cầu làm rõ.

### Bước 6: Chuyển kết quả thành việc cần làm rõ

Kết luận hữu ích gồm:

1. Bên đứng đầu theo tiêu chí chính thức.
2. Những biến làm đổi hạng và ngưỡng đáng chú ý.
3. Bằng chứng còn thiếu hoặc khoản cần xác nhận.
4. Ai quyết định và phiên bản nào được dùng.

Nếu phát hiện một lỗi dữ liệu thật, sửa phương án cơ sở bằng phiên bản mới có phê duyệt phù hợp. Nếu chỉ thử một khả năng, giữ nó trong bảng độ nhạy, không thay kết quả cơ sở.

## 5. Thực hành: ba hồ sơ của đợt mua CRM

### 5.1. Dữ kiện đầu vào

Tất cả chi phí dưới đây là triệu đồng, chưa thuế, không chiết khấu. Điểm kỹ thuật và hỗ trợ trên thang 100.

| Bên | Ban đầu | Mỗi năm | Phí rời hệ thống | Điều kiện bắt buộc | Kỹ thuật | Hỗ trợ |
|---|---:|---:|---:|---|---:|---:|
| A | 90 | 36 | 12 | Đạt cả M1–M3 | 90 | 80 |
| B | 45 | 42 | 0 | M2 mới có cam kết, lần demo chỉ có slide mô tả | 98 | 90 |
| C | 60 | 40 | 0 | Đạt cả M1–M3 | 80 | 85 |

Hội đồng đã công bố trọng số **kỹ thuật 50%, hỗ trợ 20%, giá 30%**.

Bộ **60%, 20%, 20%** chỉ dùng cho phân tích độ nhạy trên cùng tập hồ sơ hợp lệ.

### 5.2. Yêu cầu tự làm

1. Xác định nhóm đủ điều kiện; ghi lý do của từng bên.
2. Tính chi phí ba năm, điểm giá và điểm tổng theo bộ đã công bố. Đề xuất một bên.
3. Tính bảng độ nhạy với trọng số 60%/20%/20%. Thứ hạng có đổi không? Bộ nào dùng để quyết định?
4. Thực hiện hai kịch bản giả định bổ sung sau, **mỗi kịch bản bắt đầu lại từ phương án cơ sở**:
   - **COST-A:** phí năm của A là 34,5 thay vì 36; các khoản khác, điểm số và điều kiện giữ nguyên.
   - **TECH-C:** điểm kỹ thuật của C là 79 thay vì 80 sau một lần đánh giá giả định có bằng chứng theo cùng thang đo; C vẫn đạt cả M1–M3; mọi dữ kiện khác giữ nguyên.
5. Giữ trọng số hỗ trợ 20%, cho trọng số kỹ thuật tăng và giảm trọng số giá tương ứng để tổng bằng 100%. Tìm ngưỡng kỹ thuật làm A và C hòa điểm, với chi phí và điểm đáp ứng cơ sở.
6. Viết khuyến nghị tối đa một đoạn, phân biệt rõ kết quả chính thức và kịch bản. Nêu việc cần xác minh, không tự sửa trọng số để chọn bên mình thích.

Các giả định COST-A và TECH-C chỉ là bài kiểm tra độ nhạy của bài học, không phải thông tin mới về hồ sơ đã cho.

## 6. Tự đối chiếu

### 6.1. Điều kiện và tổng chi phí

| Bên | Cách tính chi phí | Tổng ba năm | Được xếp hạng hiện tại? |
|---|---|---:|---|
| A | 90 + 3 × 36 + 12 | 210 | Có |
| B | 45 + 3 × 42 + 0 | 171 | Không, M2 chưa được chứng minh |
| C | 60 + 3 × 40 + 0 | 180 | Có |

B rẻ nhất nếu nhìn toàn bộ ba báo giá, nhưng không thuộc nhóm đủ điều kiện. Chi phí nhỏ nhất để tính điểm giá là **180 của C**, không phải 171 của B. Điểm 98 và 90 của B không đủ để đưa B vào bảng xếp hạng khi điều kiện bắt buộc còn thiếu bằng chứng.

Phiếu demo của B phải ghi phần đã chứng minh, phần chưa chạy và ca cần chạy lại, gồm tách vai trò đề nghị/duyệt, từ chối tự duyệt, chống gộp nhầm N02, số khách/tương tác sau gộp và nhật ký từ chối. Không ghi “M2 đạt có điều kiện” rồi cho B cạnh tranh điểm như đã đạt.

### 6.2. Kết quả theo trọng số công bố

```text
Điểm giá A = 100 × 180 / 210 = 85,714285...
Điểm giá C = 100 × 180 / 180 = 100

Điểm A = 0,50 × 90 + 0,20 × 80 + 0,30 × (100 × 180 / 210)
       = 86,714285... → 86,71

Điểm C = 0,50 × 80 + 0,20 × 85 + 0,30 × 100
       = 87,00
```

| Bên hợp lệ | Điểm kỹ thuật đóng góp | Điểm hỗ trợ đóng góp | Điểm giá đóng góp | Điểm cuối | Hạng |
|---|---:|---:|---:|---:|---:|
| C | 40 | 17 | 30 | 87,00 | 1 |
| A | 45 | 16 | 25,714285… | 86,71 | 2 |

Khuyến nghị **C** theo bộ tiêu chí đã công bố. Chênh lệch chưa làm tròn chỉ là khoảng **0,285714 điểm** trên thang 100, không phải 0,29% xác suất tốt hơn. Đây là khoảng cách điểm nhỏ, cần trình bày cùng rủi ro giả định.

### 6.3. Độ nhạy theo trọng số 60%/20%/20%

Chi phí và nhóm hợp lệ không đổi, nên điểm giá A và C giữ nguyên.

| Bên hợp lệ | Kỹ thuật × 60% | Hỗ trợ × 20% | Giá × 20% | Điểm cuối | Hạng |
|---|---:|---:|---:|---:|---:|
| A | 54 | 16 | 17,142857… | 87,14 | 1 |
| C | 48 | 17 | 20 | 85,00 | 2 |

Thứ hạng đảo: A đứng đầu khi kỹ thuật được ưu tiên hơn và giá giảm trọng số. Điều đó cho thấy kết quả nhạy với ưu tiên của hội đồng, **không** cho phép thay khuyến nghị chính thức thành A.

Nếu hội đồng thực sự muốn đổi tiêu chí, cần quyết định qua quy trình quản trị áp dụng và bảo đảm cơ sở đánh giá nhất quán, công bằng cho các bên. BA không tự đổi trọng số sau khi nhìn kết quả.

### 6.4. Hai kịch bản chi phí và mức đáp ứng

| Kịch bản độc lập | Tập hợp lệ | Chi phí A/C | Điểm A | Điểm C | Bên đứng đầu |
|---|---|---|---:|---:|---|
| Cơ sở: 50%/20%/30% | A, C | 210 / 180 | 86,71 | 87,00 | C |
| COST-A: chỉ phí năm A = 34,5 | A, C | 205,5 / 180 | 87,28 | 87,00 | A |
| TECH-C: chỉ kỹ thuật C = 79 | A, C | 210 / 180 | 86,71 | 86,50 | A |

Trong COST-A:

```text
Chi phí A = 90 + 3 × 34,5 + 12 = 205,5
Điểm A = 45 + 16 + 0,30 × (100 × 180 / 205,5)
       = 87,277372... → 87,28
```

A chưa trở thành bên rẻ nhất; C vẫn có điểm giá 100. A đứng đầu nhờ điểm giá được cải thiện vừa đủ, cộng với lợi thế kỹ thuật sẵn có.

Trong TECH-C:

```text
Điểm C = 0,50 × 79 + 0,20 × 85 + 0,30 × 100 = 86,50
```

Giảm một điểm kỹ thuật không đồng nghĩa mất điều kiện bắt buộc. Kịch bản này chỉ hợp lý nếu có căn cứ chấm lại phần chất lượng trên cùng tiêu chí. Không được tự giảm điểm vì người đánh giá đổi cảm nhận hoặc vì muốn tạo kết quả đảo hạng.

### 6.5. Ngưỡng đổi hạng theo trọng số

Gọi (t) là trọng số kỹ thuật dạng số thập phân. Giữ hỗ trợ 0,20, do đó trọng số giá bằng (0,80 - t). Chi phí và các điểm đầu vào lấy từ cơ sở.

```text
S_A = 90t + 80 × 0,20 + (600/7) × (0,80 - t)
S_C = 80t + 85 × 0,20 + 100 × (0,80 - t)

S_A - S_C = (170t - 87) / 7
Hòa điểm khi t = 87/170 = 0,511764705882...
```

Ngưỡng kỹ thuật khoảng **51,1765%**, tương ứng hỗ trợ 20% và giá khoảng 28,8235%.

- Dưới ngưỡng: C có điểm cao hơn.
- Trên ngưỡng: A có điểm cao hơn.
- Đúng ngưỡng: hai bên hòa điểm theo mô hình.

Từ mức kỹ thuật 50% của cơ sở, chỉ cần chuyển khoảng **1,1765 điểm phần trăm** trọng số từ giá sang kỹ thuật là đến ngưỡng hòa. Đây là thay đổi trọng số, không phải tăng điểm kỹ thuật của một nhà cung cấp.

Kết quả này cũng không khẳng định bộ 51,1765% là bộ “đúng”. Nó chỉ đo độ nhạy của hai hồ sơ theo công thức đã chọn.

### 6.6. Ngưỡng chi phí của A

Giữ điểm kỹ thuật, hỗ trợ và trọng số cơ sở. Xét vùng quanh chi phí hiện tại, trong đó C vẫn rẻ nhất với 180. Gọi (x) là tổng chi phí ba năm của A:

```text
S_A = 45 + 16 + 0,30 × (100 × 180 / x)
S_C = 87

Hòa điểm:
61 + 5400/x = 87
x = 5400/26 = 207,692307... triệu đồng
```

Chi phí A cần giảm từ 210 xuống khoảng **207,692308** để hòa điểm; giảm thêm mới vượt C. Với phí ban đầu 90 và phí rời hệ thống 12 không đổi, ngưỡng phí năm là:

```text
(207,692307... - 90 - 12) / 3 = 35,230769... triệu đồng/năm
```

COST-A dùng 34,5 nên đã nằm dưới ngưỡng này. Ngưỡng là tín hiệu rằng việc xác nhận khoản phí tương đối nhỏ có thể ảnh hưởng khuyến nghị. Nó không phải một chào giá mới hay cơ sở tự thay báo giá 36 của A.

Công thức ngưỡng trên chỉ dùng trong vùng mà C vẫn có chi phí thấp nhất. Nếu thử giảm A xuống dưới 180, phải tính lại (C_{min}), không kéo nguyên công thức cũ qua vùng đó.

## 7. Khi bằng chứng thay đổi điều kiện, phải làm gì?

Giả sử ở một kịch bản kiểm tra rủi ro khác, C không còn chứng minh đủ M3. Đây **không phải dữ kiện hiện tại**. Khi đó:

1. Ghi rõ phần thiếu bằng chứng và phiên bản demo liên quan.
2. Loại C khỏi vòng xếp hạng của kịch bản.
3. B vẫn chưa đủ điều kiện vì M2.
4. A là bên hợp lệ duy nhất; chi phí nhỏ nhất trong tập hợp lệ trở thành 210.
5. Điểm giá A được chuẩn hóa thành 100; điểm tổng cơ sở là (45 + 16 + 30 = 91).

Điểm A tăng từ 86,71 lên 91 không có nghĩa sản phẩm A tốt lên. Nó tăng vì tập so sánh và điểm giá chuẩn hóa thay đổi. Không dùng điểm tuyệt đối giữa hai tập hồ sơ khác nhau như bằng chứng về cải thiện năng lực.

Ngược lại, nếu B chạy lại M2, chưa được tự động đưa B vào bảng. Cần xác nhận toàn bộ M1–M3 và các thông tin bị ảnh hưởng; sau đó lập phiên bản tập hợp lệ mới, tính lại chi phí nhỏ nhất và điểm của mọi bên. Việc cho phép bổ sung hoặc đánh giá lại hồ sơ phải theo quy tắc của đợt mua sắm, không phải do BA tùy ý.

## 8. Hồ sơ phân tích cần để lại

Một bảng độ nhạy tối thiểu nên có các cột sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và phiên bản | BASE-v1, WEIGHT-v1, COST-A-v1… |
| Biến thay đổi | Tên biến, giá trị gốc và giá trị mới |
| Nguồn hoặc lý do | Báo giá đã xác nhận, kết quả demo, hoặc giả định đào tạo |
| Yếu tố giữ nguyên | Phạm vi, điểm, trọng số, điều kiện nào không đổi |
| Tập hồ sơ hợp lệ | A, C; giải thích bên bị loại |
| Kết quả | Tổng chi phí, điểm giá, điểm tổng chưa làm tròn và điểm hiển thị |
| Tác động | Đổi hạng hay không; chênh lệch; ngưỡng |
| Việc cần xác minh | Khoản phí, ca demo, người phụ trách và thời điểm chốt |
| Quyền quyết định | Ai xác nhận dữ liệu, ai phê duyệt lựa chọn |

Các liên kết truy vết giúp người khác kiểm tra kết luận:

```text
M2 → câu trả lời RFP → ca từ chối tự duyệt → nhật ký demo
   → kết luận đủ điều kiện → phiếu chấm → khuyến nghị
   → biên bản nghiệm thu tương ứng
```

Với M3, một cam kết giả lập có thể là bàn giao đủ dữ liệu trong hai ngày làm việc từ khi xác nhận yêu cầu xuất. Ghi thời điểm xác nhận, thời điểm bàn giao và biên bản nhập thử của chủ dữ liệu. Thời gian và phí xuất dữ liệu là hai yếu tố khác nhau: giá rời hệ thống bằng không không tự chứng minh việc xuất đủ dữ liệu hay đúng hạn.

Nhật ký làm rõ cần có mã câu hỏi, phiên bản giải đáp chung, dữ kiện bị ảnh hưởng và phiên bản bảng tính sau cập nhật. Những giải đáp áp dụng chung cần được quản lý nhất quán cho cả ba bên. Trong bài thực hành, chỉ lập hồ sơ giả lập; không có yêu cầu liên hệ nhà cung cấp thật.

## 9. Mẫu kết luận ngắn

> Theo tiêu chí đã công bố 50% kỹ thuật, 20% hỗ trợ và 30% giá, đề xuất C với 87,00 điểm, so với A là 86,71. B không được xếp hạng do M2 mới có cam kết, chưa đủ bằng chứng. Kết quả nhạy với trọng số, chi phí và điểm kỹ thuật: bộ giả định 60%/20%/20% làm A đứng đầu; các kịch bản giả lập COST-A và TECH-C cũng đảo hạng. Các kịch bản này không thay bộ tiêu chí chính thức. Trước khi hội đồng chốt, cần xác nhận phạm vi phí ba năm, bằng chứng điểm kỹ thuật và cam kết xuất dữ liệu; nếu có dữ liệu thật thay đổi, cập nhật hồ sơ cơ sở có kiểm soát.

Mẫu này vừa đưa ra lựa chọn vừa nêu điểm yếu của kết quả. Nó không né trách nhiệm bằng câu “tùy hội đồng”, nhưng cũng không biến BA thành người tự quyết định mua sắm.

## 10. Những lỗi cần tránh

- **Dùng giá 171 của B làm mốc:** B chưa đủ điều kiện, không thuộc tập tính điểm giá.
- **Cộng thiếu hoặc thừa năm:** 36 tháng tương ứng ba lần phí năm theo giả định bài này.
- **Lấy điểm kỹ thuật cao bù M2 chưa chứng minh:** điều kiện bắt buộc phải qua trước.
- **Làm tròn điểm giá rồi mới nhân trọng số:** có thể làm sai chênh lệch rất nhỏ.
- **Chỉ tính lại bên có chi phí thay đổi:** nếu chi phí nhỏ nhất đổi, điểm giá của các bên khác cũng có thể đổi.
- **Cộng dồn các kịch bản độc lập:** không thể gọi kết quả kết hợp là tác động riêng của một biến.
- **Đổi trọng số sau khi biết bên thắng:** độ nhạy không phải quyền sửa quy tắc lựa chọn.
- **Đánh đồng “chưa chứng minh” với “không thể làm”:** kết luận hiện tại là thiếu bằng chứng; việc cho phép kiểm chứng lại cần quy tắc rõ ràng.
- **Gọi xếp hạng bền vững chỉ vì thử hai kịch bản không đổi:** còn phải xem các biến quan trọng và khoảng thay đổi có hợp lý không.
- **Chốt theo độ nhạy thay vì dữ kiện:** kịch bản giả định không tự thay thế hồ sơ cơ sở.

## 11. Tự kiểm tra trước khi nộp

- [ ] Mỗi bên trong bảng xếp hạng đã chứng minh đủ M1–M3.
- [ ] Phạm vi chi phí thống nhất và không trộn với bài Fit-Gap.
- [ ] Điểm giá dùng chi phí nhỏ nhất của đúng tập hợp lệ.
- [ ] Tổng trọng số bằng 100%; bộ chính thức và bộ độ nhạy có nhãn riêng.
- [ ] Chỉ làm tròn điểm cuối; vẫn lưu giá trị chính xác phục vụ xếp hạng.
- [ ] Mỗi kịch bản chỉ ra biến đổi, nguồn và các yếu tố giữ nguyên.
- [ ] Giải thích được vì sao đảo hạng hoặc không đảo hạng.
- [ ] Khuyến nghị C theo bộ đã công bố, không chọn A chỉ vì A thắng ở kịch bản khác.
- [ ] Kết luận dẫn được về bằng chứng demo, bảng chi phí và phiên bản quyết định.

**Điểm cốt lõi:** phân tích độ nhạy tốt không cố chứng minh một nhà cung cấp luôn thắng. Nó giúp người quyết định biết lựa chọn hiện tại đứng trên giả định nào, giả định nào có thể làm đổi kết quả và bằng chứng nào đáng xác minh nhất.
