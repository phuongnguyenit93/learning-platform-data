# Kiểm tra cách chấm điểm câu hỏi đảo chiều trên bộ phản hồi khảo sát

> **Chương:** Dự án thực hành  
> **Module:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu dự án:** kiểm tra và triển khai đúng cách chấm điểm các câu hỏi đảo chiều (reverse-coded items) trong thang đo khảo sát; xác định chiều của từng câu hỏi từ codebook; áp dụng công thức phù hợp với thang điểm; xử lý giá trị ngoài phạm vi và câu trả lời thiếu; tạo điểm tổng hợp ở cấp người trả lời; so sánh kết quả đúng với cách tính sai; viết kiểm tra tự động và trình bày giới hạn của điểm số.

## 1. Bối cảnh và câu hỏi kinh doanh

Một nhóm sản phẩm gửi khảo sát trải nghiệm sau khi khách hàng sử dụng ứng dụng. Bảng hỏi có năm phát biểu cùng đo một khái niệm tổng quát là **mức độ thuận tiện khi sử dụng ứng dụng**:

- Ba câu được viết theo chiều tích cực: đồng ý hơn nghĩa là trải nghiệm thuận tiện hơn.
- Hai câu được viết theo chiều tiêu cực: đồng ý hơn nghĩa là trải nghiệm kém thuận tiện hơn.

Nhóm phân tích lấy trung bình trực tiếp cả năm câu. Vì các câu tiêu cực có chiều ngược lại, điểm của chúng kéo trung bình theo hướng ngược với ba câu tích cực. Một người có trải nghiệm rất tốt có thể bị chấm thấp chỉ vì đồng ý với một phát biểu tiêu cực, hoặc ngược lại.

**Câu hỏi dự án:** làm thế nào kiểm tra và tính lại điểm thang đo để điểm cao luôn biểu thị trải nghiệm thuận tiện hơn, đồng thời giữ được khả năng truy vết từng câu trả lời và phát hiện dữ liệu không hợp lệ?

Kết quả dự án là một bộ dữ liệu đã chấm điểm ở cấp người trả lời, các kiểm tra chất lượng, bảng đối chiếu trước/sau và khuyến nghị về việc có thể dùng điểm tổng hợp trong báo cáo hay cần điều tra thêm.

## 2. Xác định metric contract trước khi xử lý

Không bắt đầu bằng cách thay số trong công thức. Trước hết cần xác định chính xác thang đo và quy tắc nghiệp vụ.

| Thành phần | Quy ước của dự án |
|:--|:--|
| Đối tượng | Một người trả lời khảo sát. |
| Khóa | `respondent_id`; nếu khảo sát nhiều đợt thì dùng khóa ghép `respondent_id + wave_id`. |
| Khái niệm đo | Mức độ thuận tiện khi sử dụng ứng dụng. |
| Thang trả lời | Likert 5 mức, từ 1 đến 5. |
| Nhãn đầu mút | 1 = Hoàn toàn không đồng ý; 5 = Hoàn toàn đồng ý. |
| Câu tích cực | Q1, Q3, Q5. |
| Câu đảo chiều | Q2, Q4. |
| Chiều điểm chuẩn | Điểm cao hơn luôn biểu thị thuận tiện hơn. |
| Điểm tổng hợp | Trung bình các item hợp lệ sau khi chuẩn hóa cùng chiều. |
| Điều kiện tính điểm | Có ít nhất 4 trong 5 item hợp lệ. |
| Dữ liệu ngoài phạm vi | Đánh dấu là invalid, không tự ép về 1 hoặc 5. |
| Dữ liệu thiếu | Giữ missing; không tự điền bằng trung bình toàn mẫu. |
| Đơn vị kết quả | Một điểm/người trả lời, trong khoảng 1–5. |

Quy tắc tối thiểu 4/5 là **giả định minh họa của dự án**. Trong nghiên cứu thật, nhóm sở hữu thang đo phải phê duyệt ngưỡng này trước khi xem kết quả. Một thang đo chuẩn có thể có quy tắc xử lý missing riêng.

## 3. Đọc nội dung câu hỏi và xác định item đảo chiều

### 3.1. Codebook của bảng hỏi

| Mã | Phát biểu minh họa | Chiều nguyên bản | Ý nghĩa khi đồng ý |
|:--|:--|:--|:--|
| Q1 | Tôi có thể hoàn thành công việc trong ứng dụng một cách dễ dàng. | Tích cực | Thuận tiện hơn |
| Q2 | Tôi thường cảm thấy bối rối khi sử dụng ứng dụng. | Tiêu cực | Kém thuận tiện hơn |
| Q3 | Ứng dụng giúp tôi hoàn thành công việc hiệu quả. | Tích cực | Thuận tiện hơn |
| Q4 | Tôi thấy khó học cách sử dụng các chức năng của ứng dụng. | Tiêu cực | Kém thuận tiện hơn |
| Q5 | Nhìn chung, tôi hài lòng với trải nghiệm sử dụng ứng dụng. | Tích cực | Thuận tiện hơn |

Q2 và Q4 là item đảo chiều **đối với khái niệm thuận tiện**. Nếu người trả lời chọn 5 ở Q2, điều đó không có nghĩa họ đánh giá thuận tiện cao; họ đang đồng ý rằng mình thường bối rối.

### 3.2. Xác định chiều từ codebook, không suy đoán từ dữ liệu

Trước khi chấm điểm, hãy kiểm tra:

1. Câu hỏi nguyên văn và bản dịch đã được duyệt;
2. Khái niệm/thang đo mà item thuộc về;
3. Chiều tích cực hay tiêu cực theo khái niệm đó;
4. Mã hóa lựa chọn trả lời, bao gồm nhãn và giá trị số;
5. Phiên bản bảng hỏi được dùng trong từng đợt khảo sát.

Không quyết định đảo chiều chỉ vì tương quan item-total âm hoặc vì một item có phân phối khác các câu còn lại. Tương quan bất thường là tín hiệu để xem lại wording, dịch thuật, dữ liệu hoặc cấu trúc thang đo; nó không thay thế codebook.

### 3.3. Đảo chiều không phải đảo thứ tự dòng dữ liệu

Reverse scoring chỉ biến đổi **giá trị phản hồi của item có chiều ngược** để các item cùng hướng diễn giải. Không đảo thứ tự respondent, không đổi ID, không thay câu trả lời gốc và không đảo tất cả item.

Giữ riêng:

- Cột raw: giá trị nhận được từ nguồn;
- Cột validated: giá trị đã kiểm tra phạm vi;
- Cột scored: giá trị đã đưa về cùng chiều;
- Điểm tổng hợp: được tính từ các cột scored theo contract.

Việc giữ các lớp dữ liệu riêng giúp reviewer truy ngược điểm của một người về câu trả lời ban đầu.

## 4. Công thức chấm điểm đảo chiều

### 4.1. Công thức tổng quát

Với thang điểm có giá trị nhỏ nhất là \(L\), lớn nhất là \(U\), giá trị sau khi đảo chiều là:

\[
x_{\text{reverse}} = L + U - x.
\]

Phép biến đổi đổi hai đầu thang điểm và giữ nguyên điểm giữa. Nếu thang đo hợp lệ gồm các giá trị liên tiếp và đối xứng, công thức này đưa các item tiêu cực về cùng chiều với item tích cực.

### 4.2. Ví dụ với thang Likert 1–5

Với \(L=1\), \(U=5\):

\[
x_{\text{reverse}} = 1+5-x = 6-x.
\]

| Giá trị gốc | Giá trị đảo chiều |
|--:|--:|
| 1 | 5 |
| 2 | 4 |
| 3 | 3 |
| 4 | 2 |
| 5 | 1 |

Điểm 1 và 5 đổi chỗ; 2 và 4 đổi chỗ; 3 giữ nguyên.

### 4.3. Không dùng cố định 6 − x cho mọi thang đo

| Thang đo | Công thức |
|:--|:--|
| 1–5 | \(6-x\) |
| 0–4 | \(4-x\) |
| 1–7 | \(8-x\) |
| 0–10 | \(10-x\) |

Luôn lấy giới hạn \(L\) và \(U\) từ codebook. Nếu thang có mã đặc biệt như 8 = “Không áp dụng”, 9 = “Không biết”, các mã đó không phải điểm số và không được đưa vào công thức.

### 4.4. Ví dụ tính điểm cho một người trả lời

Giả sử R01 trả lời:

| Item | Câu trả lời gốc | Có đảo chiều? | Điểm dùng để tính |
|:--|--:|:--:|--:|
| Q1 | 4 | Không | 4 |
| Q2 | 2 | Có | \(6-2=4\) |
| Q3 | 5 | Không | 5 |
| Q4 | 1 | Có | \(6-1=5\) |
| Q5 | 4 | Không | 4 |

Điểm tổng hợp:

\[
\text{Score}_{R01} = \frac{4+4+5+5+4}{5}=4.4.
\]

Nếu lấy trung bình các giá trị raw mà không đảo Q2 và Q4, kết quả là:

\[
\frac{4+2+5+1+4}{5}=3.2.
\]

Hai kết quả chênh lệch 1.2 điểm trên thang 1–5. Sự khác biệt đến từ cách mã hóa chiều câu hỏi, không phải từ thay đổi câu trả lời.

### 4.5. Điểm đảo chiều không làm thay đổi dữ liệu gốc

Không ghi đè Q2=2 thành Q2=4 trong bảng raw. Hãy tạo `Q2_scored=4` và giữ `Q2_raw=2`. Khi cần kiểm toán, có thể trả lời được:

- Người trả lời đã chọn gì?
- Item có được xác định là reverse-keyed không?
- Công thức nào đã được áp dụng?
- Phiên bản codebook nào được dùng?

## 5. Dữ liệu thực hành và baseline

### 5.1. Bộ phản hồi tổng hợp

Bộ dữ liệu có 10 người trả lời. Q1, Q3, Q5 là item tích cực; Q2, Q4 là item đảo chiều. Ô trống là missing. Giá trị 6 ở Q3 của R10 nằm ngoài phạm vi 1–5 và phải được gắn cờ.

| respondent_id | Q1 | Q2 | Q3 | Q4 | Q5 |
|:--|--:|--:|--:|--:|--:|
| R01 | 4 | 2 | 5 | 1 | 4 |
| R02 | 3 | 4 | 4 | 5 | 3 |
| R03 | 5 | 1 | 4 | 2 | 5 |
| R04 | 2 | 5 | 2 | 4 | 2 |
| R05 | 4 | 3 | 3 | 2 | 4 |
| R06 | 3 | 2 | 3 | 3 | 3 |
| R07 | 1 | 4 | 2 | 5 | 1 |
| R08 | 4 | 1 | 4 | 1 | 5 |
| R09 | 4 | 2 | 4 | — | 4 |
| R10 | 3 | 3 | 6 | 2 | 3 |

### 5.2. Quy tắc xử lý dữ liệu trong ví dụ

