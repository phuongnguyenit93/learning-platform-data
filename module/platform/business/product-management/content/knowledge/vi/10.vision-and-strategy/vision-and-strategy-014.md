# Mô phỏng danh mục ba sản phẩm để điều chỉnh ngân sách khi tỷ lệ giữ chân, biên lợi nhuận hoặc tác động chéo thay đổi

> **Trọng tâm bài học:** Chuyển các giả định giữ chân, biên đóng góp và tác động doanh thu chéo thành lựa chọn danh mục có lịch triển khai khả thi. **Nguyên tắc cốt lõi:** Chỉ tối đa hóa giá trị ròng trong tập phương án thỏa ngân sách, nguồn lực và mốc sẵn sàng; mọi thay đổi danh mục phải được hội đồng đầu tư phê duyệt.

## Mục tiêu học tập

- Tính nhất quán lợi ích gộp kỳ vọng và giá trị ròng của từng dự án, từng tổ hợp.
- Tách ảnh hưởng giữ chân, biên đóng góp và tác động doanh thu chéo.
- Phân biệt tổ hợp có giá trị cao với tổ hợp thực sự khả thi.
- So sánh ba thay đổi độc lập, giải thích điều gì làm thứ tự ưu tiên đảo chiều.
- Phối hợp quyết định sản phẩm, lịch triển khai, quyền phê duyệt và theo dõi lợi ích.

Một danh mục có thể chứa nhiều dự án đáng làm nhưng vẫn không thể triển khai cùng lúc. Product Manager cần chỉ ra tổ hợp tạo giá trị tốt nhất; Project Manager cần chứng minh tổ hợp đó hoàn thành được với nguồn lực và thời hạn thực tế. Hội đồng đầu tư mới là bên phê duyệt lựa chọn cuối cùng.

Bài học thuộc phần **Tầm nhìn và chiến lược** của module **PRODUCT_MANAGEMENT**. Trọng tâm là chuyển giả thuyết giá trị thành lựa chọn danh mục, ưu tiên theo ràng buộc và dùng kết quả thực tế để điều chỉnh hướng phát triển sản phẩm. Bài không xem ngân sách còn thừa hay số ngày rảnh là mục tiêu phải sử dụng hết.

## 1. Thiết lập nguyên tắc ra quyết định

Trước khi tính, thống nhất bốn nguyên tắc:

1. **Tối đa hóa giá trị ròng kỳ vọng trong quý**, chỉ xét các danh mục khả thi.
2. **Nếu bằng giá trị, ưu tiên phương án dùng ít ngân sách hơn.** Không tự đổi sang tiêu chí dùng ít ngày công hơn hay tỷ suất lợi ích cao hơn.
3. **Mỗi dự án chỉ nhận trọn gói.** Không chia đôi ngân sách, rút bớt ngày thực hiện hoặc nhận một phần lợi ích của dự án.
4. **Tính lại khi giả định đổi, nhưng không tự phê duyệt danh mục mới.** Product Manager đề xuất giá trị và đánh đổi; Project Manager xác nhận khả thi; hội đồng đầu tư phê duyệt danh mục và phần hoãn.

Tầm nhìn sản phẩm giúp xác định dự án nào đáng được đưa vào xem xét. Trong mô phỏng này, cả ba dự án đã được đưa vào tập ứng viên. Không có dữ kiện để tự gán một dự án là “bắt buộc vì chiến lược” rồi bỏ qua ràng buộc.

## 2. Đề thực hành: ba sản phẩm dùng chung đội dữ liệu

**Mã tình huống: `danh-muc-ba-san-pham`.**

Một studio cân nhắc ba cải tiến trong cùng một quý. Mỗi sản phẩm có đúng một dự án. Tất cả số tiền dưới đây tính bằng **triệu đồng**, kể cả doanh thu mỗi khách.

| Dự án | Sản phẩm | Khách đủ điều kiện | Tỷ lệ giữ chân | Doanh thu mỗi khách còn lại | Biên đóng góp | Ngân sách triển khai | Ngày công đội dữ liệu | Sẵn sàng ban đầu |
|---|---|---:|---:|---:|---:|---:|---:|---|
| A | Starlight | 1.000 | 60% | 0,50 | 60% | 90 | 4 | Đầu ngày 1 |
| B | Orbit | 800 | 50% | 0,50 | 80% | 80 | 3 | Đầu ngày 1 |
| C | Atlas | 500 | 80% | 0,50 | 70% | 70 | 2 | Đầu ngày 1 |

Quy ước:

- Lợi ích gộp kỳ vọng = khách đủ điều kiện × tỷ lệ giữ chân × doanh thu mỗi khách còn lại × biên đóng góp.
- Giá trị ròng = lợi ích gộp kỳ vọng − ngân sách triển khai.
- Làm cả A và B: trừ **30** lợi ích vì thay thế doanh thu của nhau.
- Làm cả B và C: cộng **10** lợi ích nhờ dùng chung kênh phân phối.
- A cùng C không có điều chỉnh.
- Một đội dữ liệu dùng chung, mỗi ngày chỉ làm một dự án. Dự án không chia nhỏ; phải hoàn tất đủ số ngày công trước hạn.
- Thời gian tích hợp ngoài đội dữ liệu đã nằm trong mốc sẵn sàng.
- Không dự án nào bắt buộc. Không tính chi phí đã chìm.

**Kế hoạch cũ:** có 240 ngân sách, 9 ngày công, hạn cuối ngày 9; thực hiện A rồi B rồi C.

**Thay đổi trước ngày 1:**

- Ngân sách chỉ còn **160**.
- Đội dữ liệu chỉ rảnh từ ngày 1 đến hết ngày **6**.
- Dữ liệu đầu vào của C chỉ sẵn sàng vào đầu ngày **5**.
- Quyền phê duyệt danh mục thuộc **hội đồng đầu tư**.

### Việc cần tự làm trước khi xem phần đối chiếu

1. Liệt kê giá trị ròng của từng dự án và tất cả tổ hợp, kể cả không làm dự án nào. Ghi riêng điều chỉnh A+B và B+C.
2. Loại tổ hợp vi phạm ngân sách hoặc lịch. Chọn danh mục theo đúng tiêu chí chính và phụ.
3. Lập lịch từng ngày cho hai phương án khả thi tốt nhất; đánh dấu ngày rảnh và điều kiện bắt đầu C.
4. Thử **độc lập** ba thay đổi so với kịch bản sau cắt giảm:
   - A giữ chân còn 50%.
   - Biên đóng góp của B còn 60%.
   - Lợi ích cộng thêm của B+C giảm về 0.
5. Xử lý tình huống C chỉ sẵn sàng đầu ngày 6. Ghi rõ quyết định được đưa ra trước khi khởi công hay sau khi một dự án đã bắt đầu.
6. Soạn biên bản đề xuất: danh mục chọn, giá trị dự kiến, phần hoãn, người xác nhận giả định, ngày kiểm tra lại và chỉ số theo dõi trong quý.

