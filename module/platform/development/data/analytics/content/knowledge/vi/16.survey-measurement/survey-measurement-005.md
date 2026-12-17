# Phân biệt bỏ qua theo điều kiện, từ chối trả lời và dữ liệu thất lạc

> **Chương:** Đo lường trong khảo sát  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt giá trị không áp dụng do logic điều hướng, hành vi chủ động từ chối và dữ liệu bị mất do kỹ thuật; xác định đúng mẫu số cho từng câu hỏi; kiểm tra sự nhất quán giữa câu trả lời và trạng thái quan sát; đánh giá giới hạn suy luận và đề xuất hành động cải thiện chất lượng khảo sát.

## 1. Ba ô trống giống nhau nhưng mang ba ý nghĩa khác nhau

Nhóm trải nghiệm khách hàng muốn biết: **“Người đã sử dụng dịch vụ đánh giá mức độ hài lòng thế nào?”** Phiếu khảo sát có câu đầu tiên hỏi người tham gia có từng sử dụng dịch vụ trong kỳ không. Chỉ người trả lời **Có** mới được hỏi mức hài lòng từ 1 đến 5.

Trong bản xuất dữ liệu, một số ô điểm hài lòng trống. Không thể mặc định tất cả là “khách không hài lòng” hay “khách không phản hồi”. Có ít nhất ba nguyên nhân cần tách:

1. **Bỏ qua theo điều kiện (*skip logic*, structural missing / not applicable):** người trả lời **Không sử dụng dịch vụ**, nên câu hỏi hài lòng **không được hỏi theo thiết kế**. Ô trống là hợp lệ.
2. **Từ chối trả lời (*refusal*):** người **đủ điều kiện và đã được hỏi**, nhưng **chủ động chọn không cung cấp câu trả lời**. Đây là một dạng *item nonresponse*.
3. **Dữ liệu thất lạc (*data loss*):** câu hỏi đáng lẽ được ghi nhận, nhưng sự cố ứng dụng, đường truyền, đồng bộ hoặc lưu trữ khiến giá trị **không còn ở bản dữ liệu phân tích**. Đây là vấn đề kỹ thuật/chất lượng dữ liệu, không thể kết luận người dùng từ chối.

**Nguyên tắc:** cùng là `NA` ở cột `satisfaction_score`, nhưng nguyên nhân và **mẫu số phải dùng** cho đo lường có thể khác nhau. Do đó cần lưu cả **giá trị trả lời** và **trạng thái của câu hỏi**.

## 2. Thiết kế phiếu hỏi và logic điều hướng

Giả sử doanh nghiệp khảo sát trải nghiệm sử dụng dịch vụ trong **tháng 11/2026**, với ba thành phần:

| Thành phần | Nội dung và mã hóa | Quy tắc |
|:--|:--|:--|
| `Q0: used_service` | “Bạn đã sử dụng dịch vụ trong tháng 11/2026 chưa?”; `yes` hoặc `no`. | Hỏi tất cả người vào phiếu trong bộ dữ liệu minh họa. |
| `Q1: satisfaction_score` | “Bạn hài lòng với trải nghiệm sử dụng dịch vụ ở mức nào?”; thang **1 = rất không hài lòng** đến **5 = rất hài lòng**. | **Chỉ hỏi nếu Q0 = yes**. |
| `Q1: response_status` | Một mã trạng thái: `answered`, `skip_logic`, `refused`, `data_lost`. | Dùng để giải thích vì sao có hoặc không có điểm Q1. |

Sơ đồ điều hướng:

```mermaid
flowchart TD
    A["Q0: Có dùng dịch vụ trong kỳ?"] --> B{"used_service?"}
    B -->|"No"| C["Không hỏi Q1: skip_logic"]
    B -->|"Yes"| D["Q1: Hỏi mức hài lòng 1–5"]
    D --> E{"Kết quả ghi nhận?"}
    E -->|"Trả lời 1–5"| F["answered: lưu điểm"]
    E -->|"Chọn từ chối"| G["refused: không có điểm"]
    E -->|"Sự cố có bằng chứng"| H["data_lost: không có điểm"]
```

**Không được suy luận trạng thái chỉ từ ô trống.** Nếu Q1 trống nhưng không có thông tin Q0, trạng thái hiển thị câu hỏi, lựa chọn “không muốn trả lời” hoặc log kỹ thuật thì **chưa đủ bằng chứng** để xếp vào ba loại trên. Trong dữ liệu thực cần thêm trạng thái `unclassified_missing` hoặc danh sách ngoại lệ để điều tra, thay vì tự coi mọi ô trống là từ chối.

### 2.1. Điều kiện áp dụng và quyền từ chối

- **Bỏ qua hợp lệ** được quyết định bởi **điều kiện thiết kế đã chốt trước khi hỏi**, chẳng hạn Q0 = `no`. Đó **không** phải dấu hiệu người tham gia thiếu hợp tác.
- **Từ chối** cần một tín hiệu chủ động, ví dụ chọn “Tôi không muốn trả lời” hoặc lời từ chối được người phỏng vấn mã hóa đúng quy trình. Không dùng dấu hiệu “không bấm trả lời” làm bằng chứng chắc chắn về ý định từ chối.
- **Thất lạc dữ liệu** cần bằng chứng vận hành phù hợp, ví dụ log lỗi đồng bộ, bản ghi gửi đã xác nhận ở máy khách nhưng chưa có ở máy chủ, hoặc bản ghi bị lỗi trong khâu xử lý. Nếu không có log, nên giữ **nguyên nhân chưa xác định**.
- Nếu Q0 = `yes` nhưng Q1 chưa hề được hiển thị vì **lỗi điều hướng**, đó là **routing error**, không phải skip hợp lệ. Cần ghi thành ngoại lệ kỹ thuật thay vì sửa Q0 hoặc đoán điểm Q1.

## 3. Bộ dữ liệu thực hành: 12 phiếu khảo sát

