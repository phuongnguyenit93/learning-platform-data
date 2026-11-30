# Bài toán quyết định, tìm kiếm, đếm và tối ưu hóa

Khi nghe câu “hãy giải bài toán này”, ta thường nghĩ ngay đến việc tìm một đáp án. Nhưng trong khoa học máy tính, ngay cả khi sử dụng **cùng dữ liệu và cùng quy tắc hợp lệ**, người dùng có thể yêu cầu bốn kiểu kết quả rất khác nhau: **có tồn tại lời giải không**, **hãy đưa ra một lời giải**, **có bao nhiêu lời giải**, hoặc **lời giải tốt nhất là gì**. Đó lần lượt là các **bài toán quyết định (decision)**, **tìm kiếm (search)**, **đếm (counting)** và **tối ưu hóa (optimization)**.

Phân biệt bốn loại bài toán giúp đặc tả đúng yêu cầu trước khi chọn thuật toán và cấu trúc dữ liệu. Nó cũng giúp xác định điều gì cần chứng minh, kiểm thử, lưu trữ và tính toán. Một câu hỏi chỉ cần trả lời “có/không” có thể được giải bằng cách dừng ngay khi tìm thấy một phương án; câu hỏi “có bao nhiêu phương án” lại không thể làm như vậy nếu cần đếm chính xác.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nhận diện bốn loại bài toán qua **kiểu đầu ra** và tiêu chí thành công.
2. Viết đặc tả đầu vào, tập phương án hợp lệ, đầu ra và điều kiện kiểm chứng cho từng loại.
3. Chuyển cùng một tình huống thực tế thành bốn câu hỏi tính toán khác nhau.
4. Thiết kế thuật toán duyệt phương án, giải thích tính đúng và điểm dừng.
5. Phân biệt chi phí tìm một lời giải, đếm mọi lời giải và chứng minh tính tối ưu; biết giới hạn của cách duyệt toàn bộ.
6. Liên hệ các bài toán với truy vấn cơ sở dữ liệu, mạng, thuật toán đồ thị và hệ thống phần mềm.

## 1. Điểm chung: dữ liệu, phương án và quy tắc hợp lệ

Trước khi đặt câu hỏi thuộc loại nào, cần xác định **một thể hiện bài toán** (instance), tức bộ dữ liệu cụ thể đầu vào; **một phương án** (candidate solution); và **điều kiện hợp lệ** (feasibility constraints).

Ví dụ: một câu lạc bộ có ngân sách **9 đơn vị** để chọn các hạng mục trang bị cho hoạt động học tập:

| Hạng mục | Mã | Chi phí | Giá trị sử dụng |
| --- | :---: | ---: | ---: |
| Bộ tài liệu | A | 3 | 4 |
| Bộ dụng cụ | B | 4 | 5 |
| Thiết bị trình chiếu | C | 5 | 7 |
| Thiết bị ghi hình | D | 6 | 8 |

Quy ước của ví dụ:

- Mỗi hạng mục chỉ được chọn **tối đa một lần**; có thể không chọn hạng mục nào.
- Chi phí và giá trị đều là số nguyên không âm, được đo trên cùng thang đo tương ứng.
- Một tập hạng mục **hợp lệ** nếu tổng chi phí **không vượt quá 9**.
- Giá trị của một tập bằng tổng giá trị của các hạng mục thuộc tập ấy; ví dụ, tập {A, D} có chi phí 3 + 6 = 9 và giá trị 4 + 8 = 12.
- Các hạng mục có mã phân biệt; **thứ tự chọn không tạo ra phương án mới**. {A, D} và {D, A} là cùng một tập.
- Khi cần ngưỡng chất lượng, ta đặt **T = 12**: phương án đạt yêu cầu nếu vừa hợp lệ về ngân sách vừa có giá trị ít nhất 12.

Mỗi phương án là một **tập con** của {A, B, C, D}; bốn hạng mục tạo ra 2⁴ = 16 tập con, kể cả tập rỗng. Việc quy định “mỗi món tối đa một lần” và “không tính thứ tự” là thiết yếu: nếu được phép chọn lặp lại, hoặc thứ tự có ý nghĩa, số phương án sẽ khác.

### Ký hiệu chung

Với n hạng mục, gọi I = {1, 2, …, n}; mỗi hạng mục i có chi phí cᵢ và giá trị vᵢ. Một phương án S là tập con của I.

- **Chi phí:** cost(S) = tổng cᵢ với i thuộc S.
- **Giá trị:** value(S) = tổng vᵢ với i thuộc S.
- **Tập phương án hợp lệ:** F = {S ⊆ I | cost(S) ≤ B}, trong đó B là ngân sách.
- **Tập phương án đạt ngưỡng:** Q = {S ∈ F | value(S) ≥ T}.

Ở ví dụ này B = 9 và T = 12. Những ký hiệu giúp ta đặt bốn câu hỏi khác nhau về **cùng F và Q** mà không phải phát minh lại quy tắc mỗi lần.

## 2. Bài toán quyết định: có tồn tại phương án đạt yêu cầu không?

**Bài toán quyết định** hỏi một mệnh đề có đúng hay sai. Đầu ra thuộc tập {Có, Không}, thường được biểu diễn bằng Boolean (true/false).

Đặc tả của ví dụ:

> **Đầu vào:** các hạng mục cùng chi phí và giá trị, ngân sách B = 9, ngưỡng T = 12. **Câu hỏi:** có tồn tại tập S có tổng chi phí ≤ 9 và tổng giá trị ≥ 12 không? **Đầu ra:** Có hoặc Không.