---

## 3. Mô hình tính để không nhầm doanh thu, lợi ích và ngân sách

### 3.1. Tính từng dự án

Gọi:

- `N_i`: số khách đủ điều kiện của dự án i.
- `r_i`: tỷ lệ giữ chân.
- `p_i`: doanh thu mỗi khách còn lại trong quý.
- `m_i`: biên đóng góp.
- `K_i`: ngân sách triển khai.
- `G_i`: lợi ích gộp kỳ vọng theo quy ước đề bài.
- `V_i`: giá trị ròng.

```text
G_i = N_i × r_i × p_i × m_i
V_i = G_i − K_i
```

Ví dụ, A có 1.000 khách đủ điều kiện, nhưng không dùng cả 1.000 khách để tính doanh thu sau giữ chân:

```text
Khách còn lại kỳ vọng của A = 1.000 × 0,60 = 600
Doanh thu kỳ vọng của A     = 600 × 0,50 = 300
Lợi ích gộp kỳ vọng của A   = 300 × 0,60 = 180
Giá trị ròng của A          = 180 − 90 = 90
```

Tỷ lệ giữ chân đã xuất hiện trong công thức. Không nhân thêm 60% lần thứ hai với 180 hoặc 90. Tương tự, không coi ngân sách 90 là biên đóng góp hay lợi ích của A.

“Lợi ích gộp” trong bài này là đại lượng được định nghĩa ở trên, đã áp dụng biên đóng góp. Cần giữ nguyên định nghĩa này khi đọc số liệu; không thay bằng doanh thu trước biên.

### 3.2. Tính tác động chéo ở cấp danh mục

Đặt `x_A, x_B, x_C` bằng 1 nếu chọn dự án, bằng 0 nếu không chọn:

```text
Điều chỉnh A+B = −30 × x_A × x_B
Điều chỉnh B+C = +10 × x_B × x_C

Giá trị ròng danh mục
  = x_A × V_A + x_B × V_B + x_C × V_C
    − 30 × x_A × x_B
    + 10 × x_B × x_C
```

Mỗi điều chỉnh chỉ áp dụng **một lần** khi có đủ hai dự án liên quan. Với A+B+C, phải ghi cả −30 lẫn +10. Không lấy lợi ích A+B rồi cộng lợi ích B+C vì sẽ đếm B hai lần.

Các điều chỉnh này làm thay đổi lợi ích, không làm thay đổi ngân sách hoặc số ngày công. Đề bài không cung cấp tiết kiệm chi phí khi dùng chung kênh, nên không tự trừ thêm chi phí cho B+C.

### 3.3. Kiểm tra khả thi là bước riêng

Sau cắt giảm, một danh mục cần đồng thời thỏa mãn:

```text
Tổng ngân sách triển khai ≤ 160
Tổng ngày đội dữ liệu sử dụng ≤ 6
Mỗi dự án chỉ bắt đầu khi sẵn sàng
Một đội dữ liệu không làm hai dự án trong cùng một ngày
Mỗi dự án có đủ một khối ngày làm việc liên tục
Mọi dự án hoàn thành chậm nhất cuối ngày 6
```

Hai bất đẳng thức đầu chỉ là bước lọc nhanh. Chúng không chứng minh được lịch khả thi: C có thể đủ tổng ngày công nhưng không còn đủ ngày sau mốc sẵn sàng.

### 3.4. Sơ đồ phối hợp quyết định và phản hồi

```mermaid
flowchart TD
    D["Chốt dữ kiện và thời điểm quyết định"] --> V["Product Manager tính giá trị và tác động chéo"]
    V --> T["Liệt kê đủ tám danh mục"]
    T --> F{"Đủ ngân sách và xếp được lịch?"}
    F -->|Không| X["Loại và ghi rõ ràng buộc vi phạm"]
    F -->|Có| R["Xếp theo giá trị ròng rồi ngân sách"]
    R --> L["Project Manager lập lịch và mốc kiểm tra"]
    L --> H{"Hội đồng đầu tư phê duyệt?"}
    H -->|Chưa| D
    H -->|Có| I["Thực hiện danh mục và ghi phần hoãn"]
    I --> M["Đo lợi ích trong quý bằng cùng công thức"]
    M --> C{"Giả định hoặc lịch thay đổi?"}
    C -->|Có| D
    C -->|Không| K["Chốt chênh lệch và bài học cho kỳ sau"]
```

Nhánh loại giữ lại bằng chứng vì sao giá trị cao chưa đủ để được chọn. Vòng phản hồi quay về dữ kiện và thời điểm hiện tại, không cho phép dùng lại những ngày đã trôi qua hoặc tự coi đề xuất mới là đã được duyệt.

## 4. Phần đối chiếu: kịch bản cơ sở sau cắt giảm

### 4.1. Giá trị từng dự án và mọi tổ hợp

| Dự án | Phép tính lợi ích gộp kỳ vọng | Lợi ích gộp | Ngân sách | Giá trị ròng |
|---|---|---:|---:|---:|
| A | 1.000 × 0,60 × 0,50 × 0,60 | 180 | 90 | 90 |
| B | 800 × 0,50 × 0,50 × 0,80 | 160 | 80 | 80 |
| C | 500 × 0,80 × 0,50 × 0,70 | 140 | 70 | 70 |

Có ba dự án dạng chọn hoặc không chọn nên có `2³ = 8` danh mục:

| Danh mục | Tổng lợi ích trước tác động chéo | Điều chỉnh A+B | Điều chỉnh B+C | Tổng ngân sách | Giá trị ròng | Ngày công |
|---|---:|---:|---:|---:|---:|---:|
| Không chọn | 0 | 0 | 0 | 0 | 0 | 0 |
| A | 180 | 0 | 0 | 90 | 90 | 4 |
| B | 160 | 0 | 0 | 80 | 80 | 3 |
| C | 140 | 0 | 0 | 70 | 70 | 2 |
| A+B | 340 | −30 | 0 | 170 | 140 | 7 |
| A+C | 320 | 0 | 0 | 160 | 160 | 6 |
| B+C | 300 | 0 | +10 | 150 | 160 | 5 |
| A+B+C | 480 | −30 | +10 | 240 | 220 | 9 |

Công thức kiểm tra hàng cuối:

```text
V(A+B+C) = 180 + 160 + 140 − 30 + 10 − 240 = 220
```

Kế hoạch cũ khả thi với dữ kiện ban đầu: A ngày 1–4, B ngày 5–7, C ngày 8–9. Sau thay đổi, không được giữ nguyên danh mục chỉ vì giá trị 220 là lớn nhất trong bảng.

### 4.2. Lọc theo ràng buộc mới