**Toàn bộ dữ liệu sau là giả định để học tập**, không phản ánh kết quả khảo sát thực. Mỗi `respondent_id` đại diện cho **một phiếu** hợp lệ trong bộ dữ liệu đang xét; Q0 đã được ghi đầy đủ cho cả 12 phiếu. Việc gán `data_lost` cho R07 và R08 được **giả định đã xác minh bằng log kỹ thuật**. Không giả định có dữ liệu người dùng khác nằm ngoài bộ 12 phiếu.

| respondent_id | used_service (Q0) | satisfaction_score (Q1) | response_status (Q1) |
|:--|:--|--:|:--|
| R01 | yes | **5** | answered |
| R02 | yes | **4** | answered |
| R03 | yes | **4** | answered |
| R04 | yes | **3** | answered |
| R05 | yes | **2** | answered |
| R06 | yes | **NA** | refused |
| R07 | yes | **NA** | data_lost |
| R08 | yes | **NA** | data_lost |
| R09 | no | **NA** | skip_logic |
| R10 | no | **NA** | skip_logic |
| R11 | no | **NA** | skip_logic |
| R12 | no | **NA** | skip_logic |

**Quy tắc kiểm tra dữ liệu trong bài:**

- Q0 = `yes` → Q1 **đủ điều kiện để hỏi**; Q0 = `no` → Q1 **không áp dụng**.
- `answered` phải có một số nguyên trong tập `{1, 2, 3, 4, 5}`.
- `skip_logic` chỉ được dùng cho `used_service = no`; điểm Q1 phải trống.
- `refused` và `data_lost` chỉ dùng cho người đủ điều kiện ở Q1, điểm Q1 trống; tình trạng kỹ thuật phải có bằng chứng.
- Các mã trạng thái chỉ mô tả **câu Q1**, không đồng nghĩa người đó có hoàn thành hoặc bỏ toàn bộ phiếu khảo sát.

### 3.1. Đối soát bảng trạng thái

| Trạng thái Q1 | Số phiếu | Ý nghĩa | Đưa vào mẫu số của **tỷ lệ trả lời Q1 trong người đủ điều kiện**? |
|:--|--:|:--|:--|
| `answered` | **5** | Có điểm hợp lệ. | **Có** |
| `refused` | **1** | Đủ điều kiện, từ chối chủ động. | **Có** |
| `data_lost` | **2** | Đủ điều kiện, dữ liệu thất lạc có bằng chứng. | **Có** |
| `skip_logic` | **4** | Không đủ điều kiện vì Q0 = no. | **Không** |
| **Tổng số phiếu Q0** | **12** | Mỗi phiếu có đúng một trạng thái Q1. | — |

```text
Số phiếu toàn bộ                    = 12.
Số người đủ điều kiện ở Q1 (Q0=yes) = 8.
Số người không được hỏi Q1          = 4.
Đủ điều kiện Q1: 5 answered + 1 refused + 2 data_lost = 8.
Đối soát toàn bộ: 5 + 1 + 2 + 4 = 12.
```

Đây là **kiểm tra phân rã số dòng**. Nếu xuất hiện một dòng vừa có điểm hợp lệ vừa có trạng thái `data_lost`, hoặc Q0 = `no` nhưng Q1 = `answered`, không được xóa/dịch nhãn để “cộng vừa đủ”; cần điều tra logic, version phiếu và log ghi nhận.

## 4. Mẫu số đúng cho từng chỉ số

### 4.1. Tỷ lệ câu Q1 có điểm hợp lệ trong người đủ điều kiện

\[
\text{Tỷ lệ có điểm Q1}=
\frac{\text{Q1 answered}}
{\text{Q1 eligible}}\times100\%.
\]

Trong bộ mẫu:

```text
Tỷ lệ có điểm trong người đủ điều kiện = 5 / 8 = 62,50%.
Tỷ lệ từ chối trong người đủ điều kiện = 1 / 8 = 12,50%.
Tỷ lệ thất lạc trong người đủ điều kiện = 2 / 8 = 25,00%.

Kiểm tra: 62,50% + 12,50% + 25,00% = 100%.
```

**Không** lấy `5/12 = 41,67%` để gọi là “tỷ lệ trả lời Q1” khi Q1 **không được hỏi** bốn người Q0 = no. Con số 5/12 đúng về số học nhưng trả lời câu khác: “Có bao nhiêu phần trăm của **mọi phiếu** chứa điểm Q1?”. Nếu báo chỉ số đó phải đặt tên khác và nêu mẫu số.

### 4.2. Không nhầm tỷ lệ missing với tỷ lệ từ chối

Nếu chỉ nhìn `isna(satisfaction_score)` sẽ thấy **7/12 = 58,33%** ô trống. Nhưng **4 ô là skip hợp lệ**, còn **3 ô là thiếu ở người đủ điều kiện**:

```text
Tỷ lệ Q1 trống trong mọi phiếu       = 7 / 12 = 58,33%.
Tỷ lệ Q1 thiếu ở người đủ điều kiện = 3 / 8  = 37,50%.
Trong số 3 ô thiếu ở người đủ điều kiện:
  - từ chối = 1;
  - thất lạc kỹ thuật = 2.
```

**37,50% không phải là “tỷ lệ từ chối”**: từ chối chỉ chiếm **12,50%** số người đủ điều kiện. Phân loại đúng giúp quyết định hành động: từ chối cần xem tính nhạy cảm và thiết kế câu hỏi; thất lạc cần sửa hệ thống thu thập.

### 4.3. Điểm hài lòng và tỷ lệ đánh giá tích cực

Giả sử “đánh giá tích cực” được định nghĩa trước là **điểm 4 hoặc 5**:

```text
Điểm quan sát được = 5, 4, 4, 3, 2.
Tổng điểm hợp lệ   = 5 + 4 + 4 + 3 + 2 = 18.
Điểm trung bình trong người trả lời = 18 / 5 = 3,60 / 5.
Số đánh giá tích cực = 3 (R01, R02, R03).
Tỷ lệ tích cực trong người trả lời = 3 / 5 = 60,00%.
```

Đây là **thống kê trên năm người có điểm**, chưa tự động đại diện cho tám người đã sử dụng dịch vụ, càng không phải cả 12 phiếu. Không gán bốn người skip điểm 0, vì thang đo chỉ từ 1 đến 5 **và câu hỏi không áp dụng cho họ**. Cũng không nên gán ba người `refused/data_lost` điểm 0 hoặc mặc định bằng điểm trung bình.

**Phân biệt chỉ tiêu thiết kế và chỉ tiêu kết quả:**

| Chỉ tiêu | Giá trị mẫu | Phạm vi kết luận |
|:--|--:|:--|
| Tỷ lệ đủ điều kiện Q1 | **8/12 = 66,67%** | Tỷ trọng người sử dụng dịch vụ trong bộ 12 phiếu. |
| Tỷ lệ có điểm Q1 trong người đủ điều kiện | **5/8 = 62,50%** | Chất lượng thu thập ở câu Q1. |
| Tỷ lệ từ chối Q1 | **1/8 = 12,50%** | Người đủ điều kiện chủ động từ chối. |
| Tỷ lệ Q1 thất lạc | **2/8 = 25,00%** | Dữ liệu người đủ điều kiện bị mất do kỹ thuật. |
| Điểm hài lòng trung bình của người có điểm | **3,60/5** | Trung bình của **5 người trả lời**. |
| Tỷ lệ đánh giá tích cực trong người có điểm | **3/5 = 60,00%** | Tỷ lệ tích cực **có điều kiện trên quan sát được**. |

## 5. Vì sao phân loại sai dẫn đến kết luận sai?

### 5.1. Tình huống A — Trộn skip với không phản hồi

Nếu gọi toàn bộ 7 ô trống là “không trả lời”, báo cáo nói **58,33% người không trả lời mức hài lòng**. Điều này làm sai mẫu số khi đánh giá chất lượng câu hỏi: **4 trong 7 ô trống không được hỏi theo thiết kế**.

**Hậu quả:** đội nghiên cứu có thể nhắc người không sử dụng dịch vụ trả lời một câu **không có nghĩa** đối với họ, vừa gây khó chịu vừa tạo số liệu đo lường thiếu hợp lệ.

### 5.2. Tình huống B — Trộn từ chối với dữ liệu mất

Nếu gán R07 và R08 thành `refused`, tỷ lệ từ chối bị báo sai là `3/8 = 37,50%` thay vì **1/8 = 12,50%**.

**Hậu quả:** nhóm sản phẩm có thể thay đổi cách hỏi hoặc suy đoán người dùng không hợp tác, trong khi lỗi thật là khâu đồng bộ. Ngược lại, gọi người từ chối là “mất do server” có thể khiến nhóm kỹ thuật theo đuổi nguyên nhân không tồn tại.

### 5.3. Tình huống C — Bỏ tất cả NA rồi suy rộng

Thao tác `dropna(subset=["satisfaction_score"])` giữ năm người có điểm và có thể tính trung bình **3,60**. Nhưng nếu không báo rằng **3/8 người đủ điều kiện chưa có điểm**, người đọc dễ hiểu nhầm 3,60 là kết quả đủ của mọi người dùng.

Người từ chối có thể có mức hài lòng khác người sẵn lòng trả lời; các phiên kỹ thuật bị mất cũng có thể tập trung ở một phiên bản ứng dụng hay nhóm thiết bị. Số liệu mẫu **không cho phép kết luận** ba người chưa có điểm là MCAR, MAR hay MNAR.

### 5.4. Cận khả dĩ khi không suy đoán điểm chưa có

Giả sử **mọi người đủ điều kiện đều có một mức hài lòng tiềm ẩn thuộc [1,5]** dù chưa quan sát được điểm. Biết tổng điểm của năm người là 18, còn ba điểm chưa biết. Khi không có giả định nào khác:

```text
Cận thấp trung bình trên 8 người dùng
= (18 + 3 × 1) / 8 = 21/8 = 2,625 điểm.

Cận cao trung bình trên 8 người dùng
= (18 + 3 × 5) / 8 = 33/8 = 4,125 điểm.
```

Với chỉ tiêu tích cực (điểm ≥ 4):

```text
Ít nhất 3/8 người tích cực nếu cả 3 điểm thiếu đều không tích cực
  = 37,50%.

Nhiều nhất (3+3)/8 người tích cực nếu cả 3 đều tích cực
  = 75,00%.
```

Đây là **cận logic từ thang điểm và tập 8 người**, không phải khoảng tin cậy thống kê 95%, không phải dự báo người từ chối và **không** tự áp dụng cho những người dùng ngoài bộ 12 phiếu. Muốn ước lượng chính xác hơn cần dữ liệu khôi phục, khảo sát bổ sung hoặc mô hình có giả định được kiểm tra.

## 6. Thiết kế mã dữ liệu rõ ràng để không nhầm nguyên nhân

Một schema thuận tiện nên lưu **ít nhất** các trường sau:

| Trường | Vai trò | Ví dụ |
|:--|:--|:--|
| `respondent_id` | Khóa một phiếu hoặc một lần trả lời; xem xét khóa ghép khi có nhiều đợt. | `R07` |
| `survey_version` | Phiên bản phiếu và quy tắc điều hướng. | `v1` |
| `used_service` | Điều kiện Q0 xác định việc Q1 có áp dụng không. | `yes` |
| `q1_eligible` | Cờ dẫn xuất theo định nghĩa phiên bản phiếu. | `TRUE` |
| `q1_was_shown` | Sự kiện Q1 thực sự được hiển thị, nếu công cụ đo được đáng tin. | `TRUE` |
| `q1_score` | Điểm 1–5 khi trả lời hợp lệ; nếu thiếu lưu `NA`. | `NA` |
| `q1_status` | Trạng thái nhận diện có căn cứ. | `data_lost` |
| `event_id` / `server_ack` / `error_code` | Chứng cứ kỹ thuật dùng đối soát sự cố và trùng sự kiện. | Mã sự kiện nội bộ |
| `recorded_at`, `extracted_at` | Thời điểm lưu/đọc và mốc hoàn tất dữ liệu. | Timestamp có múi giờ |