Viết gọn bằng logic: **∃ S ∈ F sao cho value(S) ≥ T?**

**Đáp án: Có**, bởi {A, D} có tổng chi phí 9 và tổng giá trị 12. Với bài toán quyết định, việc trưng ra phương án đó là một **chứng cứ cho câu trả lời Có**. Người yêu cầu chỉ cần biết tính tồn tại, nên thuật toán có thể ngừng ngay khi tìm thấy phương án đáp ứng ngưỡng.

Ngược lại, để trả lời **Không một cách chắc chắn**, cần có lý do rằng không phương án hợp lệ nào đạt ngưỡng. Việc thử vài trường hợp rồi không thấy đáp án chưa phải chứng minh không tồn tại; thuật toán phải tìm hết không gian liên quan, hoặc dùng một phương pháp có tính đúng đắn đã được lập luận.

**Ví dụ khác:** “Có đường đi giữa hai máy chủ trong đồ thị kết nối mạng không?”, “Có lịch phân công không trùng ca không?”, “Cơ sở dữ liệu có ít nhất một bản ghi thỏa điều kiện không?”. Tất cả đều yêu cầu câu trả lời nhị phân.

## 3. Bài toán tìm kiếm: hãy chỉ ra một phương án

**Bài toán tìm kiếm** yêu cầu xuất ra **một đối tượng cụ thể** thỏa điều kiện, hoặc báo không có đối tượng nào. Khác với bài toán quyết định, chỉ nói “Có” là chưa đủ.

Đặc tả:

> Tìm một tập S sao cho cost(S) ≤ 9 và value(S) ≥ 12. Nếu có nhiều phương án, có thể trả về bất kỳ phương án nào; nếu không có, trả về “không tồn tại”.

**Một đáp án hợp lệ:** {A, D}. Ngoài ra, {B, C} cũng hợp lệ: chi phí 4 + 5 = 9, giá trị 5 + 7 = 12. Do đặc tả không yêu cầu ưu tiên một trong hai, cả hai đều là kết quả đúng.

Cần phân biệt **tìm một** với **liệt kê tất cả**:

- **Tìm một lời giải:** có thể dừng ngay khi thấy một phương án phù hợp.
- **Liệt kê mọi lời giải:** cần xuất toàn bộ các phương án đạt ngưỡng. Đây là yêu cầu đầu ra khác, có thể tốn nhiều thời gian và bộ nhớ hơn chỉ tìm một lời giải.
- **Tìm một lời giải tối ưu:** phải chứng minh không tồn tại phương án tốt hơn; đây đã là bài toán tối ưu hóa, không chỉ là tìm một lời giải hợp lệ.

Để kiểm chứng một kết quả tìm kiếm, ta kiểm tra hai điều kiện trên tập trả về: tổng chi phí ≤ B và tổng giá trị ≥ T. Nhưng nếu thuật toán báo “không tồn tại”, cần xem xét **tính đầy đủ** của phương pháp, không chỉ tính hợp lệ của một đáp án.

## 4. Bài toán đếm: có bao nhiêu phương án đạt yêu cầu?

**Bài toán đếm** hỏi **số lượng** phương án khác nhau thỏa điều kiện. Kết quả là một số nguyên không âm.

Đặc tả:

> Có bao nhiêu tập S phân biệt sao cho cost(S) ≤ 9 và value(S) ≥ 12?

Viết gọn: **|Q|**, tức kích thước tập các phương án đạt ngưỡng.

Với dữ liệu đã cho:

| Phương án | Tổng chi phí | Tổng giá trị | Đạt ngưỡng? |
| --- | ---: | ---: | :---: |
| {A, D} | 9 | 12 | Có |
| {B, C} | 9 | 12 | Có |

Các tập khác hoặc có tổng giá trị nhỏ hơn 12 khi không vượt ngân sách, hoặc vượt ngân sách. Vì vậy **kết quả đếm là 2**.

Lưu ý cách hiểu:

- **Không đếm thứ tự:** {A, D} và {D, A} chỉ tính một phương án.
- **Không đếm nghiệm không hợp lệ:** {A, B, C} có giá trị 16 nhưng chi phí 12, nên không được tính.
- **Đếm phương án đạt ngưỡng** khác với **đếm mọi phương án hợp lệ về ngân sách** và khác với **đếm số phương án đạt giá trị tối ưu**. Ba phép đếm có thể cho các số khác nhau.
- Số lượng có thể rất lớn, tới mức cần kiểu số nguyên độ rộng lớn tùy ngôn ngữ lập trình và phạm vi bài toán.

Biết **có ít nhất một** phương án là thông tin yếu hơn biết **chính xác có bao nhiêu**. Một cách giải quyết định chỉ cần thấy một phương án rồi dừng không đủ cho nhiệm vụ đếm chính xác.

## 5. Bài toán tối ưu hóa: phương án nào tốt nhất?

**Bài toán tối ưu hóa** yêu cầu đạt giá trị mục tiêu **tốt nhất** trong những phương án hợp lệ; thường là **nhỏ nhất** hoặc **lớn nhất**. Nó luôn cần chỉ rõ **ràng buộc**, **hàm mục tiêu** và cách xử lý khi có nhiều phương án đồng hạng.

Đặc tả của ví dụ:

> Trong mọi tập S có cost(S) ≤ 9, hãy chọn tập có **tổng giá trị lớn nhất**.

Ký hiệu: **max {value(S) | S ∈ F}**; nếu yêu cầu cả phương án, ta trả thêm một S đạt giá trị lớn nhất đó.

**Giá trị tối ưu là 12**. Cả {A, D} lẫn {B, C} đều đạt 12 với chi phí 9. Vì vậy một lời giải tối ưu có thể là {A, D}; nếu đặc tả yêu cầu liệt kê **mọi** phương án tối ưu, cần trả cả hai.

Ở phiên bản tối ưu hóa này, **T không phải điều kiện đầu vào bắt buộc**: thuật toán phải tìm giá trị tốt nhất dưới giới hạn B. Nếu bài toán có thêm ngưỡng T, ngưỡng ấy có thể dùng để hỏi “giá trị tối ưu có ít nhất bằng T không?”, chuyển thành một câu hỏi quyết định.

### “Tốt nhất” phải được định nghĩa rõ

Nếu người dùng nói “chọn gói phù hợp nhất” nhưng không chỉ rõ tiêu chí, chưa thể thiết kế thuật toán đúng. Các mục tiêu khác nhau dẫn đến kết quả khác nhau:

| Cách phát biểu | Bài toán thực sự |
| --- | --- |
| “Tìm bộ đồ có tổng giá trị ít nhất 12, không vượt ngân sách” | Tìm kiếm một phương án đạt ngưỡng |
| “Tìm bộ đồ có giá trị cao nhất trong ngân sách” | Tối đa hóa giá trị |
| “Trong các bộ đạt giá trị ít nhất 12, chọn bộ ít tốn chi phí nhất” | Tối thiểu hóa chi phí với ràng buộc giá trị |
| “Trong các bộ có giá trị cao nhất, chọn bộ ít món nhất” | Tối ưu hóa có quy tắc phá hòa |

Từ “tối ưu” không có nghĩa chung chung là nhanh hoặc đẹp. Một thuật toán có thể trả ra **phương án khả thi tốt** nhưng chưa chứng minh được đó là **phương án tốt nhất**. Cần phân biệt **lời giải xấp xỉ/heuristic** với **lời giải tối ưu chính xác**.

## 6. So sánh bốn loại bài toán trên cùng dữ liệu

| Loại bài toán | Câu hỏi | Kiểu đầu ra | Kết quả với ví dụ |
| --- | --- | --- | --- |
| Quyết định | Có tập chi phí ≤ 9 và giá trị ≥ 12 không? | Boolean | Có |
| Tìm kiếm | Hãy đưa ra một tập như vậy | Một phương án hoặc không tồn tại | {A, D} |
| Đếm | Có bao nhiêu tập như vậy? | Số nguyên không âm | 2 |
| Tối ưu hóa | Giá trị lớn nhất với chi phí ≤ 9 là bao nhiêu và đạt bởi tập nào? | Giá trị tối ưu, có thể kèm phương án | 12, ví dụ {A, D} |

Sự khác biệt nằm ở **yêu cầu đầu ra**, không nhất thiết nằm ở dữ liệu. Cùng một bài toán mua sắm có thể là một trong bốn loại, tùy câu hỏi mà người dùng thực sự muốn trả lời.

### Mối quan hệ logic giữa các loại

Với tập Q đã định nghĩa:

- **Đếm → quyết định:** nếu biết chính xác |Q|, chỉ cần kiểm tra |Q| > 0 để biết có tồn tại phương án đạt ngưỡng.
- **Tìm kiếm → xác nhận Có:** một phương án được kiểm tra hợp lệ là bằng chứng cho “Có”; kết luận “Không” chỉ đáng tin nếu phương pháp tìm kiếm đầy đủ.
- **Tối ưu hóa → quyết định:** nếu biết giá trị tối ưu V*, bài toán quyết định với ngưỡng T có đáp án Có đúng khi V* ≥ T, giả sử tập F không rỗng.
- **Quyết định ↔ tìm kiếm:** ở một số họ bài toán, có thể dùng nhiều lần một thủ tục quyết định trên những đầu vào bị ràng buộc thêm để dựng một lời giải; điều này cần cấu trúc phù hợp và phải được chứng minh, không thể áp dụng máy móc cho mọi bài toán.
- **Biết có nghiệm không cho biết số nghiệm hoặc nghiệm tốt nhất.** Ví dụ chỉ một lời giải bất kỳ chưa đủ xác định con số |Q| hay V*.

Đây là các **mối quan hệ về thông tin hoặc cách xây dựng thuật toán**, không có nghĩa chi phí tính toán của bốn loại luôn bằng nhau.

## 7. Từ đặc tả đến thuật toán duyệt toàn bộ

Một cách giải trực tiếp cho ví dụ nhỏ là **liệt kê toàn bộ tập con** của n hạng mục, xét tổng chi phí và tổng giá trị của từng tập. Mỗi phần tử được chọn hoặc không chọn, nên có 2ⁿ tập con.

### Giả mã dùng chung

~~~text
ĐẦU VÀO: danh sách n hạng mục, ngân sách B, ngưỡng T
YÊU CẦU: B ≥ 0; chi phí và giá trị là số nguyên không âm

SỐ_LƯỢNG_ĐẠT_NGƯỠNG ← 0
PHƯƠNG_ÁN_ĐẦU_TIÊN ← không có
GIÁ_TRỊ_TỐT_NHẤT ← -1
PHƯƠNG_ÁN_TỐT_NHẤT ← không có