| Danh mục | Trong ngân sách 160? | Có lịch hoàn thành trước hết ngày 6? | Kết luận |
|---|---|---|---|
| Không chọn | Có | Có | Khả thi, giá trị 0 |
| A | Có | Có, ví dụ ngày 1–4 | Khả thi |
| B | Có | Có, ví dụ ngày 1–3 | Khả thi |
| C | Có | Có, ngày 5–6 | Khả thi |
| A+B | Không, cần 170 | Không, cần 7 ngày | Loại |
| A+C | Có, vừa đủ 160 | Có, A ngày 1–4 rồi C ngày 5–6 | Khả thi |
| B+C | Có, cần 150 | Có, B ngày 1–3 rồi C ngày 5–6 | Khả thi |
| A+B+C | Không, cần 240 | Không, cần 9 ngày | Loại |

**Hai phương án khả thi tốt nhất là A+C và B+C, cùng giá trị ròng 160.** Tiêu chí phụ là dùng ít ngân sách hơn, nên đề xuất **B+C**:

- Ngân sách 150, thấp hơn A+C là 10.
- Dùng 5 ngày công đội dữ liệu.
- Có một ngày rảnh trong khung triển khai, nhưng ngày đó không tạo thêm lợi ích được tính trong mô hình.
- Hoãn A, chứ không bỏ vĩnh viễn sản phẩm Starlight khỏi chiến lược.

Phần ngân sách chưa sử dụng là `160 − 150 = 10`. Không cộng 10 này vào giá trị ròng 160: ngân sách chưa chi không phải lợi ích bổ sung của dự án. Tương tự, không gán giá trị tài chính cho ngày rảnh nếu đề bài chưa có một công việc thay thế tạo lợi ích được xác nhận.

So với kế hoạch cũ, dự báo danh mục giảm từ 220 còn 160, tức giảm 60 theo cùng phương pháp tính. Đây là chênh lệch **giá trị kỳ vọng của hai danh mục**, chưa phải khoản lỗ thực tế đã xảy ra.

## 5. Thử ba thay đổi độc lập

Đây là phân tích độ nhạy: mỗi lần chỉ thay **một** giả định. Sau mỗi lần thử, phục hồi dữ kiện cơ sở trước khi thử thay đổi tiếp theo. Ngân sách 160, hạn ngày 6 và C sẵn sàng đầu ngày 5 vẫn giữ nguyên.

### 5.1. Thay đổi 1: tỷ lệ giữ chân của A còn 50%

```text
G_A = 1.000 × 0,50 × 0,50 × 0,60 = 150
V_A = 150 − 90 = 60

V(A+C) = 60 + 70 = 130
V(B+C) = 80 + 70 + 10 = 160
```

A mất 30 giá trị ròng so với cơ sở. B+C không chứa A nên không đổi. **B+C vẫn được ưu tiên**, lúc này hơn A+C 30 thay vì chỉ thắng bằng tiêu chí phụ.

### 5.2. Thay đổi 2: biên đóng góp của B còn 60%

Trong phép thử này, giữ chân của A trở lại 60%; không giữ kết quả của phép thử trước.

```text
G_B = 800 × 0,50 × 0,50 × 0,60 = 120
V_B = 120 − 80 = 40

V(A+C) = 90 + 70 = 160
V(B+C) = 40 + 70 + 10 = 120
```

Giữ chân của B vẫn là 50%, chỉ có biên thay đổi từ 80% xuống 60%. **Chuyển ưu tiên sang A+C**, với điều kiện hội đồng đầu tư phê duyệt và việc đổi danh mục còn kịp trước khi triển khai.

### 5.3. Thay đổi 3: lợi ích cộng thêm B+C về 0

Khôi phục toàn bộ dữ kiện cơ sở, chỉ bỏ khoản cộng hưởng +10:

```text
V(A+C) = 90 + 70 = 160
V(B+C) = 80 + 70 + 0 = 150
```

**Ưu tiên A+C.** B+C vẫn dùng ít hơn 10 ngân sách nhưng kém 10 giá trị ròng. Tiêu chí phụ không được lấn át tiêu chí chính khi giá trị đã khác nhau.

### 5.4. Bảng đối chiếu đầy đủ

Đơn vị: triệu đồng giá trị ròng. Các cột là những kịch bản độc lập, không phải thay đổi cộng dồn.

| Danh mục | Cơ sở sau cắt giảm | Chỉ A giữ chân 50% | Chỉ biên B còn 60% | Chỉ cộng hưởng B+C về 0 |
|---|---:|---:|---:|---:|
| Không chọn | 0 | 0 | 0 | 0 |
| A | 90 | 60 | 90 | 90 |
| B | 80 | 80 | 40 | 80 |
| C | 70 | 70 | 70 | 70 |
| A+B, không khả thi | 140 | 110 | 100 | 140 |
| A+C | 160 | 130 | 160 | 160 |
| B+C | 160 | 160 | 120 | 150 |
| A+B+C, không khả thi | 220 | 190 | 180 | 210 |
| **Danh mục ưu tiên trong tập khả thi** | **B+C** | **B+C** | **A+C** | **A+C** |

Ngân sách và ngày công không thay đổi trong ba phép thử nên A+B và A+B+C vẫn bị loại. Không lấy 190 hay 210 ở hàng cuối để phủ nhận kết quả ưu tiên trong tập khả thi.

### 5.5. Nhìn điểm đổi lựa chọn thay vì chỉ nhìn một con số

Vì A+C và B+C đều có C, có thể so sánh phần khác nhau:

```text
V(B+C) − V(A+C) = V_B + cộng_hưởng_BC − V_A
```

Ở cơ sở, `80 + 10 − 90 = 0`. Điều này cho thấy lựa chọn B+C khá nhạy với giả định biên B và cộng hưởng:

- Nếu chỉ giữ chân A thay đổi: `V_A = 300 × r_A − 90`. Hai danh mục bằng giá trị khi `r_A = 60%`.
- Nếu chỉ biên B thay đổi: `V_B = 200 × m_B − 80`. Hai danh mục bằng giá trị khi `m_B = 80%`.
- Nếu chỉ cộng hưởng B+C thay đổi: hai danh mục bằng giá trị khi khoản cộng hưởng bằng 10.

Tại điểm bằng nhau, dùng ít ngân sách hơn khiến B+C được chọn. Khi B+C có giá trị thấp hơn A+C, phải chuyển sang tiêu chí chính. Các ngưỡng trên chỉ đúng khi những dữ kiện còn lại giữ nguyên và cả hai lịch vẫn khả thi; chúng không phải ngưỡng chung cho mọi danh mục.

## 6. Ghép quyết định giá trị với lịch triển khai

### 6.1. Lịch từng ngày cho hai phương án tốt nhất

Ký hiệu: “rảnh” nghĩa là đội dữ liệu không được phân công dự án nào trong danh mục. Không có hai dự án chạy song song.