**Không cần thu thập dữ liệu cá nhân không liên quan** chỉ để phân loại tình trạng thiếu câu trả lời. Các log có thể chứa dữ liệu nhạy cảm; chỉ truy cập trong phạm vi được phép, có thời hạn lưu giữ và kiểm soát quyền phù hợp.

### 6.1. Bộ mã trạng thái đề xuất

| Mã | Khi nào dùng? | Có điểm? | Có được xem là trả lời Q1? |
|:--|:--|:--|:--|
| `answered` | Người đủ điều kiện cung cấp điểm hợp lệ. | Có | Có |
| `skip_logic` | Câu hỏi không áp dụng theo điều hướng hợp lệ. | Không | Không; **loại khỏi mẫu số đủ điều kiện** |
| `refused` | Đủ điều kiện, từ chối có tín hiệu chủ động. | Không | Không |
| `data_lost` | Đủ điều kiện, có bằng chứng sự cố làm mất dữ liệu. | Không | Không |
| `unclassified_missing` | Đủ điều kiện, không có điểm và chưa biết nguyên nhân. | Không | Không; cần điều tra |
| `routing_error` | Đủ điều kiện nhưng Q1 không được hiển thị/được hỏi do lỗi. | Không | Không; lỗi vận hành |

Hai mã cuối **không xuất hiện trong 12 phiếu mẫu**, nhưng rất quan trọng trong quy trình thật. Nếu hệ thống thiếu chứng cứ phân biệt từ chối với lỗi mạng, hãy **chọn nhãn chưa xác định**, không tạo độ chính xác giả.

### 6.2. Vì sao không dùng 0, -9, 99 cho mọi tình trạng?

`0` không thuộc thang 1–5 nhưng vẫn có thể bị đưa nhầm vào phép tính trung bình. Các mã `-9`, `98`, `99` có thể là quy ước hợp lệ **nếu có từ điển dữ liệu**, song khi trộn vào cột số rất dễ làm sai thống kê. Cách an toàn hơn cho phân tích:

- Cột `q1_score` chỉ chứa điểm hợp lệ hoặc giá trị thiếu của kiểu phù hợp;
- Cột `q1_status` chứa **lý do**;
- Nếu nguồn dùng sentinel số, chuyển sang trạng thái theo **quy tắc nguồn xác nhận** trước khi tính toán;
- Giữ bản dữ liệu gốc và lịch sử chuẩn hóa để có thể tái chạy.

## 7. Python/pandas: phân loại, đối soát và tính KPI

Đoạn mã sau tạo đúng **12 phiếu minh họa** trong bộ nhớ, không cần tệp ngoài và không sử dụng dữ liệu cá nhân thực. Đây là mã để **người học thực hành**, chưa được tuyên bố chạy trong một hệ thống sản xuất.