- R09 thiếu Q4, còn 4 item hợp lệ: được tính điểm theo giả định tối thiểu 4/5.
- R10 có Q3=6 ngoài phạm vi: chuyển riêng ô đó thành missing sau khi gắn cờ; còn 4 item hợp lệ nên được tính điểm theo cùng quy tắc.
- Không tự đổi Q3=6 thành 5; làm vậy sẽ che lỗi nhập liệu.
- Không loại R09 hoặc R10 khỏi toàn bộ phân tích nếu các item còn lại hợp lệ theo contract.
- Nếu respondent thiếu hơn một item, không tạo điểm tổng hợp trong dự án này; giữ record và lý do không đủ dữ liệu.

### 5.3. Điểm sau khi đảo chiều

| Respondent | Q1 | Q2 sau đảo | Q3 | Q4 sau đảo | Q5 | Số item hợp lệ | Điểm |
|:--|--:|--:|--:|--:|--:|--:|--:|
| R01 | 4 | 4 | 5 | 5 | 4 | 5 | **4.40** |
| R02 | 3 | 2 | 4 | 1 | 3 | 5 | **2.60** |
| R03 | 5 | 5 | 4 | 4 | 5 | 5 | **4.60** |
| R04 | 2 | 1 | 2 | 2 | 2 | 5 | **1.80** |
| R05 | 4 | 3 | 3 | 4 | 4 | 5 | **3.60** |
| R06 | 3 | 4 | 3 | 3 | 3 | 5 | **3.20** |
| R07 | 1 | 2 | 2 | 1 | 1 | 5 | **1.40** |
| R08 | 4 | 5 | 4 | 5 | 5 | 5 | **4.60** |
| R09 | 4 | 4 | 4 | — | 4 | 4 | **4.00** |
| R10 | 3 | 3 | — | 4 | 3 | 4 | **3.25** |

Điểm trung bình của 10 respondent-level scores trong fixture là **3.345**. Mỗi người được trọng số như nhau; R09 và R10 có điểm dựa trên bốn item hợp lệ.

### 5.4. Điều gì xảy ra nếu quên đảo chiều?

Với R02, điểm raw trung bình là:

\[
(3+4+4+5+3)/5=3.8.
\]

Sau đảo chiều:

\[
(3+2+4+1+3)/5=2.6.
\]

Nếu quên đảo Q2 và Q4, R02 có vẻ ở trên mức giữa của thang; sau khi đưa các item về cùng chiều, điểm giảm xuống 2.6. Đây là lý do cần kiểm tra chiều câu hỏi trước khi so sánh người trả lời hoặc phân khúc.

Với toàn bộ fixture, trung bình respondent-level khi không đảo chiều là **3.125**, so với **3.345** khi chấm đúng. Chênh lệch tổng thể có vẻ nhỏ hơn chênh lệch ở một số cá nhân; không nên kết luận cách chấm sai là vô hại chỉ từ mức chênh lệch trung bình.

## 6. Quy trình xử lý dữ liệu

### 6.1. Kiểm tra cấu trúc và định danh

Trước khi tính điểm:

1. Xác minh đúng file/đợt khảo sát và phiên bản bảng hỏi;
2. Kiểm tra mỗi `respondent_id` có đúng một phản hồi trong đợt;
3. Nếu có nhiều wave, xác minh cặp `(respondent_id, wave_id)` duy nhất;
4. Kiểm tra cột item có đủ và đúng tên;
5. Xác minh dữ liệu được parse thành số mà không làm mất nhãn hoặc mã đặc biệt.

Không xóa duplicate chỉ bằng `drop_duplicates()` trước khi biết vì sao có nhiều dòng. Một người có thể hợp lệ trả lời ở nhiều wave; một bản ghi có thể là retry hoặc bản sửa.

### 6.2. Kiểm tra phạm vi từng item

Với Likert 1–5, giá trị hợp lệ là 1, 2, 3, 4, 5. Hãy phân biệt:

- Missing thật;
- Giá trị ngoài phạm vi (0, 6, 99);
- Mã “Không áp dụng”;
- Chuỗi không parse được;
- Giá trị hợp lệ.

Mỗi loại cần một cách xử lý được quy định. Không dùng clip để ép mọi giá trị ngoài phạm vi vào biên thang đo.

### 6.3. Kiểm tra item đảo chiều sau biến đổi

Với mọi giá trị hợp lệ:

- Nếu raw=1 thì scored=5;
- Nếu raw=5 thì scored=1;
- Nếu raw=3 thì scored=3;
- Tổng raw + scored = 6.

Đẳng thức cuối là một invariant hữu ích cho thang 1–5. Với thang tổng quát, invariant là `raw + reversed = L + U`.

### 6.4. Tính điểm tổng hợp

Điểm trung bình chỉ được tính từ item đã cùng chiều. Quy tắc missing phải được ghi rõ:

- Đếm số item hợp lệ;
- Nếu đủ ngưỡng, tính trung bình các item scored có giá trị;
- Nếu dưới ngưỡng, score là missing;
- Không tự điền missing bằng điểm giữa hoặc trung bình mẫu;
- Báo số item được dùng cho từng respondent.

Trung bình các item ngầm giả định chúng có trọng số bằng nhau và có thể xử lý như một thang gần khoảng. Nếu nghiên cứu yêu cầu tổng điểm, trọng số hoặc mô hình đo lường khác, phải dùng đúng đặc tả đã được phê duyệt.

### 6.5. Giữ audit columns

Nên có các cột:

| Cột | Mục đích |
|:--|:--|
| `respondent_id` | Định danh record theo scope. |
| `Q1_raw` … `Q5_raw` | Câu trả lời ban đầu. |
| `Q2_scored`, `Q4_scored` | Giá trị sau đảo chiều. |
| `invalid_item_count` | Số ô ngoài phạm vi/không parse được. |
| `valid_item_count` | Số item dùng để tính điểm. |
| `scale_score` | Điểm tổng hợp theo contract. |
| `scoring_version` | Phiên bản codebook/quy tắc chấm điểm. |
| `review_flag` | Cờ cần kiểm tra thủ công. |

Không đưa thông tin định danh cá nhân không cần thiết vào file phân tích; dùng ID giả danh và giới hạn quyền truy cập dữ liệu gốc.

## 7. Triển khai bằng Python và pandas

### 7.1. Tạo fixture

Đoạn code tạo lại dữ liệu tổng hợp trong bộ nhớ. Khi làm với dữ liệu thật, thay phần tạo DataFrame bằng bước đọc nguồn đã được phê duyệt; giữ nguyên quy trình kiểm tra và scoring.

```python
import numpy as np
import pandas as pd

df = pd.DataFrame([
    ("R01",4,2,5,1,4),
    ("R02",3,4,4,5,3),
    ("R03",5,1,4,2,5),
    ("R04",2,5,2,4,2),
    ("R05",4,3,3,2,4),
    ("R06",3,2,3,3,3),
    ("R07",1,4,2,5,1),
    ("R08",4,1,4,1,5),
    ("R09",4,2,4,np.nan,4),
    ("R10",3,3,6,2,3),
],columns=[
    "respondent_id","Q1","Q2","Q3","Q4","Q5"
])

items = ["Q1","Q2","Q3","Q4","Q5"]
positive_items = ["Q1","Q3","Q5"]
reverse_items = ["Q2","Q4"]
lower, upper = 1, 5
minimum_valid_items = 4

assert df["respondent_id"].notna().all()
assert df["respondent_id"].is_unique
assert set(positive_items + reverse_items) == set(items)
assert len(items) == 5
```

Nếu khảo sát có nhiều đợt, kiểm uniqueness bằng khóa ghép thay vì `respondent_id` riêng. Không gộp hai wave thành một dòng nếu mục tiêu là phân tích thay đổi theo thời gian.

### 7.2. Parse số và tách missing khỏi invalid

Không dùng một lệnh ép kiểu rồi quên các giá trị bị lỗi. Hãy tạo hai cờ:

- `parse_error`: ô có dữ liệu nhưng không chuyển được thành số;
- `out_of_range`: ô parse được nhưng nằm ngoài 1–5.

```python
raw_values = df[items].copy()
numeric = raw_values.apply(pd.to_numeric, errors="coerce")

# Ví dụ mã đặc biệt theo codebook; thay danh sách theo bảng hỏi thật.
special_codes = [8,9]
special_code = numeric.isin(special_codes)
numeric = numeric.mask(special_code)

parse_error = raw_values.notna() & numeric.isna()
# Special codes đã được nhận diện riêng, không phải parse errors.
parse_error = parse_error & ~special_code
out_of_range = (
    numeric.notna()
    & ~numeric.isin(range(lower, upper + 1))
)
invalid = parse_error | out_of_range

# Chỉ dữ liệu hợp lệ được chuyển sang bước scoring.
validated = numeric.mask(invalid)

df["parse_error_count"] = parse_error.sum(axis=1)
df["special_code_count"] = special_code.sum(axis=1)
df["out_of_range_count"] = out_of_range.sum(axis=1)
df["invalid_item_count"] = invalid.sum(axis=1)
df["valid_item_count"] = validated.notna().sum(axis=1)
df["review_flag"] = df["invalid_item_count"].gt(0)

assert df.loc[
    df["respondent_id"].eq("R10"),"out_of_range_count"
].iloc[0] == 1
assert df.loc[
    df["respondent_id"].eq("R09"),"invalid_item_count"
].iloc[0] == 0
assert df["special_code_count"].sum() == 0
```

R09 thiếu một câu trả lời nhưng không có giá trị sai phạm vi. R10 có một giá trị sai phạm vi; hai tình trạng này cần được báo riêng.

### 7.3. Đảo chiều đúng các item đã khai báo

```python
scored = validated.copy()
for col in reverse_items:
    scored[col] = lower + upper - validated[col]

# Item tích cực giữ nguyên.
for col in positive_items:
    pd.testing.assert_series_equal(
        scored[col],
        validated[col],
        check_names=False
    )

# Với item đảo chiều hợp lệ, raw + scored phải bằng L + U.
for col in reverse_items:
    valid_mask = validated[col].notna()
    assert np.allclose(
        validated.loc[valid_mask,col]
        + scored.loc[valid_mask,col],
        lower + upper
    )

assert scored.min().min() >= lower
assert scored.max().max() <= upper
```

Danh sách `reverse_items` phải đến từ codebook đã duyệt. Không tự chọn cột đảo chiều dựa trên kết quả tương quan hoặc tên biến.

### 7.4. Tạo điểm tổng hợp và cờ đủ dữ liệu

```python
df["scale_score"] = (
    scored.mean(axis=1)
    .where(df["valid_item_count"] >= minimum_valid_items)
)

# Chỉ để minh họa sai lệch nếu quên đảo chiều.
# Đây không phải metric được phép phát hành.
df["score_without_reverse"] = (
    validated.mean(axis=1)
    .where(df["valid_item_count"] >= minimum_valid_items)
)

df["scoring_version"] = "ease_scale_v1"

assert df["scale_score"].between(
    lower,upper
).dropna().all()
assert df.loc[
    df["respondent_id"].eq("R09"),"scale_score"
].iloc[0] == 4.0
assert df.loc[
    df["respondent_id"].eq("R10"),"scale_score"
].iloc[0] == 3.25
```