| Ngày | Phương án B+C, đề xuất cơ sở | Phương án A+C, phương án thay thế | Phụ thuộc hoặc kiểm tra |
|---|---|---|---|
| 1 | B, ngày công 1/3 | A, ngày công 1/4 | A và B đã sẵn sàng |
| 2 | B, ngày công 2/3 | A, ngày công 2/4 | C vẫn chưa có dữ liệu đầu vào |
| 3 | B, ngày công 3/3, hoàn tất B | A, ngày công 3/4 | Xác nhận lại mốc dữ liệu C |
| 4 | **Rảnh, chờ mốc C** | A, ngày công 4/4, hoàn tất A | Không được kéo C lên sớm hơn dữ liệu |
| 5 | C, ngày công 1/2 | C, ngày công 1/2 | Chỉ khởi động khi dữ liệu C thực sự sẵn sàng |
| 6 | C, ngày công 2/2, hoàn tất C | C, ngày công 2/2, hoàn tất C | Hạn cuối và kiểm tra bàn giao |

Ngày 4 rảnh trong lịch B+C là một cách xếp lịch hợp lệ khi ưu tiên hoàn thành B sớm. Có thể dời B sang ngày 2–4 và để ngày 1 rảnh, nhưng điều đó không tăng giá trị và không giúp C bắt đầu trước ngày 5.

Cả hai phương án đều dùng **một nguồn lực chung là đội dữ liệu** và đều phụ thuộc vào dữ liệu C đầu ngày 5. B+C dùng ít tổng ngày công hơn nhưng **không có ngày đệm sau C**: nếu C trễ một ngày thì ngày 4 đã trôi qua không thể bù cho việc thiếu dữ liệu.

Đây là lý do không thể chỉ báo “còn dư một ngày công nên an toàn”.

### 6.2. Nếu C chỉ sẵn sàng đầu ngày 6

C cần hai ngày liên tục, nên lịch sớm nhất của C là ngày 6–7, vượt hạn cuối ngày 6. Vì vậy C, A+C và B+C đều không còn khả thi. A+B vẫn vượt cả ngân sách lẫn số ngày; không có cách chia nhỏ để cứu lịch.

**Nếu biết thay đổi này trước khi ngày 1 bắt đầu**, dùng các giả định tài chính cơ sở để so sánh lại:

| Danh mục còn khả thi | Giá trị ròng | Ngân sách | Lịch minh họa |
|---|---:|---:|---|
| Không chọn | 0 | 0 | Rảnh ngày 1–6 |
| A | 90 | 90 | A ngày 1–4, rảnh ngày 5–6 |
| B | 80 | 80 | B ngày 1–3, rảnh ngày 4–6 |

Khi đó **chọn riêng A**, giá trị ròng kỳ vọng 90; hoãn B và C, trình hội đồng đầu tư phê duyệt. Không lấy các giả định bất lợi của ba phép thử độc lập để cộng dồn vào tình huống này.

Nếu chỉ phát hiện C trễ sau khi B đã chạy xong ngày 1–3, không được báo rằng còn có thể chuyển ngay sang A ngày 1–4. Chỉ còn ba ngày 4–6, trong khi A cần bốn ngày. Với lịch đã thực hiện đó và phạm vi ứng viên của đề bài, không còn dự án mới nào hoàn thành kịp; phải báo lại danh mục thực hiện B và đề xuất hoãn C. Giá trị dự báo của B theo giả định cơ sở là 80, không phải 90.

Sự khác biệt này đến từ **thời điểm ra quyết định**, không phải từ một cách tính giá trị mới. Khi tái lập kế hoạch, không dùng chi phí đã chìm để ép tiếp tục một phương án không khả thi; cũng không ghi lại chi phí đã phát sinh thành một khoản chi mới lần nữa.

### 6.3. Mốc kiểm tra và trách nhiệm

Các mốc dưới đây là **đề xuất quản trị cho mô phỏng**, không phải dữ kiện bổ sung của đề:

| Mốc kiểm tra | Nội dung cần xác nhận | Người chịu trách nhiệm cung cấp hoặc tổng hợp | Nơi quyết định |
|---|---|---|---|
| Trước ngày 1 | Ngân sách 160, năng lực ngày 1–6, mốc dữ liệu C ngày 5, các giả định tài chính | Tài chính, trưởng đội dữ liệu và chủ sở hữu dữ liệu C; hai PM tổng hợp | Hội đồng đầu tư duyệt danh mục và phần hoãn |
| Cuối ngày 3 | B hoàn tất theo lịch; C có còn chắc chắn sẵn sàng đầu ngày 5? | Project Manager và chủ sở hữu dữ liệu C | Báo hội đồng nếu cần thay đổi phạm vi hoặc hoãn |
| Đầu ngày 5 | Đủ dữ liệu để bắt đầu khối hai ngày của C | Chủ sở hữu dữ liệu C xác nhận; Project Manager kiểm tra lịch | Nếu không đạt, trình quyết định hoãn C |
| Cuối ngày 6 | Hoàn tất đủ công việc, ghi nhận ngân sách và phạm vi bàn giao | Project Manager, trưởng đội dữ liệu, Tài chính | Ghi nhận kết quả so với quyết định đã duyệt |
| Trong quý và khi chốt quý | Đo các biến giá trị theo cùng định nghĩa | Product Manager cùng phân tích dữ liệu và Tài chính | Hội đồng xem lại danh mục kỳ tiếp theo |

Kiểm tra cuối ngày 3 giúp phát hiện vấn đề, nhưng không tạo ra quyền quay lại ngày 1. Phương án dự phòng A phải được đánh giá trước khi cam kết lịch nếu muốn bảo toàn lựa chọn này.

Project Manager có thể đề xuất lịch hoặc báo mốc không đạt. Product Manager có thể đề xuất đổi ưu tiên. **Cả hai không tự phê duyệt việc hoãn hoặc thay đổi danh mục thuộc quyền hội đồng đầu tư.**

## 7. Sản phẩm mẫu: biên bản chung từ phân tích đến phê duyệt

Mẫu dưới đây là **biên bản đề xuất trong bài tập**, chưa phải một phê duyệt đã xảy ra. Vai trò được nêu thay cho tên người vì tình huống không cung cấp danh tính cụ thể.