VỚI MỖI tập con S của các hạng mục:
    NẾU cost(S) > B:
        BỎ QUA tập con S

    NẾU value(S) ≥ T:
        SỐ_LƯỢNG_ĐẠT_NGƯỠNG ← SỐ_LƯỢNG_ĐẠT_NGƯỠNG + 1
        NẾU PHƯƠNG_ÁN_ĐẦU_TIÊN chưa có:
            PHƯƠNG_ÁN_ĐẦU_TIÊN ← S

    NẾU value(S) > GIÁ_TRỊ_TỐT_NHẤT:
        GIÁ_TRỊ_TỐT_NHẤT ← value(S)
        PHƯƠNG_ÁN_TỐT_NHẤT ← S

QUYẾT_ĐỊNH ← (SỐ_LƯỢNG_ĐẠT_NGƯỠNG > 0)
TÌM_KIẾM ← PHƯƠNG_ÁN_ĐẦU_TIÊN
ĐẾM ← SỐ_LƯỢNG_ĐẠT_NGƯỠNG
TỐI_ƯU ← (GIÁ_TRỊ_TỐT_NHẤT, PHƯƠNG_ÁN_TỐT_NHẤT)
~~~

Chương trình tổng hợp trên tính cả bốn kết quả trong **một lượt duyệt**, nhằm cho thấy sự liên hệ giữa chúng. Nếu chỉ cần quyết định hoặc tìm kiếm, có thể dừng sớm sau phương án đầu tiên đạt ngưỡng. Nếu cần **đếm chính xác** hoặc **tối ưu hóa chính xác bằng duyệt toàn bộ**, phải tiếp tục xét những phương án có thể ảnh hưởng kết quả.

### Sơ đồ giải quyết một phương án

~~~mermaid
flowchart TD
    A["Sinh tập con S"] --> B["Tính cost(S), value(S)"]
    B --> C{"cost(S) ≤ B?"}
    C -- "Không" --> D["Bỏ qua S"]
    C -- "Có" --> E{"value(S) ≥ T?"}
    E -- "Có" --> F["Tăng bộ đếm; lưu nghiệm đầu tiên nếu cần"]
    E -- "Không" --> G["Không tăng bộ đếm"]
    F --> H{"value(S) tốt hơn giá trị cao nhất hiện có?"}
    G --> H
    H -- "Có" --> I["Cập nhật phương án tốt nhất"]
    H -- "Không" --> J["Giữ phương án tốt nhất"]
    I --> K["Xét tập con tiếp theo"]
    J --> K
    D --> K
~~~

Lưu ý sơ đồ cho phép cập nhật tối ưu đối với **mọi** phương án có chi phí ≤ B, kể cả khi chưa đạt T. Đây là yêu cầu của bài toán tối ưu hóa theo ngân sách, không phải chỉ tối ưu trong các phương án đạt ngưỡng.

## 8. Ví dụ chương trình Python có thể đọc và chạy độc lập

Đoạn mã dưới đây dùng danh sách và các tổ hợp để sinh từng tập con đúng một lần. Nó tính cả bốn đầu ra nhằm thuận tiện quan sát sự khác nhau. Với dữ liệu nhỏ, cách làm này dễ kiểm tra bằng tay.

~~~python
from itertools import combinations


items = [
    {"id": "A", "cost": 3, "value": 4},
    {"id": "B", "cost": 4, "value": 5},
    {"id": "C", "cost": 5, "value": 7},
    {"id": "D", "cost": 6, "value": 8},
]

budget = 9
threshold = 12

# Các nghiệm đạt ngưỡng; giữ lại để minh họa.
qualifying = []

# Tập rỗng hợp lệ khi ngân sách không âm.
best_value = -1
best_subset = []

for size in range(len(items) + 1):
    for subset in combinations(items, size):
        cost = sum(item["cost"] for item in subset)
        value = sum(item["value"] for item in subset)

        if cost > budget:
            continue

        ids = [item["id"] for item in subset]

        if value >= threshold:
            qualifying.append(ids)

        if value > best_value:
            best_value = value
            best_subset = ids

decision = len(qualifying) > 0
search_result = qualifying[0] if qualifying else None
count_result = len(qualifying)

print("Quyết định:", decision)       # True
print("Tìm kiếm:", search_result)    # ['A', 'D']
print("Đếm:", count_result)          # 2
print("Tối ưu:", best_value, best_subset)  # 12 ['A', 'D']
~~~

**Vì sao có kết quả này?** Hàm combinations tạo các tập theo kích thước từ 0 đến n và theo thứ tự hạng mục đã khai báo. Trong các tập đạt ngưỡng, {A, D} xuất hiện trước {B, C}, nên được lưu làm kết quả tìm kiếm đầu tiên. Khi tối ưu, chương trình chỉ cập nhật nếu tìm thấy giá trị **lớn hơn** (dấu >); do vậy nó cũng giữ {A, D} khi gặp {B, C} có cùng giá trị 12.

Khi ứng dụng thật cần trả nhiều phương án đồng hạng hoặc có quy tắc phá hòa (ít chi phí hơn, ít món hơn, thứ tự mã...), phải **đưa quy tắc ấy vào đặc tả và cách so sánh**. Không nên vô tình phụ thuộc vào thứ tự sinh phương án của thư viện.