```python
import pandas as pd
from math import isclose

# Một dòng = một phiếu. Trạng thái data_lost được giả định
# đã có bằng chứng log của hệ thống ở R07 và R08.
rows = [
    ("R01", "yes", 5, "answered"),
    ("R02", "yes", 4, "answered"),
    ("R03", "yes", 4, "answered"),
    ("R04", "yes", 3, "answered"),
    ("R05", "yes", 2, "answered"),
    ("R06", "yes", None, "refused"),
    ("R07", "yes", None, "data_lost"),
    ("R08", "yes", None, "data_lost"),
    ("R09", "no", None, "skip_logic"),
    ("R10", "no", None, "skip_logic"),
    ("R11", "no", None, "skip_logic"),
    ("R12", "no", None, "skip_logic"),
]
df = pd.DataFrame(
    rows,
    columns=[
        "respondent_id", "used_service",
        "satisfaction_score", "q1_status"
    ]
)
df["satisfaction_score"] = pd.to_numeric(
    df["satisfaction_score"], errors="raise"
)

# 1. Kiểm tra cấu trúc và khóa.
assert len(df) == 12
assert df["respondent_id"].is_unique
assert df["used_service"].isin(["yes", "no"]).all()
allowed = {"answered", "refused", "data_lost", "skip_logic"}
assert df["q1_status"].isin(allowed).all()

# 2. Đủ điều kiện do Q0 quyết định; không suy từ việc điểm có NA.
df["q1_eligible"] = df["used_service"].eq("yes")
assert int(df["q1_eligible"].sum()) == 8
assert int((~df["q1_eligible"]).sum()) == 4
assert df.loc[
    ~df["q1_eligible"], "q1_status"
].eq("skip_logic").all()
assert df.loc[
    df["q1_eligible"], "q1_status"
].ne("skip_logic").all()

# 3. Trạng thái answered đúng khi và chỉ khi có điểm hợp lệ.
answered = df["q1_status"].eq("answered")
assert (answered == df["satisfaction_score"].notna()).all()
assert df.loc[answered, "satisfaction_score"].isin(
    [1, 2, 3, 4, 5]
).all()

# 4. Phân rã trạng thái và các mẫu số.
counts = df["q1_status"].value_counts().to_dict()
assert counts == {
    "answered": 5,
    "skip_logic": 4,
    "data_lost": 2,
    "refused": 1,
}
eligible_n = int(df["q1_eligible"].sum())
answered_n = int(answered.sum())
refused_n = int(df["q1_status"].eq("refused").sum())
lost_n = int(df["q1_status"].eq("data_lost").sum())
skip_n = int(df["q1_status"].eq("skip_logic").sum())
assert answered_n + refused_n + lost_n == eligible_n
assert eligible_n + skip_n == len(df)

valid_item_rate = answered_n / eligible_n
refusal_rate = refused_n / eligible_n
loss_rate = lost_n / eligible_n
eligible_missing_rate = (refused_n + lost_n) / eligible_n
all_blank_rate = df["satisfaction_score"].isna().mean()

assert isclose(valid_item_rate, 0.625)
assert isclose(refusal_rate, 0.125)
assert isclose(loss_rate, 0.25)
assert isclose(eligible_missing_rate, 0.375)
assert isclose(all_blank_rate, 7 / 12)
assert isclose(valid_item_rate + refusal_rate + loss_rate, 1.0)

# 5. Chỉ tiêu hài lòng ở 5 người có điểm.
scores = df.loc[answered, "satisfaction_score"]
assert int(scores.sum()) == 18
assert isclose(scores.mean(), 3.6)
positive_n = int(scores.ge(4).sum())
assert positive_n == 3
positive_observed_rate = positive_n / answered_n
assert isclose(positive_observed_rate, 0.60)

# 6. Giới hạn khi 3 điểm của người đủ điều kiện vẫn chưa biết.
unobserved_eligible_n = eligible_n - answered_n
mean_lower = (scores.sum() + 1 * unobserved_eligible_n) / eligible_n
mean_upper = (scores.sum() + 5 * unobserved_eligible_n) / eligible_n
positive_lower = positive_n / eligible_n
positive_upper = (positive_n + unobserved_eligible_n) / eligible_n
assert isclose(mean_lower, 2.625)
assert isclose(mean_upper, 4.125)
assert isclose(positive_lower, 0.375)
assert isclose(positive_upper, 0.75)

print("Phân rã trạng thái Q1:", counts)
print(f"Đủ điều kiện Q1: {eligible_n} / {len(df)}")
print(f"Có điểm / eligible: {valid_item_rate:.2%}")
print(f"Từ chối / eligible: {refusal_rate:.2%}")
print(f"Thất lạc / eligible: {loss_rate:.2%}")
print(f"Tất cả ô trống / mọi phiếu: {all_blank_rate:.2%}")
print(f"Điểm trung bình trong người trả lời: {scores.mean():.2f}")
print(f"Tích cực trong người trả lời: {positive_observed_rate:.2%}")
print(f"Cận trung bình đủ điều kiện: [{mean_lower:.3f}, {mean_upper:.3f}]")
print(f"Cận tích cực đủ điều kiện: [{positive_lower:.2%}, {positive_upper:.2%}]")
```

### 7.1. Điều cần hiểu khi đọc mã

- `isna()` chỉ phát hiện ô trống; **không cho biết nguyên nhân**. Phải dùng thêm `used_service`, `q1_status` và chứng cứ ngoài bảng khi cần.
- `q1_eligible` được dẫn xuất từ Q0, không dựa vào việc Q1 có điểm. Nếu dựa vào `notna(score)` để quyết định ai “đủ điều kiện”, **mọi người từ chối và dữ liệu thất lạc sẽ bị loại sai khỏi mẫu số**.
- `answered` có điểm hợp lệ, còn `skip_logic`, `refused` và `data_lost` đều không có điểm trong mẫu này. Điều kiện **“khi và chỉ khi”** giúp phát hiện bản ghi vừa có điểm vừa được gắn trạng thái thiếu.
- Trước khi tính trung bình, `scores` chỉ chọn những người có câu trả lời hợp lệ. Kết luận vẫn giới hạn ở **người có điểm**, không tự suy rộng sang người đủ điều kiện.
- Nếu có trạng thái chưa phân loại hoặc `routing_error` trong dữ liệu thực, cần **mở rộng tập mã hợp lệ và quy tắc đối soát**, không âm thầm chuyển thành `refused`.

### 7.2. Phác thảo tương đương bằng R

Đoạn dưới dùng **base R**, cùng bộ dữ liệu minh họa:

```r
survey <- data.frame(
  respondent_id = sprintf("R%02d", 1:12),
  used_service = c(rep("yes", 8), rep("no", 4)),
  q1_score = c(5, 4, 4, 3, 2, rep(NA_real_, 7)),
  q1_status = c(
    rep("answered", 5),
    "refused", "data_lost", "data_lost",
    rep("skip_logic", 4)
  )
)

survey$q1_eligible <- survey$used_service == "yes"
stopifnot(
  nrow(survey) == 12L,
  anyDuplicated(survey$respondent_id) == 0L,
  sum(survey$q1_eligible) == 8L,
  sum(survey$q1_status == "skip_logic") == 4L,
  identical(
    survey$q1_status == "answered",
    !is.na(survey$q1_score)
  )
)

answered_scores <- survey$q1_score[survey$q1_status == "answered"]
stopifnot(
  length(answered_scores) == 5L,
  sum(answered_scores) == 18,
  mean(answered_scores) == 3.6,
  sum(answered_scores >= 4) == 3L
)

cat("Tỷ lệ có điểm:", 5/8, "\n")
cat("Tỷ lệ từ chối:", 1/8, "\n")
cat("Tỷ lệ mất kỹ thuật:", 2/8, "\n")
cat("Trung bình đã quan sát:", mean(answered_scores), "\n")
```

Mã R/Python ở đây là **minh họa cách đối soát**, không phải phép đo thực tế hay khẳng định đã chạy kiểm thử trong môi trường dự án.

## 8. Kiểm tra dấu vết để phân biệt nguyên nhân thiếu

Trong một khảo sát thật, chỉ có bảng `respondent_id, q1_score` thường **chưa đủ**. Hãy kiểm tra các sự kiện được hệ thống ghi nhận, theo quyền truy cập phù hợp:

| Dấu vết | Trường hợp skip theo điều kiện | Từ chối | Dữ liệu thất lạc |
|:--|:--|:--|:--|
| Quy tắc phiên bản phiếu | Q0 = `no` → không hỏi Q1. | Q0 = `yes` → hỏi Q1. | Q0 = `yes` → hỏi Q1. |
| Sự kiện hiển thị Q1 | Thông thường không xuất hiện; phải phù hợp với routing. | Có bằng chứng câu hỏi đã được hiển thị/đặt ra. | Có thể đã hiển thị; cần đối soát log sự kiện. |
| Hành vi ghi nhận | Không có sự kiện trả lời vì **không hỏi**. | Có mã chọn “không muốn trả lời” hoặc bản ghi từ chối hợp lệ. | Có lỗi lưu/đồng bộ/ack hoặc bằng chứng dữ liệu thiếu ở pipeline. |
| Điểm Q1 trong bảng phân tích | `NA` | `NA` | `NA` |
| Hành động ưu tiên | Xác nhận routing và giữ skip ra khỏi mẫu số. | Xem cách hỏi, tính tự nguyện, độ nhạy của câu hỏi. | Tìm lỗi thiết bị/phiên bản/batch và phục hồi dữ liệu nếu có thể. |

Một ví dụ **giả định** của chuỗi sự kiện cần đối soát:

```text
R07:
  Q0 saved: yes
  Q1 displayed: true
  Q1 submit event: present
  server acknowledgement: failed
  analytic field Q1: missing
  --> data_lost, nếu log và ID sự kiện đã đối chiếu xác thực.

R06:
  Q0 saved: yes
  Q1 displayed: true
  explicit "Prefer not to answer": selected
  --> refused.

R09:
  Q0 saved: no
  Q1 displayed: false theo survey_version=v1
  --> skip_logic.
```

**Đặc biệt:** log “Q1 displayed” nhưng không có sự kiện gửi **không chứng minh** “refused”. Người tham gia có thể mất kết nối, thoát khảo sát, chưa nhìn thấy nội dung hoặc gặp lỗi thao tác. Nếu chỉ biết hành trình bị đứt, có thể ghi `breakoff` hoặc `unclassified_missing` theo quy tắc đã thống nhất.

### 8.1. Phân biệt item nonresponse và unit nonresponse

- **Item nonresponse:** đã có một phiếu/người trong tập, nhưng thiếu câu hỏi **đáng lẽ được hỏi**. `refused` ở R06 là ví dụ; `data_lost` cũng tạo thiếu giá trị ở cấp câu, nhưng nguyên nhân là lỗi kỹ thuật và cần tách.
- **Unit nonresponse:** người thuộc mẫu mời **không cung cấp phiếu khảo sát hợp lệ nào**. Họ có thể **không xuất hiện** trong bảng 12 phiếu, nên không thể tính tỷ lệ phản hồi toàn khảo sát chỉ từ bảng Q1.
- **Breakoff/partial interview:** người tham gia bắt đầu nhưng dừng giữa chừng. Cần biết câu hỏi nào thực sự đủ điều kiện và được hiển thị trước khi gắn trạng thái; không gọi tất cả câu chưa đến là `refused`.
- **Structural missing:** câu hỏi không phù hợp do logic khảo sát. Đây **không phải** item nonresponse và không nên đưa vào tỷ lệ thiếu của câu hỏi trong người đủ điều kiện.

Nếu doanh nghiệp mời 100 khách nhưng chỉ có 12 phiếu được ghi nhận, thì **12/100** có thể liên quan tỷ lệ tham gia hoặc hoàn thành tùy định nghĩa và quy trình; **5/8** trong bài vẫn chỉ là tỷ lệ có điểm Q1 **trong tám người đã đủ điều kiện ở các phiếu ghi nhận**. Hai chỉ tiêu không thể thay nhau.

## 9. Phân tích độ nhạy và xử lý dữ liệu thiếu có trách nhiệm

### 9.1. Các loại thiếu không nên xử lý như nhau

| Loại | Cách tiếp cận ban đầu | Không nên làm |
|:--|:--|:--|
| `skip_logic` | Giữ trạng thái `not applicable`, không có điểm; tính KPI trên đúng người đủ điều kiện. | Điền 0 hoặc ép trả lời Q1 cho người không dùng dịch vụ. |
| `refused` | Tôn trọng lựa chọn, đo tỷ lệ theo nhóm; xem lại tính nhạy cảm/ngôn ngữ câu hỏi nếu phù hợp. | Tự suy rằng người từ chối có điểm thấp hoặc gán điểm trung bình không ghi nhãn. |
| `data_lost` | Ưu tiên khôi phục từ nguồn/log/bản sao có quyền; sửa pipeline và theo dõi batch lỗi. | Coi lỗi kỹ thuật là hành vi từ chối, xóa dòng để đạt tỷ lệ đẹp. |
| `unclassified_missing` | Ghi nhận không xác định, tìm thông tin trạng thái và nguồn. | Đoán nguyên nhân từ trường điểm trống. |
| `routing_error` | Sửa logic hiển thị, kiểm tra ảnh hưởng theo phiên bản, cân nhắc khảo sát lại nếu được phép. | Đánh dấu skip hợp lệ khi người đủ điều kiện thực ra chưa được hỏi. |

### 9.2. Khi nào được cân nhắc mô hình hóa/điền khuyết?

Nếu mục tiêu là **ước lượng điểm hài lòng của tất cả người đủ điều kiện**, nhà phân tích có thể cân nhắc:

- Báo rõ **thống kê trên những người có điểm** như mục 4 và kèm tỷ lệ thiếu theo nguyên nhân;
- Tính **cận/kịch bản độ nhạy** như mục 5 khi không đủ bằng chứng nhận diện cơ chế thiếu;
- Đối soát một phần điểm kỹ thuật bị thất lạc nếu hệ thống có khả năng phục hồi đúng dữ liệu gốc;
- Dùng mô hình/điền khuyết theo các biến đã biết (thiết bị, phiên bản, hành vi trước khảo sát…) khi có giả định và thiết kế phù hợp, tách **giá trị ước lượng** khỏi trả lời thực;
- Thực hiện khảo sát bổ sung hoặc đối chiếu với nguồn độc lập nếu mục tiêu quản trị quan trọng.