> **Chủ đề:** Điều chỉnh danh mục quý cho Starlight, Orbit và Atlas  
> **Mốc quyết định đề xuất:** Trước ngày 1  
> **Người lập:** Product Manager và Project Manager  
> **Người phê duyệt:** Hội đồng đầu tư  
> **Trạng thái:** Chờ hội đồng xem xét và phê duyệt
>
> **Bối cảnh:** Ngân sách giảm từ 240 xuống 160; đội dữ liệu chỉ có ngày 1–6; dữ liệu C sẵn sàng đầu ngày 5. Không có dự án bắt buộc.
>
> **Đề xuất cơ sở:** Thực hiện B+C. Tổng ngân sách 150, tổng ngày công 5. B chạy ngày 1–3; ngày 4 rảnh; C chạy ngày 5–6. Điều kiện là dữ liệu C sẵn sàng đúng đầu ngày 5.
>
> **Giá trị dự kiến:** Lợi ích gộp B là 160, C là 140, cộng hưởng B+C là +10; giá trị ròng = 160 + 140 + 10 − 150 = 160. Không có điều chỉnh A+B vì không chọn A.
>
> **So sánh phương án:** A+C cũng đạt 160 nhưng cần 160 ngân sách và 6 ngày công. Chọn B+C theo tiêu chí phụ dùng ít ngân sách hơn. A+B và A+B+C không khả thi sau cắt giảm.
>
> **Phần hoãn:** Hoãn A trong quý này; xem xét lại khi có dữ kiện và năng lực cho kỳ sau. Việc hoãn A không đồng nghĩa phủ nhận giá trị riêng 90 của A.
>
> **Điều kiện phải trình xét lại:** Biên B, giữ chân A, cộng hưởng B+C hoặc mốc dữ liệu C thay đổi. Nếu xác nhận trước ngày 1 rằng C chỉ sẵn sàng ngày 6, đề xuất thay bằng riêng A với giá trị 90 và hoãn B, C. Nếu biết muộn hơn, phải lập lại lịch từ trạng thái thực tế, không dùng lịch dự phòng đã mất khả năng thực hiện.
>
> **Xác nhận giả định cần có:** Phân tích dữ liệu xác nhận số khách đủ điều kiện và cách tính giữ chân; Tài chính xác nhận doanh thu, biên và ngân sách; chủ sở hữu kênh phân phối cùng phân tích dữ liệu xác nhận cộng hưởng B+C; nhóm sản phẩm liên quan xác nhận cách đo thay thế doanh thu A+B; chủ sở hữu dữ liệu C xác nhận ngày sẵn sàng; trưởng đội dữ liệu xác nhận năng lực và số ngày.
>
> **Ngày kiểm tra lại:** Trước ngày 1, cuối ngày 3, đầu ngày 5, cuối ngày 6; đối chiếu lợi ích trong quý và chốt khi kết thúc quý.
>
> **Bằng chứng phê duyệt cần ghi:** Danh mục được duyệt, phần hoãn, điều kiện áp dụng, vai trò/người phê duyệt thực tế và thời điểm phê duyệt. Chưa có xác nhận thì không ghi “đã duyệt”.

Biên bản nên giữ lại cả lý do chọn B+C lẫn lý do loại các phương án khác. Khi biên B thay đổi, nhóm sẽ biết quyết định nào cần mở lại, thay vì tranh luận lại từ đầu bằng cảm nhận.

**Ba điểm phân tích thiết kế của sản phẩm đầu ra:**

1. **Tách giá trị riêng và điều chỉnh chéo:** Biên bản ghi 160 của B, 140 của C, +10 cộng hưởng rồi mới trừ ngân sách 150. Cách này kiểm toán được con số 160 và cho phép bỏ đúng một giả định khi kiểm tra độ nhạy, không sửa lẫn chi phí.
2. **Gắn lựa chọn với lịch và điều kiện bắt đầu:** Ghi B ngày 1–3, ngày 4 rảnh và C ngày 5–6 thay vì chỉ ghi tổng 5 ngày. Nhờ đó người duyệt nhìn thấy ngay rủi ro C không có đệm sau mốc sẵn sàng, dù đội vẫn có một ngày chưa sử dụng.
3. **Tách đề xuất, xác nhận giả định và phê duyệt:** Hai PM lập đề xuất; các chủ sở hữu xác nhận số liệu; hội đồng duyệt danh mục và phần hoãn. Ghi trạng thái chờ duyệt ngăn việc triển khai một quyết định chưa có thẩm quyền, còn lưu công thức giúp đối chiếu lợi ích sau quý.

**Nhánh ngoại lệ của mẫu:** Nếu trước ngày 1 xác nhận C chỉ sẵn sàng đầu ngày 6, thay phần đề xuất bằng A, ngân sách 90, giá trị 90, lịch ngày 1–4 và hoãn B, C; trình hội đồng duyệt lại. Nếu B đã hoàn tất ngày 3 mới biết C trễ, phải ghi kết quả thực hiện B và đề xuất hoãn C như mục 6.2, không sao chép phương án A vốn đã mất cửa sổ triển khai.

## 8. Đối chiếu lợi ích thực tế trong quý

### 8.1. Giữ cùng định nghĩa giữa dự báo và thực tế

Tạo bảng theo dõi cho các dự án được duyệt, không chỉ theo dõi doanh thu tổng:

| Đại lượng | Cần ghi nhất quán | Vai trò xác nhận |
|---|---|---|
| Khách đủ điều kiện | Quy tắc chọn nhóm khách và kỳ đo | Phân tích dữ liệu |
| Tỷ lệ giữ chân | Nhóm khách, mẫu số, mốc quan sát như khi dự báo | Phân tích dữ liệu và Product Manager |
| Doanh thu mỗi khách còn lại | Cùng đơn vị triệu đồng, cùng phạm vi quý | Tài chính |
| Biên đóng góp | Các khoản chi phí cấu thành và cùng cách tính | Tài chính |
| Ngân sách triển khai thực tế | Chi phí thuộc dự án trong phạm vi đang đối chiếu | Tài chính và Project Manager |
| Tác động chéo | Phần cộng hoặc trừ riêng, tránh đếm trong doanh thu rồi cộng/trừ lần nữa | Phân tích dữ liệu, chủ sản phẩm/kênh và Tài chính |
| Tiến độ và năng lực | Ngày dữ liệu sẵn sàng, ngày bắt đầu, ngày hoàn tất, ngày công dùng thực tế | Project Manager và trưởng đội dữ liệu |

Với B+C, dự báo gốc cần lưu là:

```text
B: 800 khách; giữ chân 50%; doanh thu 0,50; biên 80%; ngân sách 80
C: 500 khách; giữ chân 80%; doanh thu 0,50; biên 70%; ngân sách 70
Cộng hưởng B+C: +10
Giá trị ròng danh mục dự báo: 160
```

Sau đó đối chiếu bằng cùng cấu trúc:

```text
Giá trị ròng B+C theo số thực tế
  = N_B_thực × r_B_thực × p_B_thực × m_B_thực
    + N_C_thực × r_C_thực × p_C_thực × m_C_thực
    + cộng_hưởng_BC_thực
    − ngân_sách_B_thực
    − ngân_sách_C_thực

Chênh lệch so với dự báo = giá trị ròng theo số thực tế − 160
```

Tỷ lệ giữ chân chỉ nhân một lần. Nếu doanh thu đầu vào đã là tổng doanh thu từ khách còn lại, không tiếp tục nhân số khách và giữ chân với tổng doanh thu ấy; cần đưa dữ liệu về cùng cấu trúc trước khi so sánh.