**Lưu ý về dữ liệu đầu vào:** ví dụ giả định mã hạng mục là duy nhất, số liệu hợp lệ, ngân sách không âm. Chương trình dịch vụ cần kiểm tra các giả định đó ở ranh giới nhận dữ liệu. Với một số ngôn ngữ, phép cộng số nguyên và bộ đếm lớn còn có thể tràn kiểu dữ liệu; Python hỗ trợ số nguyên độ chính xác tùy ý nên không gặp kiểu tràn số nguyên cố định thông thường.

## 9. Vì sao thuật toán đúng và khi nào nó kết thúc?

### 9.1. Tính dừng

Với n hạng mục hữu hạn, thuật toán sinh đúng 2ⁿ tập con. Mỗi tập con được xử lý bằng một số hữu hạn phép tính tổng và phép so sánh; không có bước nào sinh thêm hạng mục mới. Vì vậy thuật toán kết thúc.

### 9.2. Tính đúng của từng đầu ra

- **Quyết định:** kết quả là Có nếu và chỉ nếu bộ đếm lớn hơn 0. Bộ đếm chỉ tăng khi một tập con thỏa cả ràng buộc ngân sách lẫn ngưỡng, và mọi tập con đều được xét, nên kết luận không bỏ sót.
- **Tìm kiếm:** phương án lưu lại được kiểm tra hợp lệ trước khi thêm vào qualifying. Nếu không có phương án nào, danh sách rỗng và kết quả tìm kiếm là None; sự vắng mặt này đáng tin vì đã xét mọi tập con.
- **Đếm:** mỗi tập con xuất hiện đúng một lần, được tính đúng một lần khi thỏa điều kiện; do đó số đếm bằng số tập con phân biệt đạt ngưỡng.
- **Tối ưu hóa:** best_value chỉ thay đổi theo phương án có chi phí ≤ B và giá trị lớn hơn giá trị tốt nhất đã thấy. Sau khi xét mọi tập con, không còn phương án hợp lệ nào có giá trị lớn hơn best_value; best_subset đạt đúng giá trị đó.

Một **bất biến** hữu ích của vòng lặp: sau khi xử lý k tập con đầu tiên, bộ đếm bằng số tập đạt ngưỡng trong k tập đó; best_value bằng giá trị lớn nhất của những tập hợp lệ đã thấy, hoặc -1 nếu chưa thấy tập hợp lệ. Bất biến đúng lúc khởi tạo; mỗi vòng lặp giữ nó đúng; khi k = 2ⁿ, ta thu được các kết luận trên.

Tập rỗng có chi phí 0 và giá trị 0, nên khi B ≥ 0 luôn có **ít nhất một phương án hợp lệ** cho bài toán tối ưu hóa trong mô hình này. Nếu thay đổi mô hình thành “bắt buộc phải chọn ít nhất một món”, cần xử lý thêm trường hợp không tồn tại phương án hợp lệ.

### 9.3. Kiểm chứng thuật toán khác kiểm chứng đặc tả

Đoạn mã có thể đúng với mô hình nhưng vẫn giải **sai nhu cầu thực tế** nếu người dùng muốn “phải có thiết bị C”, “mỗi loại chọn được nhiều chiếc”, “giá trị không cộng tuyến tính” hoặc “ngân sách tính bằng một đơn vị khác”. Những điều này phải được làm rõ ở bước đặc tả, trước khi chỉnh thuật toán.

## 10. Kiểm thử bốn loại kết quả

Một bộ kiểm thử tốt gồm ví dụ chuẩn, trường hợp biên, trường hợp không có nghiệm đạt ngưỡng và các quy tắc đặc biệt của đầu ra.

| Tình huống | Quyết định | Tìm kiếm | Đếm | Tối ưu hóa |
| --- | --- | --- | --- | --- |
| Dữ liệu mẫu, B = 9, T = 12 | Có | {A, D} hoặc {B, C} | 2 | Giá trị 12 |
| Dữ liệu mẫu, B = 9, T = 13 | Không | Không tồn tại | 0 | Vẫn là giá trị 12 |
| Dữ liệu mẫu, B = 0, T = 1 | Không | Không tồn tại | 0 | Giá trị 0, tập rỗng |
| Dữ liệu mẫu, B = 0, T = 0 | Có | Tập rỗng | 1 | Giá trị 0, tập rỗng |
| Không có hạng mục, B = 9, T = 1 | Không | Không tồn tại | 0 | Giá trị 0, tập rỗng |
| Chỉ A, B = 3, T = 4 | Có | {A} | 1 | Giá trị 4 |

Ở hàng B = 0, T = 0, tập rỗng được tính là một phương án vì ví dụ **cho phép không chọn món nào**. Đây là trường hợp biên dễ bị bỏ quên nếu người lập trình cho rằng “không chọn gì” đồng nghĩa “không có lời giải”.

Có thể chuyển các mong đợi thành kiểm thử, ví dụ với chương trình ở phần 8:

~~~python
assert decision is True
assert search_result in (["A", "D"], ["B", "C"])
assert count_result == 2
assert best_value == 12
assert best_subset in (["A", "D"], ["B", "C"])
~~~

Đây là các phép kiểm thử **được trình bày để thực hành**; việc có mã trong tài liệu không đồng nghĩa chúng đã được chạy trong một môi trường dự án. Khi triển khai, cần kiểm tra thêm đầu vào thiếu trường, số âm hoặc sai kiểu, mã trùng, đơn vị đo không nhất quán và quy tắc phá hòa nếu có.