### 7.5. Đối chiếu kết quả theo từng respondent

```python
expected_scores = {
    "R01":4.40,
    "R02":2.60,
    "R03":4.60,
    "R04":1.80,
    "R05":3.60,
    "R06":3.20,
    "R07":1.40,
    "R08":4.60,
    "R09":4.00,
    "R10":3.25,
}

actual = df.set_index("respondent_id")["scale_score"]
for respondent_id,expected in expected_scores.items():
    assert np.isclose(actual.loc[respondent_id],expected)

assert np.isclose(df["scale_score"].mean(),3.345)
assert np.isclose(
    df["score_without_reverse"].mean(),3.125
)

result = df[[
    "respondent_id",
    "valid_item_count",
    "invalid_item_count",
    "special_code_count",
    "scale_score",
    "score_without_reverse",
    "review_flag",
    "scoring_version"
]]
print(result.sort_values("respondent_id"))
```

Trong production, không nên hard-code trung bình 3.345 như một quy tắc. Các assertion cố định ở đây là **test cho fixture học tập**. Với dữ liệu mới, kiểm invariant (điểm nằm trong thang, số respondent hợp lệ, công thức đúng, không duplicate key) và so sánh với baseline có version.

### 7.6. Tạo bảng audit ở cấp item

Có thể xuất bảng dài để kiểm tra từng phản hồi:

```python
audit = pd.DataFrame({
    "respondent_id": np.repeat(
        df["respondent_id"].to_numpy(),len(items)
    ),
    "item": items * len(df),
    "raw_value": raw_values.to_numpy().reshape(-1),
    "validated_value": validated.to_numpy().reshape(-1),
    "scored_value": scored.to_numpy().reshape(-1),
    "is_reverse": np.tile(
        [item in reverse_items for item in items],len(df)
    ),
    "is_invalid": invalid.to_numpy().reshape(-1),
    "is_special_code": special_code.to_numpy().reshape(-1),
    "scoring_version": "ease_scale_v1",
})
```

Nếu cần dùng trong pipeline, cách rõ ràng hơn là tạo một bảng long có `respondent_id`, `item`, `raw_value`, `validated_value`, `scored_value`, `is_reverse`, `is_invalid` và `scoring_version`. Bảng long giúp truy vết và so sánh giữa phiên bản bảng hỏi.

## 8. Kiểm tra chất lượng và tính nhất quán của thang đo

### 8.1. Kiểm tra phép đảo chiều theo từng item

Đối với thang 1–5:

- Không có giá trị scored nào ngoài 1–5;
- Item tích cực không bị thay đổi;
- Item đảo chiều hợp lệ thỏa `raw + scored = 6`;
- Missing vẫn missing sau phép biến đổi;
- Invalid được gắn cờ và không bị đổi thành một điểm hợp lệ;
- Số item hợp lệ của respondent khớp với số cột có thể tính.

### 8.2. Kiểm tra phân phối trước và sau đảo chiều

Xem tần suất từng mức cho mỗi item. Sau đảo chiều, phân phối của Q2/Q4 sẽ phản chiếu theo thang điểm. Đây là kiểm tra mô tả hữu ích, nhưng không yêu cầu mọi item phải có phân phối giống hệt nhau.

Một item có nhiều câu trả lời 1 hoặc 5 không nhất thiết là lỗi. Cần xem wording, đối tượng trả lời, phân khúc và bối cảnh khảo sát.

### 8.3. Tương quan item-total sau khi đảo chiều

Nếu một item được thiết kế đo cùng khái niệm, có thể kiểm tra tương quan giữa item scored và tổng điểm của các item còn lại (corrected item-total correlation). Tính trên dữ liệu đã được làm sạch và có cùng chiều.

```python
complete = scored.dropna()
corrected_item_total = {}

for col in complete.columns:
    rest_total = complete.drop(columns=[col]).sum(axis=1)
    corrected_item_total[col] = complete[col].corr(rest_total)

print(pd.Series(
    corrected_item_total,
    name="corrected_item_total_correlation"
))
```

Trong fixture chỉ có tám respondent trả lời đủ cả năm câu, nên các hệ số rất thiếu ổn định. Không dùng một ngưỡng tương quan duy nhất để tự động xóa item. Tương quan thấp hoặc âm có thể do item không cùng khái niệm, wording khó hiểu, đảo chiều sai, khác biệt nhóm hoặc cỡ mẫu nhỏ.

### 8.4. Cronbach's alpha là chẩn đoán, không phải giấy chứng nhận

Với dữ liệu complete-case, công thức alpha thường dùng:

\[
\alpha=\frac{k}{k-1}
\left(1-\frac{\sum_{j=1}^{k}s_j^2}{s_T^2}\right),
\]

trong đó \(k\) là số item, \(s_j^2\) là phương sai item và \(s_T^2\) là phương sai tổng điểm.

```python
complete = scored.dropna()
k = complete.shape[1]
item_variance_sum = complete.var(axis=0,ddof=1).sum()
total_variance = complete.sum(axis=1).var(ddof=1)

alpha = (
    k/(k-1)
    * (1-item_variance_sum/total_variance)
)
print("Cronbach alpha:",alpha)
```

Alpha phụ thuộc số item, cấu trúc tương quan và giả định của thang đo. Alpha cao không chứng minh thang đo đơn hướng hoặc có giá trị đo lường; alpha thấp không tự động chứng minh phải xóa item. Với fixture rất nhỏ, chỉ nên minh họa cách tính, không diễn giải như kết luận nghiên cứu.