### 8.2. Đo biến đầu vào và kiểm chứng giả thuyết

Các chỉ số cần đo trong quý gồm:

- Giữ chân thực tế của nhóm khách đã xác định, đặc biệt giả định tạo ra lợi ích B và C.
- Doanh thu mỗi khách còn lại và biên đóng góp thực tế.
- Chi phí triển khai so với ngân sách được duyệt.
- Phần cộng hưởng B+C có được chứng minh theo cách đo đã thống nhất hay không.
- Mức độ đúng hạn của dữ liệu C và ngày bàn giao thực tế.

Lợi ích theo quy ước tài chính của bài không tự chứng minh quan hệ nhân quả. Để khẳng định cộng hưởng +10 đến từ dùng chung kênh, cần thống nhất cách đối chiếu phù hợp trước khi triển khai, chẳng hạn nhóm so sánh tương đương hoặc thử nghiệm khi có thể. Không lấy toàn bộ tăng trưởng của Orbit và Atlas rồi gán cho cộng hưởng.

Đối với A bị hoãn, chưa có lợi ích triển khai để ghi nhận trong danh mục quý này. Có thể tiếp tục theo dõi giả định của A để chuẩn bị kỳ sau, nhưng không cộng giá trị kỳ vọng 90 vào lợi ích đã thực hiện của B+C.

Nếu tách nguyên nhân chênh lệch theo giữ chân, doanh thu và biên, cần dùng một thứ tự thay biến cố định hoặc ghi rõ phần tương tác. Cộng ba chênh lệch độc lập tính trên cùng dữ kiện gốc có thể không bằng chênh lệch tổng khi nhiều biến cùng đổi.

## 9. Quy trình tái sử dụng

Quy trình ngắn cho một lần điều chỉnh danh mục:

```text
1. Chốt phiên bản dữ kiện và thời điểm ra quyết định.
2. Tính giá trị riêng, ghi rõ đơn vị và công thức.
3. Liệt kê đủ danh mục; thêm từng tác động chéo đúng một lần.
4. Loại danh mục vượt ngân sách hoặc không xếp được lịch.
5. Chọn giá trị ròng cao nhất; nếu hòa, dùng tiêu chí phụ đã thống nhất.
6. Thử từng giả định độc lập từ cùng một kịch bản cơ sở.
7. Lập lịch và điều kiện mở lại quyết định.
8. Trình đúng người có quyền duyệt, ghi rõ phần hoãn.
9. Đo thực tế bằng cùng định nghĩa và lưu chênh lệch.
```

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai trong tình huống này | Cách sửa |
|---|---|---|
| Chọn A vì giá trị riêng lớn nhất rồi cố ghép thêm dự án | Tối ưu từng dự án riêng không chứng minh danh mục tốt nhất | Liệt kê cả 8 danh mục và lọc khả thi |
| Chọn cả ba vì được 220 | Bỏ qua ngân sách 160 và hạn ngày 6 | Chỉ xếp hạng các danh mục khả thi |
| Cộng các giá trị riêng mà bỏ tác động chéo | Bỏ mất −30 của A+B và +10 của B+C | Ghi hai cột điều chỉnh riêng |
| Nhân thêm xác suất giữ chân với giá trị đã tính | Đếm rủi ro giữ chân hai lần | Theo đúng công thức gốc |
| Cho rằng B+C chỉ cần 5 ngày nên C trễ một ngày vẫn ổn | Ngày rảnh nằm trước khi C có dữ liệu | Vẽ lịch ngày 1–6 với mốc sẵn sàng |
| Dùng 10 ngân sách còn thừa để tăng giá trị danh mục | Cộng lại khoản chưa chi dù đã trừ chi phí đúng cách | Giữ giá trị B+C là 160 |
| Cộng dồn ba thay đổi độc lập | Trả lời một kịch bản khác với yêu cầu | Khôi phục cơ sở trước mỗi phép thử |
| Chọn B+C khi cộng hưởng về 0 chỉ vì rẻ hơn | Dùng tiêu chí phụ khi giá trị không còn bằng nhau | Chọn A+C, giá trị 160 thay vì 150 |
| Sau ngày 3 vẫn ghi dự phòng A chạy ngày 1–4 | Sử dụng thời gian đã trôi qua | Lập lại lịch từ trạng thái thực tế |
| Hai PM tự ghi đã hoãn A mà chưa có phê duyệt | Sai thẩm quyền của hội đồng đầu tư | Ghi là đề xuất cho đến khi có xác nhận |

## Bài thực hành

Bốn bài dưới đây độc lập: mỗi bài bắt đầu lại từ dữ kiện cơ sở của `danh-muc-ba-san-pham`, không kế thừa thay đổi hay kết quả triển khai của bài trước. Tất cả số tiền là triệu đồng trong cùng quý; giữ chân chỉ được nhân một lần.

### Bài 1. Kiểm toán giá trị danh mục

**Đầu vào:** A có 1.000 khách, giữ chân 60%, doanh thu mỗi khách 0,50, biên 60%, ngân sách 90; B tương ứng 800, 50%, 0,50, 80%, 80; C tương ứng 500, 80%, 0,50, 70%, 70. Điều chỉnh A+B là −30, B+C là +10, A+C bằng 0.

**Yêu cầu đầu ra:** Tính lợi ích gộp và giá trị ròng của từng dự án. Lập bảng đủ tám danh mục, ghi riêng hai cột tác động chéo và giá trị ròng cuối cùng. Giải thích vì sao A+B+C không được tính bằng cách cộng nguyên giá trị A+B với B+C.

### Bài 2. Thử giả định mà không trộn kịch bản

**Đầu vào:** Dùng dữ kiện gốc của Bài 1, nhưng đây là bài độc lập. Ngân sách 160, hạn ngày 6, C sẵn sàng đầu ngày 5; A, B sẵn sàng ngày 1. A cần 4 ngày, B cần 3, C cần 2 ngày liên tục trên một đội dữ liệu. Thử riêng từng ca: A giữ chân 50%; biên B còn 60%; cộng hưởng B+C bằng 0. Các đại lượng không được nêu giữ nguyên cơ sở.

**Yêu cầu đầu ra:** Với mỗi ca, tính giá trị dự án hoặc điều chỉnh bị thay đổi, so sánh A+C với B+C, chọn danh mục khả thi tốt nhất và nêu phần hoãn. Giải thích vì sao tiêu chí ngân sách không cứu được phương án có giá trị thấp hơn.

### Bài 3. Kiểm tra lịch và cửa sổ dự phòng