### Những thuộc tính có thể kiểm tra

Ngoài so sánh với một ví dụ cố định, có thể dùng các tính chất tổng quát để phát hiện lỗi:

1. **Đếm và quyết định nhất quán:** quyết định là Có khi và chỉ khi số đếm lớn hơn 0.
2. **Tìm kiếm hợp lệ:** nếu trả một tập S thì cost(S) ≤ B và value(S) ≥ T.
3. **Tối ưu hóa chặn trên mọi lời giải hợp lệ:** value(S) ≤ V* với mọi S trong F.
4. **Tăng ngưỡng không thể tăng số nghiệm:** giữ nguyên dữ liệu và B, nếu T tăng thì số tập đạt ngưỡng không tăng.
5. **Tăng ngân sách không thể làm giá trị tối ưu giảm:** giữ nguyên dữ liệu, nếu B tăng thì tập phương án hợp lệ chỉ mở rộng.

Các tính chất trên giúp xây dựng kiểm thử theo thuộc tính. Riêng tính chất thứ ba khó chứng minh chỉ từ vài ví dụ; nó cần một thuật toán tối ưu đúng, cận trên có chứng minh hoặc một cách kiểm tra đầy đủ.

## 11. Độ phức tạp: vì sao loại đầu ra ảnh hưởng chi phí?

Giả sử có n hạng mục, cần xét tất cả 2ⁿ tập con. Cách hiện thực bằng combinations và sum tính lại chi phí/giá trị từng tập, tốn tối đa O(n) công việc cho một tập. Vì thế:

- **Thời gian xấu nhất:** O(n × 2ⁿ).
- **Bộ nhớ của chương trình minh họa:** ngoài các hạng mục, có thể lưu tới O(n × 2ⁿ) thông tin mã hạng mục trong qualifying nếu rất nhiều tập đạt ngưỡng; bản thân một tập con đang xét có nhiều nhất n phần tử.
- **Nếu chỉ cần đếm:** có thể dùng một biến đếm và không giữ toàn bộ qualifying, tiết kiệm bộ nhớ.
- **Nếu chỉ cần quyết định hoặc tìm một:** có thể trả về sớm khi gặp lời giải, nhưng trường hợp xấu nhất vẫn có thể phải xem hết 2ⁿ tập con.

| Số hạng mục n | Số tập con 2ⁿ |
| ---: | ---: |
| 4 | 16 |
| 10 | 1.024 |
| 20 | 1.048.576 |
| 30 | 1.073.741.824 |

Đây là lý do duyệt toàn bộ phù hợp để giảng giải, làm mốc kiểm thử hoặc xử lý bộ dữ liệu rất nhỏ; với n lớn, cần nghiên cứu thêm cấu trúc của bài toán.

### 11.1. Lập trình động cho biến thể tối ưu hóa 0/1

Nếu chi phí là **số nguyên không âm** và ngân sách B đủ nhỏ, bài toán tối đa hóa giá trị trong ngân sách có thể dùng **lập trình động**. Đặt dp[b] là giá trị tối đa có thể đạt với ngân sách không vượt b khi đã xử lý những món trước đó. Khi xét một món có chi phí c và giá trị v, ta cập nhật từ b = B giảm dần về c:

~~~text
dp[0..B] ← toàn số 0

VỚI MỖI món (chi phí c, giá trị v):
    VỚI b TỪ B GIẢM DẦN ĐẾN c:
        dp[b] ← max(dp[b], dp[b - c] + v)

GIÁ_TRỊ_TỐI_ƯU ← dp[B]
~~~

Đi ngược chiều ngân sách giúp không dùng cùng một món nhiều lần trong một lượt cập nhật. Thời gian là **O(nB)** và bộ nhớ **O(B)** nếu chỉ cần giá trị tối ưu; muốn dựng lại danh sách món đã chọn cần lưu thêm thông tin hoặc dùng kỹ thuật truy vết phù hợp.

**Lưu ý quan trọng:** O(nB) là **giả đa thức (pseudo-polynomial)**: B là một giá trị số, còn độ dài biểu diễn B bằng nhị phân chỉ tăng theo log₂B. Vì thế O(nB) không bảo đảm thời gian đa thức theo kích thước đầu vào khi B rất lớn. Lập trình động cũng không tự động trả số lượng phương án đạt ngưỡng; muốn **đếm chính xác** phải thiết kế trạng thái và phép cộng số cách tương ứng.

### 11.2. Vì sao không thể chỉ nhìn loại câu hỏi để đoán độ khó?

Quyết định, tìm kiếm, đếm và tối ưu hóa **không mặc nhiên có** độ phức tạp cố định. Độ khó còn phụ thuộc cấu trúc dữ liệu, ràng buộc và cách biểu diễn đầu vào. Ví dụ:

- Trên một danh sách **đã sắp xếp**, quyết định một số có xuất hiện hay không và tìm vị trí của nó đều có thể dùng tìm kiếm nhị phân với O(log n) phép so sánh.
- Trong một đồ thị **không trọng số**, có thể tìm đường đi ngắn nhất giữa hai đỉnh bằng tìm kiếm theo chiều rộng trong O(V + E), với V đỉnh và E cạnh.
- Với các bài toán tổ hợp có nhiều lựa chọn phụ thuộc lẫn nhau, việc tìm hay đếm chính xác có thể tăng rất nhanh theo kích thước đầu vào.