### 8.5. Câu hỏi đảo chiều có thể tạo hiệu ứng phương pháp

Wording phủ định đôi khi gây nhầm lẫn, đặc biệt khi câu có phủ định kép, bản dịch chưa tự nhiên hoặc người trả lời đọc nhanh. Sau khi đảo điểm, item vẫn có thể hoạt động khác các item tích cực.

Nếu Q2/Q4 có tương quan thấp, hãy xem:

- Người trả lời có hiểu câu phủ định giống nhóm thiết kế không?
- Bản dịch có giữ đúng sắc thái không?
- Hai câu có đang đo một khái niệm phụ khác không?
- Có khác biệt theo thiết bị, ngôn ngữ hoặc nhóm người trả lời không?
- Quy trình survey có làm câu hỏi bị hiển thị thiếu/ngắt dòng không?

Không đảo lại chiều một item chỉ để làm alpha tăng. Cần xem codebook và bằng chứng nội dung trước.

## 9. Diễn giải kết quả và tác động đến quyết định

### 9.1. Báo cáo phân phối, không chỉ một số trung bình

Sau khi tính điểm, tối thiểu nên xem:

- Số respondent được mời, số phản hồi, số có điểm hợp lệ;
- Tỷ lệ missing và invalid theo từng item;
- Số người có đủ 5 item và số người chỉ có 4 item;
- Trung bình, trung vị, độ lệch chuẩn và các phân vị của điểm;
- Histogram/boxplot của điểm tổng hợp;
- Phân phối raw và scored của từng item;
- Kết quả theo wave/nhóm nếu metric contract cho phép so sánh.

Một trung bình duy nhất có thể che việc phân phối có hai nhóm khác biệt hoặc một item gây nhiều câu trả lời thiếu.

### 9.2. So sánh điểm trước và sau đảo chiều

Trong fixture:

| Cách tính | Trung bình respondent-level |
|:--|--:|
| Không đảo Q2, Q4 | 3.125 |
| Đảo Q2, Q4 đúng chiều | **3.345** |

Đây là minh họa cho thấy quy tắc chấm điểm ảnh hưởng đến kết quả. Không diễn giải chênh lệch 0.22 như mức cải thiện trải nghiệm; không có trải nghiệm nào thay đổi trong fixture. Chỉ có phép tính được sửa.

### 9.3. Không dùng điểm tổng hợp để khẳng định quan hệ nhân quả

Điểm khảo sát mô tả phản hồi của những người đã trả lời. Nếu nhóm khách hàng có điểm cao hơn, điều đó không chứng minh một thay đổi sản phẩm gây ra điểm cao hơn. Cần thiết kế so sánh phù hợp, xem selection bias, thời điểm khảo sát, tỷ lệ phản hồi và các yếu tố gây nhiễu.

### 9.4. So sánh giữa nhóm cần kiểm tra tính tương đương

Trước khi so sánh điểm giữa ngôn ngữ, thiết bị, quốc gia hoặc wave:

- Cùng wording và cùng phiên bản dịch;
- Cùng thang điểm, nhãn và chiều mã hóa;
- Cùng quy tắc missing và ngưỡng tính điểm;
- Cùng population đủ điều kiện và cửa sổ khảo sát;
- Câu hỏi có ý nghĩa tương đương giữa nhóm.

Một item đảo chiều có thể khó hiểu hơn trong một ngôn ngữ hoặc nhóm tuổi. Chỉ áp dụng cùng một công thức số học chưa đủ chứng minh thang đo tương đương về mặt đo lường.

### 9.5. Khi nào không nên tạo điểm tổng hợp?

Không tạo hoặc không phát hành score nếu:

- Không xác định được item nào reverse-keyed;
- Codebook và dữ liệu dùng các phiên bản bảng hỏi khác nhau;
- Mã đặc biệt chưa được phân biệt với điểm hợp lệ;
- Có quá ít item hợp lệ theo contract;
- Các item đo những khái niệm khác nhau và chưa có cơ sở gộp;
- Có lỗi dịch/hiển thị nghiêm trọng chưa được giải quyết;
- Công thức scoring không thể tái lập hoặc không có version.

Trong trường hợp đó, báo phân phối từng item và ghi rõ lý do chưa tạo composite score.

## 10. Kiểm tra độ nhạy của quy tắc missing

### 10.1. Vì sao ngưỡng 4/5 có ảnh hưởng?

R09 và R10 đều có bốn item hợp lệ nên được tính theo quy tắc minh họa. Nếu ngưỡng là 5/5, hai người sẽ không có composite score. Nếu ngưỡng là 3/5, nhiều record thiếu hơn có thể được đưa vào, nhưng điểm trung bình sẽ dựa trên ít thông tin hơn.

Không chọn ngưỡng sau khi xem nhóm nào có điểm cao hơn. Hãy xác định trước dựa trên tài liệu thang đo, mục tiêu phân tích và phê duyệt của chủ sở hữu dữ liệu.

### 10.2. Kiểm số người được tính ở mỗi ngưỡng

```python
scored_count = scored.notna().sum(axis=1)

threshold_summary = pd.DataFrame({
    "minimum_items":[3,4,5],
    "respondents_scored":[
        int(scored_count.ge(3).sum()),
        int(scored_count.ge(4).sum()),
        int(scored_count.ge(5).sum()),
    ]
})
print(threshold_summary)
```

Với fixture, ngưỡng 3 hoặc 4 item đều cho 10 người; ngưỡng 5 item cho 8 người. Đây là phân tích độ nhạy về **coverage**, không phải lý do tự động thay đổi contract.