**Đầu vào:** Quay lại tài chính cơ sở: A, B, C lần lượt có giá trị ròng 90, 80, 70; ngân sách tương ứng 90, 80, 70; cộng hưởng B+C +10 và thay thế A+B −30. Ngân sách tổng 160, một đội dữ liệu chỉ rảnh ngày 1–6. A cần 4 ngày, B cần 3, đều sẵn sàng ngày 1; C cần 2 ngày, sẵn sàng đầu ngày 5. Không chia nhỏ dự án.

**Yêu cầu đầu ra:** Lập bảng ngày 1–6 cho B+C và A+C, đánh dấu ngày rảnh và phụ thuộc dữ liệu C. Xử lý riêng hai thời điểm biết C lùi đến đầu ngày 6: (a) trước ngày 1; (b) cuối ngày 3 sau khi B đã hoàn tất theo lịch. Nêu ngày kiểm tra lại, người xác nhận dữ liệu và nơi phê duyệt phần hoãn.

### Bài 4. Biên bản và kế hoạch kiểm chứng lợi ích

**Đầu vào:** Đây là kịch bản cơ sở, không kế thừa C trễ ở Bài 3. Nhóm đề xuất B+C với ngân sách 150; B chạy ngày 1–3, ngày 4 rảnh, C ngày 5–6. B có 800 khách, giữ chân 50%, doanh thu mỗi khách 0,50, biên 80%; C có 500 khách, giữ chân 80%, doanh thu 0,50, biên 70%; cộng hưởng +10. Chưa có phê duyệt thực tế hoặc số đo cuối quý. Hội đồng đầu tư giữ quyền duyệt danh mục.

**Yêu cầu đầu ra:** Viết biên bản đề xuất ngắn gồm lựa chọn, giá trị, phần hoãn, điều kiện áp dụng, người xác nhận giả định và mốc kiểm tra. Thiết kế cấu trúc đối chiếu cuối quý, nêu công thức chênh lệch và cách kiểm chứng cộng hưởng mà không bịa số thực tế hoặc cộng trùng doanh thu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.** Lợi ích gộp lần lượt là A = 180, B = 160, C = 140; trừ ngân sách tương ứng được giá trị ròng 90, 80, 70. Bảng kiểm toán:

| Danh mục | Điều chỉnh A+B | Điều chỉnh B+C | Giá trị ròng |
|---|---:|---:|---:|
| Không chọn | 0 | 0 | 0 |
| A | 0 | 0 | 90 |
| B | 0 | 0 | 80 |
| C | 0 | 0 | 70 |
| A+B | −30 | 0 | 140 |
| A+C | 0 | 0 | 160 |
| B+C | 0 | +10 | 160 |
| A+B+C | −30 | +10 | 220 |

Mỗi dự án và mỗi điều chỉnh chỉ xuất hiện một lần. Cộng giá trị A+B với B+C sẽ đếm B hai lần; hàng cả ba phải là `90 + 80 + 70 − 30 + 10 = 220`.

**Bài 2.** Khôi phục tài chính cơ sở sau mỗi hàng:

| Ca độc lập | Đại lượng thay đổi | A+C | B+C | Chọn và hoãn |
|---|---|---:|---:|---|
| A giữ chân 50% | A = 1.000 × 0,50 × 0,50 × 0,60 − 90 = 60 | 130 | 160 | Chọn B+C, hoãn A |
| Biên B còn 60% | B = 800 × 0,50 × 0,50 × 0,60 − 80 = 40 | 160 | 120 | Chọn A+C, hoãn B |
| Cộng hưởng B+C bằng 0 | Điều chỉnh B+C = 0; A, B, C không đổi | 160 | 150 | Chọn A+C, hoãn B |

A+B và cả ba vẫn bị loại vì cần 170/240 ngân sách và 7/9 ngày; các danh mục đơn không vượt phương án thắng. Các lịch A+C và B+C vẫn khả thi khi C sẵn sàng ngày 5. Ngân sách chỉ phân xử khi bằng giá trị; không dùng mức chi thấp hơn để đổi mục tiêu tối đa hóa giá trị ròng. Cả ba lựa chọn đều là đề xuất cần hội đồng phê duyệt.

**Bài 3.** Lịch cơ sở trên cùng một đội dữ liệu:

| Ngày | B+C | A+C |
|---|---|---|
| 1 | B, ngày 1/3 | A, ngày 1/4 |
| 2 | B, ngày 2/3 | A, ngày 2/4 |
| 3 | B, ngày 3/3 | A, ngày 3/4 |
| 4 | Rảnh, chờ C | A, ngày 4/4 |
| 5 | C, ngày 1/2, cần dữ liệu sẵn sàng | C, ngày 1/2, cần dữ liệu sẵn sàng |
| 6 | C, ngày 2/2 | C, ngày 2/2 |

Hai phương án cùng giá trị 160; B+C thắng nhờ ngân sách 150 thay vì 160. Nếu C lùi sang ngày 6, C cần ngày 6–7 nên vi phạm hạn, không thể dùng ngày 4 khi chưa có dữ liệu. (a) Biết trước ngày 1: đề xuất riêng A ngày 1–4, giá trị 90, ngày 5–6 rảnh; hoãn B và C. (b) Biết cuối ngày 3 sau khi B xong: chỉ còn ngày 4–6, không đủ bốn ngày cho A; danh mục thực hiện còn B, giá trị dự báo cơ sở 80, hoãn C và không bổ sung A trong quý này.

Mốc quản trị đề xuất: kiểm tra trước ngày 1, cuối ngày 3, đầu ngày 5 và nghiệm thu cuối ngày 6. Chủ sở hữu dữ liệu C xác nhận mốc sẵn sàng, trưởng đội dữ liệu xác nhận năng lực; Project Manager tổng hợp lịch, Product Manager cập nhật giá trị. Hội đồng đầu tư phê duyệt thay đổi danh mục và phần hoãn vì hai PM không có quyền tự duyệt.

**Bài 4.** Biên bản hợp lệ có thể ghi: “Đề xuất B+C, chờ hội đồng đầu tư phê duyệt; giá trị ròng `160 + 140 + 10 − 150 = 160`; hoãn A. Điều kiện: ngân sách 160, năng lực ngày 1–6 và dữ liệu C đầu ngày 5; lịch B ngày 1–3, ngày 4 rảnh, C ngày 5–6. Phân tích dữ liệu xác nhận khách và giữ chân; Tài chính xác nhận doanh thu, biên, chi phí; chủ kênh cùng phân tích dữ liệu xác nhận cộng hưởng; chủ dữ liệu C và trưởng đội xác nhận sẵn sàng, năng lực. Kiểm tra trước ngày 1, cuối ngày 3, đầu ngày 5, cuối ngày 6 và chốt lợi ích cuối quý.” Ghi chờ duyệt vì đầu vào không có bằng chứng phê duyệt.