Một lời giải tìm kiếm có thể được **kiểm tra nhanh** không đồng nghĩa có thể **tìm được nhanh**. Tương tự, kiểm tra một phương án hợp lệ chưa chứng minh nó là phương án tối ưu: phải loại trừ khả năng tồn tại phương án tốt hơn.

## 12. Cùng bốn loại câu hỏi ở đồ thị, mạng và cơ sở dữ liệu

### 12.1. Mạng máy tính và đường đi

Xem mạng như **đồ thị**: các máy chủ là đỉnh, các kết nối là cạnh. Giả sử cần di chuyển từ máy chủ S đến máy chủ T:

| Loại | Câu hỏi |
| --- | --- |
| Quyết định | Có đường đi từ S đến T không? |
| Tìm kiếm | Hãy đưa ra một đường đi cụ thể từ S đến T |
| Đếm | Có bao nhiêu **đường đi đơn** (không lặp đỉnh) từ S đến T? |
| Tối ưu hóa | Đường đi nào có tổng độ trễ nhỏ nhất? |

Ở bài toán đếm, điều kiện “đường đi đơn” rất quan trọng: nếu cho phép đi vòng lại và đồ thị có chu trình, số **lộ trình đi bộ (walk)** có thể là vô hạn. Chọn cách định nghĩa đối tượng cần đếm là một phần không thể thiếu của đặc tả.

Với đường đi ngắn nhất, cần quy định trọng số: độ trễ, số chặng hay chi phí? Thuật toán phù hợp tùy loại trọng số và giới hạn dữ liệu. Một đường đi có ít cạnh nhất chưa chắc có tổng độ trễ nhỏ nhất nếu độ trễ trên các cạnh khác nhau.

### 12.2. Truy vấn trong cơ sở dữ liệu

Giả sử có bảng orders, mỗi đơn hàng có id, customer_id và total, và ta quan tâm đến đơn hàng của một khách với giá trị từ 1.000.000 đồng trở lên.

~~~sql
-- Quyết định: có bản ghi thỏa điều kiện không?
SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE customer_id = 42 AND total >= 1000000
);

-- Tìm kiếm: đưa ra một bản ghi cụ thể.
SELECT id, total
FROM orders
WHERE customer_id = 42 AND total >= 1000000
ORDER BY id
LIMIT 1;

-- Đếm: số bản ghi thỏa điều kiện.
SELECT COUNT(*)
FROM orders
WHERE customer_id = 42 AND total >= 1000000;

-- Tối ưu hóa giá trị: tổng tiền lớn nhất của đơn thỏa điều kiện.
SELECT MAX(total)
FROM orders
WHERE customer_id = 42 AND total >= 1000000;
~~~

Các ví dụ minh họa SQL theo cú pháp phổ biến có hỗ trợ EXISTS và LIMIT; kiểu dữ liệu Boolean/hiển thị kết quả phụ thuộc hệ quản trị. **MAX(total)** chỉ trả về giá trị lớn nhất, không tự xác định đầy đủ bản ghi khi có nhiều đơn đồng hạng. Khi cần một đơn có total lớn nhất, có thể dùng **ORDER BY total DESC, id ASC LIMIT 1** để xác định cách phá hòa.

Ở hệ thống thật, thiết kế **chỉ mục** (index), phân bố dữ liệu, kích thước bảng, giao dịch và mạng có thể ảnh hưởng thời gian truy vấn. Đừng đồng nhất số dòng SQL ít hơn với thuật toán chắc chắn nhanh hơn. Công cụ tối ưu truy vấn của cơ sở dữ liệu có thể chọn cách thực thi khác nhau.

### 12.3. Bài toán thực tế cần ràng buộc rõ

Một hệ thống phân ca nhân viên có thể hỏi:

- Có lịch làm không vi phạm thời gian nghỉ tối thiểu không? (Quyết định)
- Hãy xuất một lịch hợp lệ để quản lý duyệt. (Tìm kiếm)
- Có bao nhiêu lịch hợp lệ cho tuần này? (Đếm)
- Lịch hợp lệ nào tối thiểu hóa chi phí hoặc cân bằng tải tốt nhất? (Tối ưu hóa)

Nếu “công bằng” chưa có thước đo, bài toán tối ưu hóa chưa được đặc tả đủ. Người thiết kế phải làm rõ mục tiêu, dữ liệu và ưu tiên trước khi mã hóa các quy tắc.

## 13. Các lỗi thường gặp khi nhận diện và đặc tả bài toán

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ hỏi “tìm câu trả lời” | Không biết cần Boolean, một nghiệm, số nghiệm hay nghiệm tối ưu | Ghi rõ **kiểu đầu ra** |
| Nhầm “có một nghiệm” với “có bao nhiêu nghiệm” | Dừng sớm và đếm thiếu | Tách quyết định khỏi đếm chính xác |
| Đếm thứ tự khi thứ tự không có nghĩa | Cùng một tập bị đếm nhiều lần | Định nghĩa hai phương án khi nào là khác nhau |
| Đếm cả phương án không hợp lệ | Kết quả đếm sai | Áp dụng mọi ràng buộc trước khi tính |
| Chọn phương án đầu tiên rồi gọi là tối ưu | Không có bằng chứng không thể tốt hơn | Chứng minh tối ưu hoặc ghi rõ đó là phương án khả thi |
| Bỏ qua hòa điểm tối ưu | Hai lần chạy có thể trả hai phương án khác nhau | Quy định rõ mọi nghiệm tối ưu hay quy tắc phá hòa |
| Không nói rõ tập rỗng có hợp lệ không | Sai trường hợp ngân sách bằng 0 | Ghi quy ước ngay trong đặc tả |
| Cho rằng thời gian chạy chỉ phụ thuộc kiểu câu hỏi | Chọn phương pháp không phù hợp dữ liệu lớn | Phân tích kích thước đầu vào và cấu trúc bài toán |
| Nhầm giá trị mục tiêu với đối tượng tối ưu | Trả số 12 trong khi người dùng cần danh sách món | Ghi cả giá trị và phương án khi yêu cầu |