### 10.3. Complete-case và available-item mean

Hai cách xử lý thường gặp:

- **Complete-case:** chỉ tính respondent trả lời đủ mọi item;
- **Available-item mean:** tính trung bình các item hợp lệ khi đủ ngưỡng đã quy định.

Chúng có thể tạo ra population và kết quả khác nhau. Nếu missing không ngẫu nhiên (ví dụ người khó chịu bỏ qua Q4 nhiều hơn), available-item mean không tự loại bỏ bias. Hãy báo tỷ lệ thiếu theo item và nhóm, xem pattern missing, và cân nhắc phương pháp phù hợp nếu cần suy luận.

### 10.4. Không tự động mean-impute

Điền missing bằng trung bình item/toàn mẫu làm giảm biến thiên và có thể làm sai tương quan giữa các item. Nếu nghiên cứu yêu cầu imputation, phải chọn phương pháp có cơ sở, đưa uncertainty vào phân tích và lưu rõ phiên bản. Không trộn imputed values với observed values mà không có cờ phân biệt.

## 11. Các sai lầm thường gặp trong reverse scoring

| Sai lầm | Vì sao sai | Cách kiểm soát |
|:--|:--|:--|
| Đảo tất cả câu hỏi | Item tích cực bị đổi chiều sai. | Dùng danh sách reverse-keyed từ codebook. |
| Quên đảo một item tiêu cực | Các item không cùng hướng; composite score sai. | Test invariant `raw + scored = L + U`. |
| Dùng `6-x` cho thang 1–7 | Công thức không khớp hai đầu thang. | Đọc L/U từ codebook. |
| Đảo mã 9 = “Không biết” | Biến missing code thành điểm âm/điểm giả. | Map special codes thành missing trước scoring. |
| Ép 6 thành 5 | Che lỗi dữ liệu ngoài phạm vi. | Gắn cờ invalid và điều tra nguồn. |
| Ghi đè raw values | Mất khả năng audit. | Tạo cột scored riêng. |
| Đảo chiều theo tương quan quan sát | Có thể đảo sai item do nhiễu hoặc mẫu nhỏ. | Dựa trên nội dung và tài liệu thang đo. |
| Xóa respondent thiếu một câu tùy tiện | Có thể tạo selection bias. | Dùng ngưỡng missing đã phê duyệt và báo coverage. |
| Coi alpha cao là bằng chứng hợp lệ | Alpha không chứng minh đơn hướng/validity. | Đánh giá nội dung, cấu trúc và độ tin cậy phù hợp. |
| So sánh wave khác phiên bản bảng hỏi | Điểm có thể không cùng ý nghĩa. | Version codebook và kiểm tính tương đương. |

### 11.1. Phủ định kép và bản dịch

Một câu như “Tôi không thấy ứng dụng không hữu ích” có thể gây hiểu nhầm ngay cả khi công thức đảo chiều đúng. Cần review câu hỏi nguyên văn, bản dịch, pilot và cognitive interview nếu có. Sửa wording có thể làm thay đổi phiên bản thang đo; không áp dụng cùng mapping một cách mặc định cho mọi version.

### 11.2. Đảo chiều hai lần

Nếu một bảng dữ liệu đã được reverse-code ở upstream nhưng analyst tiếp tục áp dụng `L + U - x`, item sẽ quay về chiều ban đầu. Vì vậy phải kiểm metadata, pipeline lineage và version. Một invariant hữu ích là kiểm giá trị scored so với raw ở từng bước; không dựa vào tên cột mơ hồ như `Q2_final`.

### 11.3. Không gộp các construct khác nhau

Một khảo sát có thể chứa câu về thuận tiện, tin cậy, giá trị và ý định giới thiệu. Không đảo chiều rồi lấy trung bình tất cả các câu đó thành một score chung nếu chưa có mô hình/đặc tả đo lường hỗ trợ. Cùng chiều không có nghĩa cùng khái niệm.

## 12. Báo cáo kết quả dự án

Một bản báo cáo ngắn cho nhóm sản phẩm nên có cấu trúc:

### 12.1. Phương pháp

- Tên và phiên bản bảng hỏi;
- Định nghĩa construct và hướng diễn giải;
- Danh sách item tích cực/đảo chiều;
- Thang điểm và công thức;
- Quy tắc missing/invalid;
- Cách xác định respondent đủ điều kiện;
- Phiên bản code và thời điểm chạy.

### 12.2. Kết quả dữ liệu

- Tổng số phản hồi và số respondent duy nhất;
- Số/tỷ lệ invalid, missing và duplicate;
- Số respondent đủ ngưỡng tính điểm;
- Điểm trung bình, trung vị và phân phối;
- So sánh điểm đúng với điểm chưa reverse-code để lượng hóa tác động của lỗi;
- Các item cần review theo wording hoặc pattern missing.

### 12.3. Khuyến nghị hành động

Ví dụ với fixture:

1. Dùng danh sách Q2/Q4 làm reverse-keyed items cho đúng phiên bản codebook;
2. Chấm điểm sau khi validate phạm vi, giữ raw columns;
3. Gắn cờ R10 vì Q3=6 ngoài phạm vi; xác minh nguồn nhập liệu;
4. Giữ R09 với bốn item hợp lệ theo giả định 4/5, đồng thời báo missing Q4;
5. Chỉ dùng điểm tổng hợp sau khi owner phê duyệt ngưỡng missing và metric contract;
6. Review wording của item phủ định trước khi dùng thang đo cho so sánh giữa nhóm hoặc wave.