Bảng đối chiếu cần các cột **biến số, định nghĩa/nhóm khách/kỳ đo, dự báo gốc, số thực tế, bằng chứng, vai trò xác nhận**; các hàng gồm khách đủ điều kiện, giữ chân, doanh thu mỗi khách còn lại, biên, chi phí B/C, tác động chéo và mốc bàn giao. Để trống số thực tế cho đến khi có bằng chứng. Dùng `V_thực = N_B × r_B × p_B × m_B + N_C × r_C × p_C × m_C + S_BC − K_B − K_C` theo số thực tế; chênh lệch là `V_thực − 160`. Giữ cùng định nghĩa với dự báo để chênh lệch có ý nghĩa. Thống nhất nhóm so sánh hoặc thử nghiệm phù hợp để kiểm chứng cộng hưởng; nếu tác động đã nằm trong doanh thu đo được, phải tách ra trước khi cộng S_BC để không đếm hai lần. Không gán toàn bộ tăng trưởng cho dùng chung kênh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lợi ích gộp 180 của A không đồng nghĩa với doanh thu kỳ vọng 180?
2. Product Manager và Project Manager mỗi bên cung cấp bằng chứng gì cho quyết định, và ai duyệt việc hoãn?
3. Vì sao không dùng tỷ suất giá trị trên ngân sách để thay tiêu chí phân xử đã thống nhất?
4. Khi nào một ngày rảnh thực sự giúp chống trễ, và vì sao ngày 4 của B+C không bảo vệ được mốc C?
5. Một danh mục đạt giá trị tài chính dự kiến có tự chứng minh giả thuyết cộng hưởng là đúng không?
6. Khi tái lập lịch giữa kỳ, “không tính chi phí đã chìm” có cho phép xóa ngày đã làm hoặc thay đổi cách đối chiếu lợi ích cuối quý không?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Doanh thu kỳ vọng của A là `1.000 × 0,60 × 0,50 = 300`; lợi ích gộp theo quy ước đã nhân biên 60% nên còn 180. Phân biệt hai đại lượng giúp không áp dụng biên hai lần hoặc nhầm lợi ích với doanh thu.
2. Product Manager trình mô hình giá trị, giả định và đánh đổi; Project Manager chứng minh lịch, phụ thuộc và nguồn lực khả thi. Hội đồng đầu tư duyệt danh mục và phần hoãn, vì quyền đề xuất không đồng nghĩa quyền phê duyệt.
3. Tỷ suất là một mục tiêu khác, có thể xếp hạng khác với tối đa hóa tổng giá trị ròng. Bài đã chốt dùng ít ngân sách hơn chỉ khi bằng giá trị, nên thay tiêu chí sau khi thấy kết quả làm quyết định thiếu nhất quán.
4. Ngày rảnh chỉ giúp nếu nằm trong cửa sổ mà công việc có thể thực hiện và thỏa phụ thuộc. Ngày 4 đến trước khi dữ liệu C sẵn sàng; khi C lùi ngày 6, không thể chuyển một ngày làm C về quá khứ để đủ hai ngày trước hạn.
5. Không. Doanh thu, giữ chân hoặc biên có thể bù trừ nhau khiến tổng đạt dự báo dù cộng hưởng không tồn tại. Cần phép đối chiếu phù hợp và định nghĩa tác động chéo trước khi đo để kiểm chứng nguyên nhân, không chỉ quan sát tổng tiền.
6. Không. Chi phí đã chìm không được dùng để ép lựa chọn tương lai, nhưng ngày đã trôi qua vẫn ràng buộc lịch. Khi đối chiếu toàn quý vẫn giữ cấu trúc chi phí thực tế trong cùng phạm vi, không xóa chi phí đã ghi hoặc trừ lại lần nữa; nếu không sẽ tạo ra lợi ích giả.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi cùng đơn vị triệu đồng, cùng quý và tách doanh thu mỗi khách khỏi doanh thu tổng.
- [ ] Tính A, B, C ra lợi ích gộp 180, 160, 140 và giá trị ròng 90, 80, 70; giữ chân chỉ xuất hiện một lần.
- [ ] Liệt kê đủ tám danh mục, kể cả không chọn; mỗi dự án chỉ nhận trọn gói.
- [ ] Ghi −30 A+B và +10 B+C đúng một lần, tách khỏi ngân sách và ngày công.
- [ ] Loại A+B và cả ba do vượt ràng buộc trước khi xếp hạng giá trị.
- [ ] Có lịch từng ngày cho B+C và A+C, không trùng nguồn lực và không khởi động C trước ngày 5.
- [ ] Giải thích B+C thắng hòa nhờ ngân sách 150; không cộng tiền chưa chi hay ngày rảnh vào giá trị 160.
- [ ] Ba ca độ nhạy bắt đầu độc lập từ cùng cơ sở và lần lượt chọn B+C, A+C, A+C.
- [ ] Nhánh C sẵn sàng ngày 6 ghi rõ thời điểm biết tin; chỉ dùng phương án A khi lịch còn cho phép.
- [ ] Biên bản phân biệt đề xuất với phê duyệt, ghi hội đồng đầu tư duyệt phần hoãn và các mốc kiểm tra lại.
- [ ] Có người xác nhận từng giả định và kế hoạch đo trong quý, giữ cùng công thức và tránh cộng trùng tác động chéo.
- [ ] Đối chiếu mọi đề thực hành với đáp án tương ứng; không điền số thực tế hoặc ghi đã duyệt khi chưa có bằng chứng.

## Ghi nhớ

**Kết quả cần nhớ:** Với dữ kiện cơ sở sau cắt giảm, A+C và B+C đều đạt 160; chọn B+C vì dùng 150 ngân sách thay vì 160. Ba phép thử độc lập lần lượt ưu tiên B+C, A+C và A+C. Nếu biết trước ngày 1 rằng C chỉ sẵn sàng ngày 6, chọn riêng A, giá trị 90. Mọi kết quả đều phải đi cùng lịch khả thi và phê duyệt đúng thẩm quyền.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu nguyên tắc quản trị và thẩm định, không phải nguồn của số liệu mô phỏng. Khi liên kết dẫn trang gốc cơ quan, tra theo đúng tên tài liệu ghi kèm.

1. [Project Management Institute — The Standard for Portfolio Management](https://www.pmi.org/): Tra cứu quản trị danh mục, lựa chọn thành phần danh mục theo mục tiêu chiến lược, phân bổ nguồn lực và quyền ra quyết định.
2. [ISO — ISO 21504, Project, programme and portfolio management — Guidance on portfolio management](https://www.iso.org/): Tra cứu hướng dẫn quản lý danh mục, vai trò quản trị, đánh giá thành phần và xem xét lại danh mục khi điều kiện thay đổi.
3. [HM Treasury — The Green Book](https://www.gov.uk/): Tra cứu thẩm định phương án, chi phí và lợi ích, phân tích độ nhạy cùng vai trò của theo dõi và đánh giá; áp dụng cách tư duy vào mô phỏng, không thay quy ước tính riêng của đề bài.