Không có cách điền khuyết nào được phép biến bốn người `skip_logic` thành người đã sử dụng dịch vụ. Nếu một trạng thái thiếu tập trung ở thiết bị hoặc phiên bản ứng dụng gây lỗi, thiếu có thể **không ngẫu nhiên so với KPI**. Cần xem cơ chế thu thập, không chỉ so trung bình.

### 9.3. Ví dụ khôi phục hai giá trị thất lạc (kịch bản riêng)

Giả sử **sau khi đối soát thành công**, hệ thống khôi phục được điểm thật của R07 là **5** và R08 là **1**, còn R06 vẫn từ chối. Đây là **kịch bản hậu kiểm độc lập**, không phải dữ liệu ban đầu.

```text
Số điểm hợp lệ mới = 5 + 2 = 7.
Tổng điểm mới = 18 + 5 + 1 = 24.
Trung bình mới trong người có điểm = 24/7 ≈ 3,43.

Số người đánh giá tích cực mới = 3 + 1 = 4.
Tỷ lệ tích cực trong người có điểm = 4/7 ≈ 57,14%.
Tỷ lệ có điểm Q1 trong người đủ điều kiện = 7/8 = 87,50%.
```

Sự thay đổi từ **3,60** xuống **3,43** cho thấy **phục hồi dữ liệu thật** có thể đổi kết quả mà không cần gán giá trị dự đoán. Khi báo cáo hai lần tính, phải gắn **phiên bản snapshot**, thời điểm phục hồi, danh sách bản ghi được sửa và giải thích rằng đây là số liệu **sau đối soát**.

## 10. Quy trình kiểm soát chất lượng khảo sát

1. **Chốt câu hỏi nghiên cứu, tổng thể và grain:** người dùng dịch vụ, người nhận phiếu, hay tất cả khách? Một người một phiếu hay nhiều lần theo thời gian?
2. **Lưu phiên bản phiếu và sơ đồ điều hướng:** điều kiện Q0 nào mở Q1? Có biến thể A/B hoặc câu hỏi phụ khác phiên bản không?
3. **Lập danh mục trạng thái riêng cho mỗi câu:** `answered`, `skip_logic`, `refused`, `data_lost`, `routing_error`, `unclassified_missing`… với chứng cứ cần thiết.
4. **Kiểm tra tính duy nhất và logic:** ID phiếu, Q0 hợp lệ, điểm Q1 nằm trong 1–5, không có “điểm và trạng thái không có điểm” cùng lúc.
5. **Đối soát người đủ điều kiện:** số `yes` bằng tổng các trạng thái Q1 **đáng lẽ được hỏi**; số `no` bằng `skip_logic` trong phiên bản phiếu của bài.
6. **Tách ba cấp báo cáo:** số phiếu gốc; chất lượng thu thập trong người đủ điều kiện; KPI hài lòng của người có điểm.
7. **Điều tra nguyên nhân missing:** kiểm tra sự kiện hiển thị, lựa chọn từ chối, lỗi đồng bộ, batch, phiên bản và thời điểm hoàn tất dữ liệu, không suy đoán từ `NA`.
8. **Cân nhắc thiên lệch và độ nhạy:** người từ chối, người bị lỗi kỹ thuật và người có điểm có thể khác nhau; nêu hạn chế khi suy rộng.
9. **Khắc phục theo đúng loại:** sửa routing/batch, thiết kế lại câu hỏi khi phù hợp, bổ sung khảo sát có sự đồng ý và quyền truy cập hợp lệ.
10. **Ghi dấu vết tái chạy:** mã phân loại, ngưỡng KPI, số dòng trước/sau, snapshot, ngày chốt, các ngoại lệ chưa giải quyết và thay đổi do khôi phục dữ liệu.

### Khi viết báo cáo gửi lãnh đạo

Một cách diễn đạt có căn cứ trong **bộ dữ liệu mẫu** là:

> Trong 12 phiếu, có 8 người cho biết đã sử dụng dịch vụ và do đó đủ điều kiện trả lời mức hài lòng. Có 5 người cung cấp điểm hợp lệ (62,50% của số đủ điều kiện), 1 người từ chối (12,50%) và 2 trường hợp mất dữ liệu do lỗi kỹ thuật đã xác minh (25,00%). Bốn người không sử dụng dịch vụ được bỏ qua Q1 hợp lệ. Điểm trung bình trong 5 người có điểm là 3,60/5; chưa thể coi đây là điểm trung bình của tất cả 8 người dùng dịch vụ.

Báo cáo như vậy **tách chất lượng đo lường khỏi mức độ hài lòng**, không quy trách nhiệm sai cho người được khảo sát và cho phép đội vận hành tập trung sửa **hai trường hợp kỹ thuật**.

## 11. Bài tập tự kiểm tra

**Tình huống độc lập:** nhóm nghiên cứu hỏi 15 người về trải nghiệm sử dụng một tính năng trong tháng 12/2026. Chỉ ai trả lời **Đã dùng tính năng** mới được hỏi điểm hài lòng 1–5. Mỗi người có một phiếu hợp lệ, không có ID trùng. Dữ liệu được tổng hợp:

| Trạng thái câu điểm hài lòng | Số người | Thông tin thêm |
|:--|--:|:--|
| Có điểm hợp lệ | **6** | Điểm lần lượt: **5, 4, 4, 3, 2, 2** |
| Chủ động từ chối | **2** | Đều đã dùng tính năng, có lựa chọn từ chối rõ ràng |
| Thất lạc kỹ thuật | **1** | Đã dùng, log xác minh lỗi đồng bộ |
| Bỏ qua hợp lệ | **6** | Đều chưa dùng tính năng |