Đây là khuyến nghị về **chất lượng phép đo**. Không suy ra rằng trải nghiệm khách hàng đã tốt lên hoặc xấu đi chỉ từ việc sửa cách chấm điểm.

## 13. Bài tập thực hành

**Bài tập độc lập:** một nhóm nghiên cứu dùng thang 1–5 để đo mức độ tin tưởng vào một dịch vụ. Q1 và Q3 là câu tích cực; Q2 là câu tiêu cực. Điểm cao phải luôn biểu thị mức độ tin tưởng cao hơn.

### 13.1. Dữ liệu bài tập

| respondent_id | Q1 | Q2 | Q3 |
|:--|--:|--:|--:|
| S01 | 5 | 1 | 4 |
| S02 | 4 | 4 | 5 |
| S03 | 2 | 5 | 2 |
| S04 | 3 | 2 | 4 |
| S05 | 5 | 3 | 5 |
| S06 | 4 | — | 4 |

Quy ước của bài tập: ít nhất 2/3 item hợp lệ để tính trung bình; missing được giữ nguyên; Q2 là item đảo chiều. Dữ liệu này là ví dụ giả định.

### 13.2. Câu hỏi

1. Viết công thức đảo chiều Q2.
2. Tính điểm tổng hợp cho từng respondent.
3. Tính điểm trung bình respondent-level của cả sáu người.
4. Tính riêng điểm S02 nếu quên đảo Q2 và giải thích sai lệch.
5. Nêu kiểm tra cần có để xác nhận Q2 đã được đảo đúng.
6. Nếu Q2 có giá trị 7, có nên ép về 5 không? Giải thích.

## 14. Đáp án và checklist nghiệm thu

### 14.1. Đáp án bài tập

Với thang 1–5:

\[
Q2_{\text{scored}}=6-Q2_{\text{raw}}.
\]

| Respondent | Q1 | Q2 sau đảo | Q3 | Số item hợp lệ | Điểm |
|:--|--:|--:|--:|--:|--:|
| S01 | 5 | 5 | 4 | 3 | **4.67** |
| S02 | 4 | 2 | 5 | 3 | **3.67** |
| S03 | 2 | 1 | 2 | 3 | **1.67** |
| S04 | 3 | 4 | 4 | 3 | **3.67** |
| S05 | 5 | 3 | 5 | 3 | **4.33** |
| S06 | 4 | — | 4 | 2 | **4.00** |

Trung bình sáu respondent-level scores:

\[
(4.67+3.67+1.67+3.67+4.33+4.00)/6
\approx \boxed{3.67}.
\]

Với S02, nếu quên đảo Q2 thì điểm raw là \((4+4+5)/3=4.33\), trong khi điểm đúng là \((4+2+5)/3=3.67\). Chênh lệch cho thấy câu tiêu cực đã bị diễn giải sai chiều.

Nếu Q2=7, đó là giá trị ngoài phạm vi 1–5. Hãy đánh dấu invalid, kiểm tra nguồn và áp dụng quy tắc missing đã phê duyệt; không ép thành 5.

### 14.2. Checklist nghiệm thu dự án

**Định nghĩa và codebook**

- [ ] Xác nhận đúng phiên bản bảng hỏi.
- [ ] Ghi rõ construct và hướng diễn giải điểm cao/thấp.
- [ ] Xác định item reverse-keyed từ tài liệu đã duyệt.
- [ ] Xác nhận hai đầu thang và các mã đặc biệt.

**Chất lượng dữ liệu**

- [ ] Khóa respondent duy nhất theo đúng wave/scope.
- [ ] Phân biệt missing, parse error, out-of-range và special code.
- [ ] Không xóa duplicate hoặc respondent thiếu dữ liệu khi chưa hiểu nguyên nhân.
- [ ] Báo số item hợp lệ trên từng respondent.

**Scoring**

- [ ] Chỉ đảo item được khai báo.
- [ ] Công thức sử dụng đúng L và U.
- [ ] Raw values được giữ nguyên.
- [ ] Item tích cực không bị thay đổi.
- [ ] Item đảo chiều thỏa invariant `raw + scored = L + U`.
- [ ] Composite score nằm trong thang điểm.
- [ ] Ngưỡng missing và cách tính trung bình đã được phê duyệt.

**Kiểm tra và diễn giải**

- [ ] Có test cho từng respondent và test tổng hợp.
- [ ] Có đối chiếu trước/sau reverse scoring.
- [ ] Kiểm phân phối item, item-total và độ tin cậy phù hợp.
- [ ] Không coi alpha là bằng chứng duy nhất về validity.
- [ ] Không diễn giải sửa công thức thành thay đổi trải nghiệm hoặc quan hệ nhân quả.
- [ ] So sánh giữa nhóm/wave chỉ khi wording và phép đo tương đương.

**Bàn giao**

- [ ] Có bảng điểm respondent-level và audit item-level.
- [ ] Có `scoring_version`, codebook version và quy tắc missing.
- [ ] Có danh sách record cần review và lý do.
- [ ] Có README/report mô tả nguồn, thời điểm, giới hạn và người phê duyệt trong quy trình dự án.

**Kết luận:** câu hỏi đảo chiều phải được nhận diện từ nội dung và codebook, sau đó mới biến đổi theo \(L+U-x\). Hãy giữ dữ liệu gốc, kiểm tra phạm vi, xử lý missing theo contract và xác minh điểm ở cả cấp item lẫn respondent. Đảo chiều đúng giúp các câu hỏi cùng hướng diễn giải; nó không tự chứng minh thang đo hợp lệ hoặc bảo đảm kết luận kinh doanh là đúng.