## 14. Bài tập vận dụng

### Bài 1 — Nhận diện loại bài toán

Hãy phân loại các yêu cầu sau:

1. “Có ít nhất một tuyến xe buýt từ điểm A đến B không?”
2. “Cho tôi một tuyến xe buýt có thể đi từ A đến B.”
3. “Có bao nhiêu tuyến không đi qua trạm cấm?”
4. “Tuyến nào mất ít thời gian dự kiến nhất?”

Sau đó tự xác định đầu ra tương ứng là Boolean, một đối tượng, số nguyên hay giá trị/phương án tối ưu.

### Bài 2 — Thay đổi ngưỡng

Giữ nguyên bốn món và B = 9. Thay T bằng 13. Hãy nêu kết quả của cả bốn loại bài toán và giải thích **vì sao bài toán tối ưu hóa không đổi kết quả** khi ngưỡng T chỉ được dùng cho câu hỏi đạt ngưỡng.

### Bài 3 — Phương án không tính thứ tự

Với ba món X, Y, Z, hãy liệt kê đủ 2³ tập con, kể cả tập rỗng. Giải thích vì sao {X, Y} và {Y, X} không được đếm hai lần trong ví dụ chọn món.

### Bài 4 — Kiểm chứng tính tối ưu

Giả sử một chương trình đưa ra phương án có giá trị 11 dưới ngân sách 9. Chỉ kiểm tra chi phí và giá trị của phương án ấy có đủ để khẳng định “tối ưu” không? Hãy dùng bộ dữ liệu mẫu chứng minh hoặc bác bỏ.

*Gợi ý:* Có phương án {A, D} đạt giá trị 12 trong cùng ngân sách.

### Bài 5 — Phân tích thuật toán

Một thuật toán chỉ cần trả lời “Có/Không” đã tìm thấy phương án đạt ngưỡng ngay sau tập con thứ ba. Nó có thể dừng không? Nếu cần đếm chính xác, liệu nó có được dừng không? Giải thích sự khác nhau giữa **thời gian tốt nhất của một lần chạy** và **độ phức tạp trường hợp xấu nhất**.

### Bài 6 — Tối ưu có hai mục tiêu

Nếu ban tổ chức muốn **tối đa hóa giá trị**, rồi trong những phương án có giá trị cao nhất chọn phương án **ít hạng mục nhất**, hãy viết quy tắc so sánh hai phương án. Thử quy tắc ấy trên dữ liệu mẫu; sau đó đề xuất cách xử lý nếu cả giá trị và số món vẫn bằng nhau.

### Bài 7 — Viết đặc tả cho hệ thống thật

Một ứng dụng học tập muốn gợi ý lộ trình gồm nhiều bài học, có giới hạn tổng thời gian học. Hãy thiết kế một câu hỏi quyết định, một câu hỏi tìm kiếm, một câu hỏi đếm và một câu hỏi tối ưu hóa. Với mỗi câu hỏi, ghi rõ: đầu vào, thế nào là lộ trình hợp lệ, đầu ra và trường hợp không có lời giải.

## Ghi nhớ

- **Quyết định** trả lời *có/không*; **tìm kiếm** trả một lời giải; **đếm** trả số lời giải phân biệt; **tối ưu hóa** trả giá trị tốt nhất và có thể kèm phương án đạt giá trị đó.
- Bốn câu hỏi có thể dùng **cùng bộ dữ liệu và ràng buộc**, nhưng cần **đặc tả đầu ra và tiêu chí kiểm chứng khác nhau**.
- “Một lời giải hợp lệ” chưa đồng nghĩa “lời giải tối ưu”; một chứng cứ cho “Có” chưa đủ chứng minh “Không” hoặc tính chính xác của số đếm.
- Phải thống nhất phương án nào được coi là khác nhau, thứ tự có ý nghĩa hay không, tập rỗng có hợp lệ không và phải làm gì khi có nhiều nghiệm tối ưu.
- Duyệt mọi tập con cho lời giải dễ hiểu và chính xác trên dữ liệu nhỏ, nhưng chi phí có thể tăng theo 2ⁿ; cấu trúc dữ liệu, lập trình động và thuật toán chuyên biệt có thể cải thiện hiệu năng khi bài toán có tính chất phù hợp.
- Trong ứng dụng thực tế, mô hình dữ liệu, thuật toán, hệ điều hành, mạng và cơ sở dữ liệu cùng ảnh hưởng đến chất lượng kết quả và thời gian phản hồi.

**Câu hỏi tự kiểm tra:** Nếu người dùng nói “hãy tìm cách chọn các hạng mục tốt nhất trong ngân sách”, bạn cần hỏi rõ điều gì để biết đây là bài toán tìm kiếm hay tối ưu hóa, và bằng chứng nào cho thấy kết quả đạt đúng mục tiêu họ cần?