**Yêu cầu (tự làm trước khi xem đáp án):**

1. Có bao nhiêu người **đủ điều kiện** trả lời câu điểm? Kiểm tra tổng trạng thái có bằng 15 không.
2. Tính tỷ lệ có điểm, tỷ lệ từ chối, tỷ lệ thất lạc và tổng tỷ lệ thiếu **trong người đủ điều kiện**.
3. Có bao nhiêu ô điểm trống trong **toàn bộ 15 phiếu**? Vì sao tỷ lệ này không được gọi là tỷ lệ từ chối?
4. Tính điểm trung bình và tỷ lệ đánh giá tích cực (điểm ≥ 4) **trong người có điểm**.
5. Nếu chưa biết điểm của ba người đủ điều kiện không có câu trả lời, hãy đưa ra **cận thấp và cao** cho trung bình điểm và tỷ lệ tích cực của **toàn bộ người đủ điều kiện**; giả định mỗi điểm thật nằm trong [1,5].
6. Nếu xuất dữ liệu chỉ còn `respondent_id` và `score`, không có câu điều kiện/log, có đủ căn cứ tách 9 ô trống thành bỏ qua, từ chối và thất lạc không?

### Đáp án tự đối chiếu

**1. Mẫu số đúng:**

```text
Đủ điều kiện = 6 có điểm + 2 từ chối + 1 thất lạc = 9 người.
Bỏ qua hợp lệ = 6 người.
Tổng = 9 + 6 = 15 người.
```

**2. Chất lượng trả lời trong 9 người đủ điều kiện:**

- Có điểm: `6/9 = 66,67%`.
- Từ chối: `2/9 = 22,22%`.
- Thất lạc kỹ thuật: `1/9 = 11,11%`.
- Thiếu điểm dù đủ điều kiện: `(2+1)/9 = 3/9 = 33,33%`.

**3. Trống toàn phiếu:** `2+1+6 = 9` ô trống, tương đương `9/15 = 60%`. Chỉ **2** ô là từ chối; sáu ô skip hợp lệ và một ô mất kỹ thuật không phải từ chối.

**4. Điểm có thể mô tả:** tổng điểm `5+4+4+3+2+2 = 20`; trung bình `20/6 ≈ 3,33/5`. Có **3** điểm từ 4 trở lên, tỷ lệ tích cực trong người có điểm là `3/6 = 50,00%`.

**5. Cận cho 9 người đủ điều kiện:**

```text
Cận trung bình thấp = (20 + 3 × 1) / 9 = 23/9 ≈ 2,56.
Cận trung bình cao  = (20 + 3 × 5) / 9 = 35/9 ≈ 3,89.

Cận tỷ lệ tích cực thấp = 3/9 = 33,33%.
Cận tỷ lệ tích cực cao  = (3+3)/9 = 6/9 = 66,67%.
```

Các cận là giới hạn logic theo thang đo, **không phải khoảng tin cậy**.

**6. Không đủ chứng cứ.** Từ một ô `NA` duy nhất, không thể biết đó là skip theo Q0, từ chối có chủ ý hay lỗi kỹ thuật. Cần bảng Q0, survey version/điều kiện hiển thị, lựa chọn từ chối và log hoặc metadata thích hợp. Nếu không khôi phục được, phải ghi `unclassified_missing` và công bố giới hạn thay vì gán nguyên nhân tùy ý.

## 12. Checklist trước khi công bố kết quả khảo sát

- [ ] Đã xác định **tổng thể mục tiêu**, grain, một người/một phiếu hay nhiều đợt, và thời điểm chốt dữ liệu.
- [ ] Đã kiểm tra **sơ đồ điều hướng** của đúng phiên bản phiếu; biết Q1 được hỏi ai.
- [ ] Đã lưu **điểm gốc và mã trạng thái riêng**, không dùng một sentinel số cho mọi nguyên nhân thiếu.
- [ ] Đã phân biệt **skip hợp lệ**, **từ chối có bằng chứng**, **thất lạc kỹ thuật có bằng chứng** và **chưa xác định**.
- [ ] Đã đối soát tổng: **đủ điều kiện + skip hợp lệ = toàn bộ phiếu**; answered + các trạng thái thiếu ở người đủ điều kiện = eligible.
- [ ] Đã kiểm tra **các trạng thái mâu thuẫn** và lỗi routing, khóa phiếu trùng, điểm ngoài miền 1–5.
- [ ] Đã báo mẫu số của **tỷ lệ có điểm**, **tỷ lệ từ chối**, **tỷ lệ mất kỹ thuật** và **tỷ lệ hài lòng** một cách tách bạch.
- [ ] Đã xem xét thiên lệch từ người không có điểm và **không suy rộng tùy tiện** từ người trả lời ra mọi người đủ điều kiện.
- [ ] Đã có hành động xử lý khác nhau cho **thiết kế câu hỏi**, **chất lượng hệ thống** và **thu thập bổ sung**.
- [ ] Đã giữ **snapshot, phiên bản phiếu, mã phân loại và nhật ký phục hồi** để có thể tái chạy.

**Ghi nhớ:** `skip_logic` nghĩa là câu hỏi **không áp dụng và không nên được hỏi**; `refused` nghĩa là người **đã có cơ hội trả lời nhưng chủ động từ chối**; `data_lost` nghĩa là hệ thống **không giữ được dữ liệu đáng lẽ phải có**, khi có chứng cứ phù hợp. Ba loại này **không có cùng mẫu số, nguyên nhân hay cách khắc phục**. Trong DATA_ANALYTICS, phân biệt chúng là điều kiện để các chỉ số khảo sát có ý nghĩa, có khả năng kiểm tra lại và đủ cơ sở cho phân tích, kiểm định, phân khúc hay khuyến nghị tiếp theo.
