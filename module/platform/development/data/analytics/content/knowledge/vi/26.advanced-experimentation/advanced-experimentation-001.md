# Phân tầng và chia khối trước khi ngẫu nhiên hóa để cân bằng nhóm

## Mục tiêu học tập

Trong chương **Thử nghiệm nâng cao** của module **DATA_ANALYTICS**, một câu hỏi rất thực tế xuất hiện trước khi bắt đầu A/B test: **“Nếu người dùng mới và người dùng quay lại khác nhau rất nhiều, làm sao để hai nhóm control và treatment có cơ cấu gần giống nhau ngay từ khâu phân bổ?”**

Ngẫu nhiên hóa đơn giản thường tạo ra hai nhóm tương đương **theo kỳ vọng** khi lặp lại quy trình nhiều lần. Tuy nhiên, trong **một lần thử nghiệm cụ thể**, đặc biệt với mẫu nhỏ hoặc phân khúc quan trọng, hai nhóm có thể tình cờ lệch về cấu trúc khách hàng. **Phân tầng (stratification)** và **chia khối ngẫu nhiên (blocked randomization)** là hai cách chủ động thiết kế cơ chế phân bổ **trước khi thấy outcome** để cải thiện tính cân bằng và đôi khi tăng độ chính xác.

Bài này giúp bạn:

1. Xác định **đơn vị randomization, mốc t0, estimand, biến phân tầng** và cách chọn các biến **đã biết trước can thiệp**.
2. Phân biệt **stratified randomization** với **permuted-block randomization**, và hiểu cách kết hợp hai kỹ thuật.
3. Thiết kế các **khối có tỷ lệ phân bổ chốt trước** và giải thích vì sao phải ngẫu nhiên hóa **thứ tự trong từng khối**.
4. Đối soát **allocation, cân bằng biến nền, sample ratio mismatch (SRM), overlap và dữ liệu bị loại**, không xem p-value cân bằng là giấy chứng nhận randomization đúng.
5. Tính **hiệu quả ITT theo tầng có trọng số** và khoảng bất định minh họa, gắn với quần thể đích và thiết kế ngẫu nhiên hóa.
6. Phân biệt **phân tầng trước gán**, **phân tích theo tầng**, **điều chỉnh sau gán** và **lọc theo biến hậu can thiệp**.
7. Nhận biết các bẫy: **tầng quá nhỏ, quá nhiều tầng, khối cuối chưa đủ, dự đoán được assignment, giao thoa giữa người dùng, lặp user_id và sai đơn vị phân tích**.
8. Thực hành bằng **Python/NumPy/pandas/SciPy** và **base R**, rồi chuyển kết quả thành khuyến nghị kinh doanh có căn cứ.

> **Toàn bộ người dùng, tỷ lệ và outcome trong bài là giả lập để học phương pháp.** Việc tạo một lịch phân nhóm và một bảng conversion minh họa không chứng minh bất kỳ tính năng sản phẩm thực tế nào có tác động. Các phép tính khoảng tin cậy cũng chỉ có ý nghĩa dưới giả định thống kê được nêu rõ. Không ghép các ví dụ độc lập trong bài thành một nghiên cứu chung.

## 1. Tình huống kinh doanh và hợp đồng thử nghiệm

Giả sử nền tảng cho thuê muốn đánh giá một giao diện **gợi ý khung giờ nhận hàng** mới. Giao diện xuất hiện khi một người dùng đủ điều kiện bắt đầu quy trình xác nhận booking.

Câu hỏi trước khi thử nghiệm:

> “Việc **được gán** giao diện gợi ý có làm tăng xác suất hoàn tất ít nhất một booking trong bảy ngày, so với giao diện hiện tại, trong tập người dùng đủ điều kiện không?”

Nhóm phân tích biết **người dùng mới và người dùng quay lại** thường có mức chuyển đổi khác nhau. **Kênh vào Web/App** cũng có thể liên hệ với khả năng hoàn tất booking. Vì vậy, nhóm cân nhắc dùng hai biến này để phân tầng trước randomization.

| Thành phần | Định nghĩa đã chốt trong ví dụ |
| --- | --- |
| **Đơn vị phân bổ** | Một **user_id** duy nhất, được gán một lần và giữ nhóm ổn định |
| **Population** | Người dùng đủ điều kiện, lần đầu tới bước xác nhận trong kỳ thử nghiệm |
| **t0** | Thời điểm ghi nhận người dùng đủ điều kiện và **gán nhóm** lần đầu |
| **Control (Z=0)** | Màn hình xác nhận hiện tại |
| **Treatment (Z=1)** | Màn hình xác nhận có gợi ý khung giờ |
| **Outcome chính** | **converted_7d=1** nếu có ≥1 booking hoàn tất trong bảy ngày kể từ t0; ngược lại bằng 0 sau khi đủ thời gian quan sát |
| **Randomization ratio** | **50% control / 50% treatment** trong mỗi tầng |
| **Biến phân tầng** | **lifecycle_at_t0** = New/Returning và **channel_at_t0** = Web/App |
| **Estimand chính** | **ITT risk difference** giữa được gán treatment và control, tính theo **điểm phần trăm (pp)** |
| **Guardrail** | Ví dụ: crash nghiêm trọng, tỷ lệ hủy, lỗi thanh toán, khiếu nại |
| **Phương án phân bổ** | Randomize **khối 4 người, gồm 2 control và 2 treatment**, riêng trong từng tầng |
| **Kế hoạch phân tích** | ITT; điều chỉnh cho các tầng đã dùng trong thiết kế, báo hiệu từng tầng và hiệu tổng có trọng số |

Trong bài, **biến phân tầng được xác định tại hoặc trước t0**, dựa trên dữ liệu có sẵn hợp lệ trước khi giao diện mới có thể ảnh hưởng hành vi.

### 1.1. “New” và “Returning” phải có nghĩa vận hành rõ

Ví dụ:

- **New:** chưa có booking hoàn tất trước t0 theo nguồn giao dịch đã được chuẩn hóa.
- **Returning:** đã có ít nhất một booking hoàn tất trước t0.
- **channel_at_t0:** kênh Web hoặc App của phiên đủ điều kiện đầu tiên tại t0.

Không được dùng biến **“đã booking sau khi nhìn thấy gợi ý”** để phân tầng, vì đó là biến hậu can thiệp. Nếu lịch sử booking chưa đồng bộ đủ, quy tắc phân tầng phải có phương án xử lý **Unknown** đã chốt trước; không âm thầm phân loại Unknown thành New.

### 1.2. Estimand intention-to-treat (ITT)

Đặt \(Z_i\in\{0,1\}\) là **assignment** được phân bổ ngẫu nhiên và \(Y_i(1),Y_i(0)\) là kết quả tiềm năng theo **trạng thái được gán**.

Với quần thể đích \(\mathcal P\):

\[
\boxed{
\tau_{\mathrm{ITT}}
=E_{\mathcal P}[Y_i(1)-Y_i(0)].
}
\]

Nếu một người được gán treatment nhưng lỗi kỹ thuật làm giao diện chưa hiển thị, họ **vẫn thuộc treatment trong ITT**. Việc chỉ phân tích những người đã thấy giao diện là **một tập được chọn sau randomization** và không tự giữ nguyên bảo đảm cân bằng.

Nếu muốn ước lượng tác động lên những người **thực sự nhận** giao diện, đó là **estimand khác**, cần giả định và thiết kế bổ sung. Không đổi estimand sau khi thấy kết quả.

## 2. Vì sao randomization đơn giản vẫn có thể tạo hai nhóm lệch nhau?

Với randomization 50/50 không ràng buộc, mỗi người có xác suất treatment bằng 0,5, độc lập theo quy tắc thiết kế. Nhưng **trong một mẫu hữu hạn**, số người New, Returning, App, Web trong hai arm không nhất thiết bằng nhau.

Ví dụ, ở một thử nghiệm nhỏ có 40 người:

- Nhóm control vô tình có nhiều người Returning.
- Nhóm treatment vô tình có nhiều người New.
- Returning có tỷ lệ booking nền cao hơn New.

Một chênh lệch conversion tổng thể có thể bị ảnh hưởng bởi **mất cân bằng ngẫu nhiên của biến tiên lượng mạnh**, dù assignment vẫn thực sự ngẫu nhiên.

**Randomization đúng** bảo đảm phân bổ theo xác suất thiết kế và cho phép suy luận dựa trên cơ chế ngẫu nhiên; nó **không bảo đảm** tất cả covariate quan sát trùng nhau ở từng lần chạy.

### 2.1. Phân tầng trước ngẫu nhiên hóa là gì?

**Stratified randomization**:

1. Xác định trước các biến nền có ý nghĩa.
2. Chia đơn vị đủ điều kiện thành **các tầng loại trừ nhau**.
3. **Randomize độc lập trong từng tầng**, theo tỷ lệ đã định.

Nếu dùng **lifecycle New/Returning** và **channel Web/App**, có bốn tầng:

\[
S\in\{
New{\times}Web,\ 
New{\times}App,\ 
Returning{\times}Web,\ 
Returning{\times}App
\}.
\]

Mỗi user_id phải thuộc **đúng một tầng tại t0**.

### 2.2. Chia khối trước khi gán là gì?

**Permuted-block randomization**:

- Trong mỗi khối có kích thước cố định \(b\), chốt số slot control/treatment.
- Tạo **một thứ tự ngẫu nhiên** cho các slot trong khối.
- Người đủ điều kiện đến lần lượt nhận slot kế tiếp.

Với tỷ lệ **1:1**, khối \(b=4\) có **2 control (C)** và **2 treatment (T)**. Có:

\[
\frac{4!}{2!\,2!}=\boxed{6}
\]

thứ tự phân nhóm khác nhau:

~~~text
C C T T
C T C T
C T T C
T C C T
T C T C
T T C C
~~~

Đây là **sáu chuỗi hợp lệ**, không phải sáu nghiên cứu khác nhau. Phải chọn thứ tự **ngẫu nhiên** từ các chuỗi hợp lệ, không dùng mãi chuỗi CCTT.

**Điểm khác nhau:** phân tầng xác định **“ai nằm trong nhóm thiết kế nào”**; block xác định **“lịch phân bổ trong nhóm đó cân bằng ra sao theo từng đoạn tuyển”**. Hai kỹ thuật có thể kết hợp.

### 2.3. Thiết kế kết hợp cho tình huống này

Trong mỗi tầng:

1. Hệ thống xác định tầng tại t0.
2. Lấy **slot kế tiếp** của lịch randomization cho tầng ấy.
3. Lưu assignment **bất biến** theo user_id.
4. Chỉ sau đó mới render giao diện tương ứng.
5. Ghi event **assignment**, **exposure** và **outcome** riêng biệt.

~~~mermaid
flowchart TD
  A["User đủ điều kiện tại t0"] --> B["Lấy X trước can thiệp"]
  B --> C["Xác định đúng một tầng"]
  C --> D["Lấy slot tiếp theo của block trong tầng"]
  D --> E["Lưu assignment C/T một lần theo user_id"]
  E --> F["Render control hoặc treatment"]
  F --> G["Theo dõi outcome và guardrail"]
  G --> H["Phân tích ITT theo assignment, có điều chỉnh tầng"]
~~~

**Không phân tầng bằng biến outcome, số lần tương tác với treatment, hoặc chính kết quả thử nghiệm.** Đó là selection sau randomization, có thể tạo bias.

## 3. Bộ dữ liệu thiết kế giả lập: 400 người, bốn tầng

Giả sử nhóm lên kế hoạch tuyển **400 user_id** đủ điều kiện với thành phần sau:

| Tầng s | Kích thước \(N_s\) | Tỷ trọng \(w_s=N_s/400\) | Control theo kế hoạch | Treatment theo kế hoạch | Khối size 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **New × Web** | **80** | **0,20** | **40** | **40** | **20 khối** |
| **New × App** | **120** | **0,30** | **60** | **60** | **30 khối** |
| **Returning × Web** | **100** | **0,25** | **50** | **50** | **25 khối** |
| **Returning × App** | **100** | **0,25** | **50** | **50** | **25 khối** |
| **Tổng** | **400** | **1,00** | **200** | **200** | **100 khối** |

Các số được thiết kế **chia hết cho 4** để ví dụ khép kín: sau mỗi khối đầy đủ, số control và treatment trong tầng bằng nhau.

**Trong thực tế không biết trước chính xác số người của từng tầng**. Một tầng có thể dừng giữa khối; số cuối cùng có thể lệch 1–2 slot và vẫn đúng lịch randomization. Không được thêm/bớt người dựa trên outcome để “sửa” số lượng cho đẹp.

### 3.1. Những ràng buộc ở cấp người dùng

- **user_id duy nhất** trong bảng assignment.
- **tầng đã xác định** trước khi gán.
- **mỗi user_id chỉ có một assignment** trong experiment_id đó.
- Khi người dùng quay lại hoặc dùng thiết bị khác, assignment phải được **truy xuất**, không randomize lại.
- Phiên bản của quy tắc tầng và thuật toán gán phải có audit.
- Nếu người dùng bị thiếu một biến nền, áp dụng **quy tắc fallback đã chốt**, không tự loại sau khi thấy conversion.

### 3.2. Nên dùng bao nhiêu biến phân tầng?

Không phải càng nhiều tầng càng tốt.

Nếu chia 2 trạng thái lifecycle × 2 kênh × 8 vùng × 5 hạng sản phẩm, số tầng có thể tới:

\[
2\times2\times8\times5=\boxed{160}.
\]

Với chỉ 400 user, nhiều tầng có rất ít hoặc không có quan sát; block khó đầy đủ, chẩn đoán thiếu thông tin và quản lý allocation phức tạp.

**Ưu tiên** vài biến trước can thiệp vừa **dự báo mạnh outcome**, vừa có ý nghĩa về tính công bằng/cơ cấu, được đo đáng tin và có đủ số lượng. Nếu có quá nhiều mức, cân nhắc nhóm lại theo quy tắc đã định, dùng randomization bất đối xứng phù hợp, hoặc **covariate-adaptive randomization/minimization** với phân tích và bảo vệ ngẫu nhiên được thiết kế riêng.

Minimization không đồng nghĩa với “luôn đưa người mới vào arm đang ít người nhất” một cách hoàn toàn xác định: phải đảm bảo **yếu tố ngẫu nhiên** phù hợp để tránh dự đoán hoặc thao túng gán.

## 4. Thiết kế block ngẫu nhiên: phân bổ thật, không chỉ cắt dữ liệu

**Không thể lấy dữ liệu đã thử nghiệm, chia thành từng nhóm bốn người và gọi là blocked randomization.** Block phải là một phần của cơ chế gán **trước khi outcome hình thành**.

### 4.1. Quy trình block size 4 trong từng tầng

Giả sử có bốn user đầu tiên của tầng New × Web. Một lịch hợp lệ được chọn ngẫu nhiên:

~~~text
Block 1: T C C T
           | | | |
arrival:   1 2 3 4
~~~

Khối kế tiếp có thể là một thứ tự khác, ví dụ CTTC.

Sau hai khối hoàn chỉnh:

- Đã gán 8 user của tầng.
- Có 4 control và 4 treatment.
- Nhưng **không bắt buộc** cứ sau 1, 2 hoặc 3 user thì số arm bằng nhau.

**Các khối cân bằng khi hoàn tất, không bảo đảm cân bằng ở mọi thời điểm.**

### 4.2. Vì sao phải ngẫu nhiên hóa thứ tự trong block?

Nếu luôn dùng chuỗi CCTT, người quan sát biết hai người đầu của mỗi khối nhận control và hai người sau nhận treatment. Khi có quyền **thay đổi thứ tự tuyển** hoặc trì hoãn người dùng, điều này tạo cơ hội thao túng assignment và **selection bias**.

Ngay cả với thứ tự được randomize trong khối 4, nếu nhân viên biết block size và các assignment trước, những slot cuối khối có thể **dự đoán được**.

Biện pháp bảo vệ:

- Dùng **dịch vụ randomization trung tâm** và không lộ lịch phân bổ trước.
- Quyền truy cập danh sách phân bổ được kiểm soát.
- Chỉ tiết lộ assignment **sau khi đã xác nhận eligibility**.
- Có thể dùng **kích thước khối biến thiên** (như 4/6), trộn theo kế hoạch đã định và che giấu block size trong các tình huống có rủi ro dự đoán.
- Ghi nguyên trạng thời điểm xác nhận eligibility và assignment để audit.

**Không tự coi “đã dùng RNG” là đủ chống thao túng** nếu actor kiểm soát thứ tự vào thử nghiệm và có thể suy đoán chuỗi phân bổ.

### 4.3. Khối 4 và tỷ lệ khác 50/50

Với tỷ lệ 2:1 (treatment:control), một khối 6 có thể chứa **4 treatment và 2 control**. Không được dùng khối 4 với 2/2 rồi gọi tỷ lệ 2:1.

Nếu các tầng có tỷ lệ phân bổ khác nhau hoặc dùng **response-adaptive randomization**, ước lượng ITT, weighting và suy luận phải theo đúng xác suất gán, không mặc định mọi người có probability=0,5.

## 5. Python: tạo lịch phân bổ theo tầng và block

Khối code sau **tự chứa**, dùng NumPy và pandas. Nó tạo **400 user_id giả lập** để minh họa quy trình randomize. Chưa có bất kỳ outcome nào trong bảng tại thời điểm gán.

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(20261215)

stratum_specs = [
    ("New", "Web", 80),
    ("New", "App", 120),
    ("Returning", "Web", 100),
    ("Returning", "App", 100),
]

rows = []

for lifecycle, channel, n_users in stratum_specs:
    assert n_users % 4 == 0

    # Một sequence ngẫu nhiên riêng cho mỗi block trong mỗi tầng.
    for block_index in range(n_users // 4):
        slots = np.array([0, 0, 1, 1])
        rng.shuffle(slots)

        for position, arm in enumerate(slots, start=1):
            rows.append({
                "user_id": f"U{len(rows)+1:04d}",
                "lifecycle_at_t0": lifecycle,
                "channel_at_t0": channel,
                "stratum": f"{lifecycle}_{channel}",
                "block_number": block_index + 1,
                "position_in_block": position,
                "assignment": int(arm),
            })

assignments = pd.DataFrame(rows)

assert len(assignments) == 400
assert assignments["user_id"].is_unique
assert assignments["assignment"].isin([0, 1]).all()
assert assignments["assignment"].sum() == 200

print(assignments.head(12))
print(pd.crosstab(
    assignments["stratum"],
    assignments["assignment"],
))
~~~

**Chú ý:** user_id ở ví dụ được tạo **cùng lúc với lịch phân bổ** chỉ nhằm mô phỏng đủ 400 lượt; thực tế hệ thống có user_id đến **theo thời gian**, nên phải cấp **slot kế tiếp** của khối tương ứng và lưu assignment **idempotent**.

### 5.1. Đối soát từng block đủ bốn người

~~~python
per_block = (
    assignments
    .groupby(["stratum", "block_number"])["assignment"]
    .agg(size="size", n_treatment="sum")
    .reset_index()
)

per_block["n_control"] = (
    per_block["size"] - per_block["n_treatment"]
)

assert len(per_block) == 100
assert per_block["size"].eq(4).all()
assert per_block["n_treatment"].eq(2).all()
assert per_block["n_control"].eq(2).all()

print(per_block.head())
~~~

### 5.2. Số assignment theo tầng có giống kế hoạch?

~~~python
allocation = (
    assignments
    .groupby(["stratum", "assignment"])
    .size()
    .unstack(fill_value=0)
    .rename(columns={0: "control", 1: "treatment"})
)

expected = {
    "New_Web": (40, 40),
    "New_App": (60, 60),
    "Returning_Web": (50, 50),
    "Returning_App": (50, 50),
}

for stratum, (n_c, n_t) in expected.items():
    assert int(allocation.loc[stratum, "control"]) == n_c
    assert int(allocation.loc[stratum, "treatment"]) == n_t

print(allocation)
~~~

Trong bộ dữ liệu này, allocation cân bằng **đúng theo thiết kế**. **Việc cột assignment cân bằng không tự bảo đảm sản phẩm đã render đúng hay outcome được thu đầy đủ**. Cần thêm chẩn đoán delivery và quality sau randomization.

### 5.3. Tạo lịch phân bổ không có nghĩa mô hình đã có tác động

Lịch assignment chỉ cung cấp **cơ chế gán**. Nó không có dữ liệu conversion, nên từ lịch này **không được tính effect, CI hay p-value**.

Phần kết quả ở các mục sau dùng **một bảng count giả lập riêng, được định nghĩa rõ**, nhằm luyện kỹ năng ước lượng theo tầng. Đó là **kết quả ví dụ do bài giảng đặt ra** chứ không phải output ngẫu nhiên của đoạn code sinh lịch ở mục này.

## 6. Cân bằng: kiểm tra điều gì sau khi gán?

Sau khi randomize, chẩn đoán có hai mục đích khác nhau:

1. **Audit tính đúng của assignment và pipeline**: có dấu hiệu gán sai, mất user, đổi arm, sai strata không?
2. **Mô tả mức cân bằng của các covariate trước treatment**: có chênh lệch mức độ lớn không, đặc biệt với những biến tiên lượng mạnh outcome?

Không nên dùng **“p-value kiểm tra các biến nền không significant”** làm giấy chứng nhận phân bổ đúng. Một randomization hợp lệ vẫn có thể tạo mất cân bằng do may rủi, và một pipeline sai có thể tạo các p-value lớn.

### 6.1. Bảng cân bằng theo tầng

Vì block 1:1 hoàn chỉnh, số lượng New/Returning và Web/App trong hai arm cân bằng đúng theo bảng kế hoạch. Nhưng cần kiểm tra:

- Số **assignment** theo arm và theo tầng.
- **Số người đủ điều kiện nhưng không được gán**, nếu có.
- **Một user_id có bao nhiêu assignment** và có đổi arm giữa phiên không.
- Tỷ lệ exposure thực sự, event logging và outcome maturity.
- Các biến **chưa dùng để phân tầng** nhưng đã đo trước t0, ví dụ tenure, region, thiết bị.
- Tỷ lệ missing của covariate theo arm.

Một thử nghiệm chỉ cân bằng theo New/Returning × App/Web **không bảo đảm cân bằng từng biến khác** trong từng tầng.

### 6.2. Standardized mean difference (SMD)

Với covariate X liên tục:

\[
SMD(X)=
\frac{\bar X_T-\bar X_C}
{\sqrt{(s_T^2+s_C^2)/2}}.
\]

- **SMD không thứ nguyên**.
- Dấu cho biết nhóm nào có mean lớn hơn.
- \(|SMD|<0{,}1\) thường là **ngưỡng thực hành để gợi ý chẩn đoán**, không phải bằng chứng thiết kế ngẫu nhiên hóa hoàn hảo.
- Với biến nhị phân có thể dùng cùng công thức cho indicator 0/1, nhưng phải nhất quán quy ước.

Trong randomization experiment, SMD chủ yếu giúp **mô tả và phát hiện sai lệch bất thường**; randomization không cần “tái cân bằng” theo outcome đã quan sát bằng cách xóa user tùy tiện.

### 6.3. Cân bằng dựa trên chênh tỷ lệ của nhóm được thiết kế

Ví dụ, ở mỗi tầng New × Web có:

\[
n_C=40,\quad n_T=40.
\]

Tỷ lệ thuộc New × Web trong toàn control:

\[
40/200=20\%.
\]

Tỷ lệ thuộc New × Web trong toàn treatment:

\[
40/200=20\%.
\]

Tương tự các tầng còn lại có cùng tỷ trọng trong hai arm. **Đây là một cân bằng cấu trúc do thiết kế**, không phải hậu quả tự nhiên của outcome hay bằng chứng không còn bias triển khai.

### 6.4. Cân bằng không sửa được nhiễu do post-randomization filtering

Nếu sau gán, người dùng treatment ít render hơn do crash, rồi analyst chỉ chọn **“người đã render”**, cơ cấu New/Returning, thiết bị và nhu cầu của các arm có thể thay đổi.

**Phân tích ITT bắt đầu từ assignment**, giữ những người đủ điều kiện theo quy tắc trước gán và outcome đã mature. Nếu cần phân tích ảnh hưởng của delivery không đầy đủ, đó là **estimand khác**, yêu cầu thiết kế/giả định riêng.

## 7. Kiểm tra Sample Ratio Mismatch (SRM)

**Sample Ratio Mismatch** là hiện tượng số đơn vị được quan sát theo nhóm khác đáng kể so với tỷ lệ gán dự kiến. Đây là **tín hiệu điều tra**, không tự chẩn đoán chính xác nguyên nhân.

### 7.1. Tính SRM ở đâu?

Nếu target 50/50, kiểm tra số **user_id đã được gán hợp lệ** ở ngay bước assignment, **trước khi lọc theo conversion hoặc render**.

Với 400 assignment, kỳ vọng:

\[
E_C=E_T=200.
\]

Quan sát trong ví dụ:

\[
O_C=O_T=200.
\]

Thống kê goodness-of-fit:

\[
\chi^2
=\frac{(O_C-E_C)^2}{E_C}
+\frac{(O_T-E_T)^2}{E_T}
=\boxed{0}.
\]

**Điều quan trọng:** ở **thiết kế block 4 hoàn chỉnh**, số 200/200 là **ràng buộc do thiết kế**. Phân phối null của kiểm định Pearson \(\chi^2_1\) với giả định **gán độc lập Bernoulli 50/50** không phải một mô hình chính xác cho quá trình đã cố định 2/2 trong mỗi block. Vì vậy, **không dùng p-value SRM Bernoulli của tổng arm như chứng chỉ hợp lệ cho blocked randomization**.

Trong thiết kế này, cần ưu tiên:

- Đối soát **mỗi block đủ bốn người** có chính xác 2/2.
- Đối soát các **block chưa đầy** theo lịch gán thực tế.
- Đối soát người đủ điều kiện, assignment, exposure và số người mature theo arm.
- Kiểm tra **tính bất biến user_id**, thứ tự cấp slot, và thay đổi feature flag.

### 7.2. Ví dụ giả định riêng: phát hiện assignment count bất thường

Giả sử hệ thống ghi nhận **200 control và 240 treatment** nhưng chương trình báo chỉ có **400 user duy nhất** đã gán. Đây là **mâu thuẫn kế toán** vì:

\[
200+240=440\ne400.
\]

Ưu tiên truy **trùng assignment, JOIN nhiều-nhiều hoặc snapshot đếm sai**, không phải chạy một kiểm định chi-square để kết luận “randomization vẫn ổn”.

Trong bài toán bị sai lệch mẫu sau gán, count assignment gốc có thể vẫn đúng 200/200 trong khi tập có conversion event chỉ chứa 180/190; điều đó **không tự là SRM gốc của randomization** và không nên lọc người để quay lại 200/200.

### 7.3. Code audit allocation gốc và block

~~~python
assignment_summary = (
    assignments
    .groupby(["stratum", "assignment"])
    .size()
    .unstack(fill_value=0)
)

assert (assignment_summary[0] == assignment_summary[1]).all()

# Mỗi user_id phải có đúng một assignment trong experiment.
assert assignments["user_id"].is_unique

# Mỗi khối phải có 2 control và 2 treatment.
block_audit = (
    assignments
    .groupby(["stratum", "block_number"])
    .agg(
        n=("assignment", "size"),
        n_treatment=("assignment", "sum")
    )
)

assert block_audit["n"].eq(4).all()
assert block_audit["n_treatment"].eq(2).all()

print("Allocation by stratum:")
print(assignment_summary)
print("Blocks passing audit:", len(block_audit))
~~~

Nếu có khối chưa đủ, không tự gắn lỗi cho thiết kế; cần xem **đúng slot đã cấp, thời điểm tạm dừng, eligible user tới sau**. Tránh tự điền dữ liệu giả để có block 2/2.

## 8. Bảng outcome giả lập: conversion theo từng tầng

**Đây là một bảng kết quả minh họa riêng** có cùng cấu trúc số người với 400 assignment ở mục 3, nhưng **không phải kết quả được sinh từ đoạn Python tạo lịch randomization**. Các số booking chuyển đổi được tác giả bài học đặt ra để luyện ước lượng và đối soát số học.

Giả sử bảy ngày quan sát đã hoàn tất, outcome nguồn giao dịch đáng tin và không có missing:

| Tầng | Control converted / n | Treatment converted / n | Tỷ lệ C | Tỷ lệ T | Hiệu T−C |
| --- | ---: | ---: | ---: | ---: | ---: |
| **New × Web** | **8/40** | **12/40** | 20% | 30% | **+10 pp** |
| **New × App** | **18/60** | **24/60** | 30% | 40% | **+10 pp** |
| **Returning × Web** | **20/50** | **25/50** | 40% | 50% | **+10 pp** |
| **Returning × App** | **25/50** | **30/50** | 50% | 60% | **+10 pp** |
| **Tổng** | **71/200** | **91/200** | **35,5%** | **45,5%** | **+10 pp** |

Kết quả mỗi tầng được định nghĩa từ **số user chuyển đổi**, không phải số booking. Nếu một user có 3 booking vẫn chỉ có **converted_7d=1**.

### 8.1. Hiệu ứng theo tầng

Với tầng \(s\):

\[
\widehat p_{1s}=\frac{Y_{1s}}{n_{1s}},
\qquad
\widehat p_{0s}=\frac{Y_{0s}}{n_{0s}},
\]

\[
\boxed{
\widehat\tau_s
=\widehat p_{1s}-\widehat p_{0s}.
}
\]

Ví dụ New × App:

\[
\widehat\tau_{New,App}
=\frac{24}{60}-\frac{18}{60}
=0{,}40-0{,}30
=\boxed{0{,}10=+10\text{ pp}}.
\]

Không được gọi +10 pp là **+10% tương đối**. Với control 30%, mức tăng tương đối là:

\[
(40\%-30\%)/30\%\approx33{,}33\%.
\]

Hiệu tuyệt đối và hiệu tương đối **khác nhau giữa tầng** dù một số con số tuyệt đối có thể giống.

### 8.2. Hiệu gộp đơn giản trong bảng cân bằng đúng tỷ lệ

Control có tổng:

\[
8+18+20+25=71.
\]

Treatment:

\[
12+24+25+30=91.
\]

Cỡ mẫu mỗi nhóm bằng 200, nên:

\[
\widehat p_T=91/200=45{,}5\%,
\]

\[
\widehat p_C=71/200=35{,}5\%.
\]

\[
\widehat\tau_{\mathrm{crude}}=45{,}5\%-35{,}5\%
=\boxed{+10\text{ pp}}.
\]

Ở đây crude bằng kết quả phân tầng **vì cơ cấu tầng của hai arm trùng nhau** (và trong bảng này mọi tầng có cùng +10 pp).

**Không suy rộng:** trong mọi thử nghiệm randomize có phân tầng thì crude effect lúc nào cũng bằng stratified effect. Nếu số block chưa hoàn tất, xác suất gán khác nhau, tỷ lệ nhận outcome khác nhau hoặc target weights khác phân phối mẫu, hai phép ước lượng có thể khác.

## 9. Phân tích theo tầng: trọng số, estimand và phép đối soát

Nếu các tầng có kích thước \(N_s\) và quần thể đích là chính 400 người dùng trong thử nghiệm, trọng số:

\[
\boxed{w_s=\frac{N_s}{N}},\qquad\sum_sw_s=1.
\]

Ở đây:

\[
(w_1,w_2,w_3,w_4)=(0{,}20,0{,}30,0{,}25,0{,}25).
\]

Một ước lượng **ITT risk difference chuẩn hóa theo tầng**:

\[
\boxed{
\widehat\tau_{\mathrm{strat}}
=\sum_s w_s(\widehat p_{1s}-\widehat p_{0s}).
}
\]

Với số liệu:

\[
\begin{aligned}
\widehat\tau_{\mathrm{strat}}
={}&0{,}20(0{,}10)+0{,}30(0{,}10)\\
&+0{,}25(0{,}10)+0{,}25(0{,}10)\\
={}&0{,}020+0{,}030+0{,}025+0{,}025\\
={}&\boxed{0{,}10=+10\text{ pp}}.
\end{aligned}
\]

### 9.1. Trọng số phải trả lời đúng câu hỏi

Ba loại trọng số có thể khác nhau:

- **Sample weights:** tỷ trọng tầng trong **tập 400 người** đã vào thử nghiệm.
- **Target population weights:** tỷ trọng tầng trong **quần thể triển khai tương lai** nếu muốn chuẩn hóa kết quả ra quần thể ấy.
- **Inverse probability weights:** trọng số liên quan xác suất chọn/được phân bổ, chỉ dùng khi có thiết kế và mục tiêu phù hợp.

**Không chọn trọng số sau khi thấy tầng nào có hiệu lớn nhất** để làm tổng hiệu hấp dẫn hơn.

Ví dụ nếu quần thể vận hành tương lai có 50% New × Web, 10% New × App, 20% Returning × Web, 20% Returning × App, cần giải thích **mục tiêu tổng quát hóa** và điều kiện hiệu theo tầng chuyển được sang quần thể mới. Những trọng số này không phải dữ liệu của ca 400 người được quan sát, và không nên âm thầm thay thế.

### 9.2. Estimand tổng thể và estimand theo tầng

Giả sử \(\tau_s=E[Y(1)-Y(0)\mid S=s]\).

Khi target population được mô tả bằng \(w_s\):

\[
\tau=\sum_s w_s\tau_s.
\]

Nếu hiệu khác nhau theo tầng, tổng hiệu **phụ thuộc trọng số**. Vì thế:

- Kết quả của nhóm **Returning × App** không tự là kết quả của cả sản phẩm.
- Không thể dùng **trung bình không trọng số của bốn tầng** nếu cỡ tầng khác nhau mà vẫn gọi là ITT trên 400 người.
- Không nhất thiết phải có hiệu cùng dấu ở mọi tầng để có một ITT tổng dương.

## 10. Khoảng bất định của hiệu phân tầng

Thiết kế randomization phải được phản ánh trong phân tích. Một cách **xấp xỉ minh họa** cho outcome Bernoulli với độc lập giữa người dùng và bốn tầng:

\[
\widehat{Var}(\widehat\tau_{\mathrm{strat}})
\approx
\sum_s w_s^2
\left[
\frac{\widehat p_{1s}(1-\widehat p_{1s})}{n_{1s}}
+
\frac{\widehat p_{0s}(1-\widehat p_{0s})}{n_{0s}}
\right].
\]

Đây là **plug-in Bernoulli variance** để luyện tính tay. Trong suy luận **dựa trên ngẫu nhiên hóa hữu hạn** của thiết kế block 2/2, phương sai chính xác phụ thuộc cơ chế gán, cấu trúc potential outcomes và covariance không quan sát; không nên trình bày công thức trên như variance estimator duy nhất hoặc luôn chính xác cho mọi blocked experiment.

### 10.1. Tính tay phương sai xấp xỉ

Bốn đóng góp của các tầng vào phương sai:

| Tầng | \(w_s\) | \(\widehat p_{0s}\) | \(\widehat p_{1s}\) | \(w_s^2[\cdots]\) |
| --- | ---: | ---: | ---: | ---: |
| New × Web | 0,20 | 0,20 | 0,30 | **0,0003700** |
| New × App | 0,30 | 0,30 | 0,40 | **0,0006750** |
| Returning × Web | 0,25 | 0,40 | 0,50 | **0,0006125** |
| Returning × App | 0,25 | 0,50 | 0,60 | **0,0006125** |
| **Tổng** | | | | **0,0022700** |

Vậy:

\[
SE_{\mathrm{strat}}
\approx\sqrt{0{,}00227}
\approx\boxed{0{,}04764=4{,}764\text{ pp}}.
\]

Khoảng Wald hai phía 95% minh họa:

\[
\widehat\tau_{\mathrm{strat}}
\pm1{,}96SE
\approx0{,}10\pm1{,}96(0{,}04764).
\]

\[
\boxed{CI_{95\%,\mathrm{approx}}\approx[+0{,}66;\,+19{,}34]\text{ pp}}.
\]

**Đây là khoảng xấp xỉ dựa trên số count giả định và giả định Bernoulli nêu trên**, không phải kết quả exact randomization inference, không bảo đảm hiệu ứng tương tự trên những nhóm hay thời kỳ khác.

### 10.2. So với ước lượng không phân tầng trên cùng 400 người

Với p_T=0,455 và p_C=0,355, sai số chuẩn Bernoulli không gộp:

\[
SE_{\mathrm{crude}}
\approx\sqrt{
\frac{0{,}455(1-0{,}455)}{200}
+
\frac{0{,}355(1-0{,}355)}{200}
}.
\]

\[
\approx\boxed{0{,}04883=4{,}883\text{ pp}}.
\]

Khoảng xấp xỉ tương ứng:

\[
[0{,}10-1{,}96(0{,}04883),\
0{,}10+1{,}96(0{,}04883)]
\]

\[
\approx\boxed{[+0{,}43;\,+19{,}57]\text{ pp}}.
\]

Trong bảng giả lập này, phân tích theo tầng cho khoảng **hơi hẹp hơn**. Không kết luận mọi thử nghiệm phân tầng đều tăng precision. Lợi ích phụ thuộc mức tiên lượng của strata, cỡ mẫu và cách ước lượng.

**Quan trọng:** khi **từng block gồm 2 C/2 T**, cần xem xét **variance estimator hoặc randomization test tôn trọng block thực sự** nếu nghiên cứu yêu cầu suy luận dựa vào thiết kế. Bảng minh họa trên đã gộp theo tầng và không giữ dữ liệu outcome theo từng block, nên **không thể tái tạo chính xác phép permutation trong block chỉ từ count tổng**.

### 10.3. Kiểm định, p-value và “phân tích theo đúng thiết kế”

Một phương pháp phù hợp có thể là:

- So chênh lệch tỷ lệ có điều chỉnh strata và sai số chuẩn phù hợp.
- Hồi quy tuyến tính xác suất (linear probability model) với **strata fixed effects** và inference thận trọng theo thiết kế.
- **Randomization inference** hoặc permutation test **chỉ hoán đổi assignment theo những mẫu phân bổ hợp lệ trong từng block**, nếu lưu full user-level outcomes và lịch block.
- Các mô hình khác nếu loại outcome và estimand đòi hỏi, với báo cáo rõ khác biệt estimand.

**Không hoán đổi assignment tự do trên toàn bộ 400 user** rồi gọi đó là randomization test của một thiết kế vốn chỉ cho phép 2/2 trong từng block.

**Không lấy p-value nhỏ làm bằng chứng không có lỗi gán, exposure hoặc missing outcome.** Tính hợp lệ dữ liệu là điều kiện trước suy luận.

## 11. Python: tính effect theo strata, variance và kết quả gộp

Khối sau **tự chứa**, chỉ dùng **bảng count đã chốt tại mục 8**, không giả vờ lấy outcome từ bảng assignment ở mục 5.

~~~python
import numpy as np
import pandas as pd

data = pd.DataFrame({
    "stratum": [
        "New_Web", "New_App",
        "Returning_Web", "Returning_App",
    ],
    "n_total": [80, 120, 100, 100],
    "n_control": [40, 60, 50, 50],
    "n_treatment": [40, 60, 50, 50],
    "converted_control": [8, 18, 20, 25],
    "converted_treatment": [12, 24, 25, 30],
})

assert data["stratum"].is_unique
assert len(data) == 4
assert data["n_total"].sum() == 400
assert (
    data["n_control"] + data["n_treatment"]
    == data["n_total"]
).all()
assert (data["converted_control"] <= data["n_control"]).all()
assert (data["converted_treatment"] <= data["n_treatment"]).all()
assert (data["converted_control"] >= 0).all()
assert (data["converted_treatment"] >= 0).all()

data["weight"] = data["n_total"] / data["n_total"].sum()
data["p_control"] = (
    data["converted_control"] / data["n_control"]
)
data["p_treatment"] = (
    data["converted_treatment"] / data["n_treatment"]
)
data["difference"] = data["p_treatment"] - data["p_control"]

data["variance_contribution"] = data["weight"]**2 * (
    data["p_treatment"] * (1-data["p_treatment"])
    / data["n_treatment"]
    + data["p_control"] * (1-data["p_control"])
    / data["n_control"]
)

strat_effect = np.sum(data["weight"] * data["difference"])
strat_se_approx = np.sqrt(data["variance_contribution"].sum())
strat_ci_approx = strat_effect + np.array([-1, 1])*1.96*strat_se_approx

# Unadjusted effect from all 400 assigned users.
total_n_t = int(data["n_treatment"].sum())
total_n_c = int(data["n_control"].sum())
total_y_t = int(data["converted_treatment"].sum())
total_y_c = int(data["converted_control"].sum())

crude_effect = total_y_t/total_n_t - total_y_c/total_n_c

print(data[[
    "stratum", "weight", "p_control",
    "p_treatment", "difference", "variance_contribution",
]].to_string(index=False))

print("Stratified ITT difference (pp):", 100*strat_effect)
print("Stratified approximate SE (pp):", 100*strat_se_approx)
print("Approximate 95% CI (pp):", 100*strat_ci_approx)
print("Unadjusted difference (pp):", 100*crude_effect)

assert (total_n_c, total_n_t) == (200, 200)
assert (total_y_c, total_y_t) == (71, 91)
assert np.isclose(strat_effect, 0.10)
assert np.isclose(crude_effect, 0.10)
assert np.isclose(data["variance_contribution"].sum(), 0.00227)
assert np.isclose(strat_se_approx, np.sqrt(0.00227))
~~~

### 11.1. Đổi đơn vị để viết báo cáo

Trong code, **0,10** là hiệu xác suất. Khi báo cáo:

\[
0{,}10\times100=\boxed{+10\text{ điểm phần trăm}}.
\]

Không dùng “+10%” nếu ý định là chênh tuyệt đối. Nếu muốn relative lift, cần tỷ lệ đối chứng làm mẫu số, và phải ghi rõ **relative to which baseline**.

### 11.2. Rủi ro của bảng aggregate

Bảng tổng count theo tầng **không đủ** để:

- Kiểm tra người bị gán nhiều lần.
- Kiểm tra đổi arm trong một block.
- Ước lượng variance theo block thực tế.
- Kiểm tra clock skew, cohort chưa đủ maturity.
- Xem các biến tiền kỳ chưa dùng phân tầng.
- Phát hiện spillover từ cửa hàng hoặc nhóm người dùng.

Trong nghiên cứu thật, phải lưu **user-level assignment và outcome**, đồng thời công bố bảng aggregate như một báo cáo dễ kiểm tra.

## 12. Trường hợp hai arm có cơ cấu tầng khác nhau: Simpson's paradox

Một lợi ích của phân tích có điều chỉnh strata là tránh để **khác biệt cơ cấu nhóm** chi phối so sánh aggregate.

**Đây là một ví dụ độc lập, không phải dữ liệu của 400 người ở mục 8.** Giả sử hai phân khúc **Low** và **High** có mức conversion nền rất khác nhau.

| Tầng | Treatment converted/n | Control converted/n | Treatment rate | Control rate |
| --- | ---: | ---: | ---: | ---: |
| **Low** | **20/80** | **4/20** | 25% | 20% |
| **High** | **13/20** | **48/80** | 65% | 60% |
| **Tổng** | **33/100** | **52/100** | 33% | 52% |

Trong mỗi tầng:

\[
\widehat\tau_{Low}=25\%-20\%=+5\text{ pp}.
\]

\[
\widehat\tau_{High}=65\%-60\%=+5\text{ pp}.
\]

Nhưng hiệu gộp thô:

\[
33\%-52\%=\boxed{-19\text{ pp}}.
\]

Tại sao? Nhóm treatment có nhiều người Low (80%) còn control có nhiều người High (80%), nên **khác biệt tỷ lệ nền** lấn át chênh lệch nội tầng.

Nếu target population muốn trọng số bằng nhau Low/High:

\[
\widehat\tau_{\mathrm{standardized}}
=0{,}5(5\text{ pp})+0{,}5(5\text{ pp})
=\boxed{+5\text{ pp}}.
\]

Đây là một biểu hiện của **Simpson's paradox / thay đổi thứ tự giữa phân tích gộp và phân tầng**.

### 12.1. Điều ví dụ này không chứng minh

- **Không** chứng minh rằng randomization theo block 1:1 đã được thực hiện; bảng có cơ cấu arm rất khác nhau.
- **Không** chứng minh 5 pp là tác động nhân quả, vì bảng có thể đến từ **dữ liệu quan sát bị confounding** hoặc lọc hậu can thiệp.
- **Không** được dùng tỷ lệ gộp thô khi target weights đã chốt và thực tế cho hai nhóm thành phần khác nhau.
- **Không** được sửa thiết kế sai bằng cách “chỉ điều chỉnh strata rồi cứ thế công bố causal effect” nếu nguồn mất cân bằng do bug không thể xác minh.

### 12.2. Code đối chiếu Simpson

~~~python
import pandas as pd
import numpy as np

simpson = pd.DataFrame({
    "stratum": ["Low", "High"],
    "n_t": [80, 20],
    "y_t": [20, 13],
    "n_c": [20, 80],
    "y_c": [4, 48],
    "target_weight": [0.5, 0.5],
})

simpson["p_t"] = simpson["y_t"]/simpson["n_t"]
simpson["p_c"] = simpson["y_c"]/simpson["n_c"]
simpson["difference"] = simpson["p_t"] - simpson["p_c"]

raw = (
    simpson["y_t"].sum()/simpson["n_t"].sum()
    - simpson["y_c"].sum()/simpson["n_c"].sum()
)

standardized = (
    simpson["target_weight"]*simpson["difference"]
).sum()

print("Raw difference (pp):", 100*raw)
print("Standardized difference (pp):", 100*standardized)

assert np.isclose(raw, -0.19)
assert np.isclose(standardized, 0.05)
~~~

## 13. Phân tầng, fixed effects, post-stratification và CUPED khác nhau ra sao?

### 13.1. Stratification trong thiết kế

**Được thực hiện trước khi phân nhóm**:

- Chốt biến X.
- Xác định các tầng.
- Randomize riêng trong mỗi tầng, có thể dùng khối.

Đây là **thuộc tính của cơ chế assignment**, không chỉ công thức phân tích.

### 13.2. Phân tích có điều chỉnh strata

**Được thực hiện sau khi đã có outcome**, nhưng **đúng theo các tầng đã chốt trước**:

- Tính hiệu nội tầng.
- Tổng hợp theo trọng số target.
- Chọn phương pháp sai số chuẩn phù hợp với randomization.

Đây là cách **tôn trọng thiết kế**. Nếu sau thử nghiệm mới chọn strata dựa trên nơi treatment “thắng”, cần coi đó là **khám phá** và xử lý multiple comparisons/selection bias.

### 13.3. Hồi quy với strata fixed effects

Một mô hình linear probability đơn giản:

\[
Y_i
=\alpha_{S(i)}
+\tau Z_i+\varepsilon_i.
\]

- \(\alpha_{S(i)}\): intercept riêng theo tầng.
- \(\tau\): hệ số treatment **chung** theo dạng tuyến tính.

Trong trường hợp tỷ lệ 1:1 và cấu trúc cân bằng phù hợp, hệ số treatment có thể liên hệ chặt với **trung bình có trọng số của chênh lệch nội tầng**. Nhưng nếu tỷ lệ arm khác nhau theo tầng, trọng số ngầm của OLS **không luôn bằng tỷ trọng target \(N_s/N\)**.

**Không được đồng nhất mọi hệ số hồi quy** với ITT chuẩn hóa mục tiêu mà không kiểm tra trọng số và dạng mô hình. Với outcome nhị phân, logistic regression cho **odds ratio có điều kiện**, không bằng **risk difference** hoặc **risk ratio**; odds ratio cũng có tính **non-collapsibility**.

### 13.4. Post-stratification

Post-stratification là **điều chỉnh/chuẩn hóa sau thu thập dữ liệu** về tỷ trọng target population, có thể được dùng cả khi không randomize theo strata.

Nhưng nó:

- Không tái tạo randomization đã bị lỗi.
- Không loại confounding chưa được đo.
- Phụ thuộc vào **target distribution được biết** và đủ overlap.
- Cần phân tích bất định của weights/model.

### 13.5. CUPED và covariate adjustment

**CUPED (Controlled-experiment Using Pre-Experiment Data)** dùng một biến tiên lượng trước can thiệp để giảm phương sai, ví dụ số booking của người dùng trong 30 ngày trước t0.

Một dạng ý tưởng:

\[
Y^{adj}_i
=Y_i-\theta(X_i-\bar X),
\]

với \(X_i\) là biến tiền kỳ và \(\theta\) là hệ số điều chỉnh phù hợp, thường được học từ dữ liệu theo cách giữ tính hợp lệ.

CUPED là **kỹ thuật điều chỉnh để tăng precision**, không phải cùng việc phân tầng trước randomization. Có thể kết hợp, nhưng:

- X phải **được đo trước treatment**, không bị ảnh hưởng bởi treatment.
- Cần tránh leakage và lựa chọn biến theo outcome sau khi nhìn effect.
- Phải tính uncertainty phù hợp, không dùng variance đã quên bước ước lượng \(\theta\).
- Việc điều chỉnh không thay đổi câu hỏi nhân quả nếu được dùng đúng dưới randomization, nhưng **không chữa bug assignment**.

## 14. Khi không thể chia block đều: tầng nhỏ và tuyển không đều

Trong triển khai thật, số lượng mỗi tầng là **ngẫu nhiên theo luồng user đến**, không nhất thiết chia hết cho block size.

### 14.1. Khối chưa đủ

Với block 4 đã randomize thứ tự **T C C T**:

- Sau một người: T=1, C=0.
- Sau hai người: T=1, C=1.
- Sau ba người: T=1, C=2.
- Chỉ sau bốn người mới T=2, C=2.

Nếu thử nghiệm dừng ở người thứ ba vì vấn đề an toàn, số nhóm **1/2** trong khối đó không phải tự động là bug.

**Không được phát sinh người thứ tư giả hoặc loại người treatment/control đã gán** để giữ 1:1. Báo lại lịch đã cấp, tổng assignment, lý do dừng và phân tích theo cơ chế gán thực tế.

### 14.2. Tầng có quá ít người

Giả sử một tầng chỉ có **3 user_id** cả tuần. Khối 4 không thể hoàn thành, ước lượng hiệu nội tầng không có cả hai arm nếu các slot đầu tình cờ trùng nhau.

Có thể cân nhắc:

- Gộp tầng **theo quy tắc đã định trước**.
- Dùng block size nhỏ hơn phù hợp tỷ lệ gán nếu mức predictability có thể kiểm soát.
- Dùng **independent Bernoulli randomization trong tầng** và chấp nhận lệch count nhỏ.
- Dùng covariate-adaptive randomization được thiết kế trước, còn yếu tố ngẫu nhiên.
- Mở rộng thời gian tuyển, nếu hợp lệ về thời gian và outcome.

**Không chọn phương án sau khi xem hiệu của tầng**. Nếu không có cả C và T trong một tầng, \(\widehat\tau_s\) không xác định bằng chênh lệch trực tiếp; không tự thay bằng 0 để cộng tổng.

### 14.3. Nhiều tầng hiếm và sparse outcomes

Với conversion hiếm, một tầng có n_T=5 và n_C=5 có thể có **0 conversion ở cả hai arm**.

- Hiệu quan sát bằng 0 **không có nghĩa tác động thật bằng 0**.
- Công thức normal/Wald có thể đánh giá rất kém độ bất định.
- Một hồi quy logistic nhiều fixed effects có thể gặp **separation**.
- Các báo cáo hiệu ứng theo tầng cần giới hạn suy luận và có thể dùng pooling/modeling phù hợp, nhưng không báo một CI vô căn cứ.

Một kế hoạch power/cỡ mẫu phải tính đến **số tầng và heterogeneity**, không chỉ tổng n.

### 14.4. Nếu tầng bị xác định sai hoặc thay đổi sau gán

Ví dụ, người dùng New trở thành Returning sau khi hoàn tất booking trong thời gian thử nghiệm. Nếu phân tích lại assignment theo **lifecycle cập nhật sau t0**, họ có thể chuyển tầng dựa trên outcome!

**Quy tắc:** lưu **lifecycle_at_t0** và **channel_at_t0** dùng để gán, phân tích theo **snapshot của t0**, không ghi đè bằng giá trị hiện tại. Nếu muốn dùng lifecycle sau t0 cho mục tiêu mô tả riêng, phải gắn nhãn **post-treatment variable** và không coi đó là tầng randomization gốc.

## 15. Khi interference xuất hiện: user-level stratification chưa chắc đủ

Nếu một nền tảng cho thuê có nguồn lực chung, treatment cho người này có thể khiến control thiếu khung giờ khả dụng. Khi đó:

\[
Y_i(z_i,\mathbf z_{-i})
\]

có thể phụ thuộc cả assignment của người khác. Đây là **interference**, vi phạm dạng SUTVA/no interference đơn giản của một A/B test cá nhân.

**Stratify theo channel và lifecycle không sửa được interference**. Các lựa chọn có thể cần xem:

- **Cluster randomization** theo cửa hàng, địa điểm hoặc khu vực.
- **Switchback randomization** theo khung giờ nếu hệ thống phải dùng một chính sách chung.
- Thiết kế **two-stage saturation** nếu mục tiêu là đo cả direct và spillover effects, với phương pháp suy luận chuyên biệt.

### 15.1. Block ở cấp cụm khác block ở cấp người

Giả sử có 20 cửa hàng và ghép theo quy mô cửa hàng, khu vực:

- Tạo **10 cặp cửa hàng** giống nhau về covariate tiền kỳ.
- Trong mỗi cặp, randomize **1 cửa hàng treatment và 1 cửa hàng control**.
- Người dùng trong một cửa hàng không được coi là các đơn vị randomize độc lập.

Đây là **matched-pair cluster randomization**, khác với 2C/2T trên **4 user_id**.

Sai số chuẩn phải phản ánh **đơn vị gán và tương quan trong cụm**; nếu có 20 cửa hàng thì không được lấy hàng nghìn user làm số đơn vị gán độc lập để có CI rất hẹp.

### 15.2. Pair matching và block 4 khác nhau

- **Matched pair (block size 2):** hai đơn vị tiền kỳ tương tự; randomize 1C/1T trong cặp.
- **Permuted block size 4:** bốn slot trong dòng tuyển của một tầng; randomize 2C/2T.
- **Matched-pair cluster:** đơn vị là cụm; có người bên trong mỗi cụm.
- **Block theo thời gian:** nhóm khung giờ có mùa vụ/chu kỳ, randomize lịch phù hợp.

Không áp công thức phương sai hoặc kiểm định của cặp 1:1 cho block size 4 hoặc thiết kế cụm nếu điều kiện không giống nhau.

## 16. A/A test và kiểm tra pipeline trước launch

Trước khi mở treatment thật, có thể chạy **A/A test**: cả hai arm nhận cùng trải nghiệm, nhưng hệ thống vẫn phân nhóm theo lịch block.

Mục tiêu:

- Xác minh một user_id giữ **một assignment** qua nhiều phiên.
- Đối soát **tầng đúng, block đúng, số gán đúng**.
- Kiểm tra exposure event và conversion pipeline **không mất dữ liệu khác nhau giữa arm**.
- Kiểm tra clock t0, cửa sổ outcome 7 ngày, user identity, duplicate.
- Xem metric theo arm dưới không can thiệp thực.

A/A không bảo đảm mọi chỉ số nhất thiết bằng nhau đúng từng chữ số trong mẫu hữu hạn, và cũng **không đảm bảo treatment thật không làm lỗi logging** khi bật tính năng mới.

### 16.1. Guardrail phải được kiểm tra độc lập với cân bằng

Một thiết kế 200/200 rất đẹp vẫn có thể gây crash nhiều hơn ở treatment. **An toàn không thể được thay bằng bảng cân bằng.**

Kế hoạch cần định rõ:

- Crash, thanh toán lỗi, tỷ lệ hủy và độ trễ nào phải theo dõi.
- Alert theo arm/stratum, mức ưu tiên an toàn, chủ trách nhiệm rollback.
- Khi nào tạm dừng tuyển, khi nào tạm dừng kết luận, khi nào rollback.
- Điều kiện outcome mature và dữ liệu giao dịch đối soát được.
- Quy tắc interim testing để không dừng efficacy tùy ý khi p-value nhỏ.

### 16.2. SRM bằng 0 không có nghĩa outcome hợp lệ

Trong ví dụ, ta **chủ động tạo 2C/2T mỗi block**, nên SRM gộp không phát hiện lỗi đo lường hay delivery.

Cần chẩn đoán **từng giai đoạn**:

~~~text
Eligible at t0
  → Assignment saved (stratum + block + arm)
  → Exposure / feature rendered
  → Conversion events
  → Matured outcome at t0 + 7 days
  → ITT analysis by original assignment
~~~

Nếu một arm bị mất 20% conversion events, các con số 200/200 **không cứu được ước lượng ITT**. Phải sửa nguồn và đối soát hoặc báo khoảng bất định/bounds nếu thiếu outcome nghiêm trọng.

## 17. R: tái tạo randomization theo tầng và phân tích count

Đoạn **base R** này chạy độc lập, không yêu cầu Python hay tệp dữ liệu ngoài. R và Python dùng RNG khác nhau nên **thứ tự trong block không cần giống nhau**, nhưng **số lượng phân bổ và quy tắc** phải thống nhất.

### 17.1. Tạo 400 assignment bằng base R

~~~r
set.seed(20261215)

specs <- data.frame(
  lifecycle = c("New", "New", "Returning", "Returning"),
  channel = c("Web", "App", "Web", "App"),
  n_users = c(80L, 120L, 100L, 100L),
  stringsAsFactors = FALSE
)

rows <- list()
next_id <- 1L

for (s in seq_len(nrow(specs))) {
  lifecycle <- specs$lifecycle[s]
  channel <- specs$channel[s]
  n_users <- specs$n_users[s]

  stopifnot(n_users %% 4 == 0)

  for (block in seq_len(n_users/4)) {
    assignment <- sample(
      c(0L, 0L, 1L, 1L),
      size = 4,
      replace = FALSE
    )

    for (position in seq_len(4)) {
      rows[[length(rows)+1L]] <- data.frame(
        user_id = sprintf("U%04d", next_id),
        lifecycle_at_t0 = lifecycle,
        channel_at_t0 = channel,
        stratum = paste(lifecycle, channel, sep="_"),
        block_number = block,
        position_in_block = position,
        assignment = assignment[position],
        stringsAsFactors = FALSE
      )
      next_id <- next_id+1L
    }
  }
}

assignments <- do.call(rbind, rows)
row.names(assignments) <- NULL

stopifnot(
  nrow(assignments) == 400,
  anyDuplicated(assignments$user_id) == 0,
  sum(assignments$assignment) == 200,
  all(assignments$assignment %in% c(0, 1))
)

print(with(assignments, table(stratum, assignment)))

block_counts <- aggregate(
  assignment ~ stratum + block_number,
  data = assignments,
  FUN = function(x) c(n=length(x), treated=sum(x))
)

stopifnot(
  all(block_counts$assignment[, "n"] == 4),
  all(block_counts$assignment[, "treated"] == 2),
  nrow(block_counts) == 100
)
~~~

### 17.2. R: tính hiệu theo tầng và SE xấp xỉ

~~~r
data <- data.frame(
  stratum = c(
    "New_Web", "New_App",
    "Returning_Web", "Returning_App"
  ),
  n_total = c(80, 120, 100, 100),
  n_control = c(40, 60, 50, 50),
  n_treatment = c(40, 60, 50, 50),
  converted_control = c(8, 18, 20, 25),
  converted_treatment = c(12, 24, 25, 30),
  stringsAsFactors = FALSE
)

stopifnot(
  sum(data$n_total) == 400,
  all(data$n_control + data$n_treatment == data$n_total),
  all(data$converted_control <= data$n_control),
  all(data$converted_treatment <= data$n_treatment)
)

data$weight <- data$n_total / sum(data$n_total)
data$p_c <- data$converted_control / data$n_control
data$p_t <- data$converted_treatment / data$n_treatment
data$difference <- data$p_t - data$p_c

data$var_contribution <- data$weight^2 * (
  data$p_t*(1-data$p_t)/data$n_treatment
  + data$p_c*(1-data$p_c)/data$n_control
)

strat_effect <- sum(data$weight*data$difference)
se_approx <- sqrt(sum(data$var_contribution))

ci_approx <- (
  strat_effect + c(-1, 1)*qnorm(0.975)*se_approx
)

crude <- (
  sum(data$converted_treatment)/sum(data$n_treatment)
  - sum(data$converted_control)/sum(data$n_control)
)

print(data)
cat("Stratified effect (pp):", 100*strat_effect, "\n")
cat("Approximate SE (pp):", 100*se_approx, "\n")
cat("Approximate CI95 (pp):", 100*ci_approx, "\n")
cat("Crude effect (pp):", 100*crude, "\n")

stopifnot(
  isTRUE(all.equal(strat_effect, 0.10)),
  isTRUE(all.equal(crude, 0.10)),
  isTRUE(all.equal(sum(data$var_contribution), 0.00227)),
  isTRUE(all.equal(se_approx, sqrt(0.00227)))
)
~~~

**Đối chiếu hai ngôn ngữ:** assignment cụ thể có thể khác do RNG, nhưng cả Python và R đều phải tạo **100 block đủ 4 người** với **2C/2T mỗi block**, 400 user duy nhất và tổng 200/200. Phần count ở mục 8 đã được định nghĩa riêng nên hiệu theo tầng **+10 pp**, SE xấp xỉ **4,764 pp** phải khớp về số học.

### 17.3. R: hiệu của các tầng và trọng số target khác

~~~r
# Phân tích chính trên 400 người: weights theo n_total.
print(data[, c("stratum", "weight", "difference")])

# Ví dụ mô tả một target population KHÁC.
# Chỉ dùng nếu các target proportions được xác minh.
new_target_weights <- c(0.50, 0.10, 0.20, 0.20)

stopifnot(
  all(new_target_weights >= 0),
  isTRUE(all.equal(sum(new_target_weights), 1))
)

new_target_effect <- sum(
  new_target_weights * data$difference
)

cat("New-target standardized difference:",
    100*new_target_effect, "pp\n")

# Vì cả bốn tầng giả lập đều có +10 pp,
# hiệu ví dụ này vẫn +10 pp. Không suy ra điều đó
# sẽ đúng khi các tầng có effect khác nhau.
~~~

## 18. Thiết kế phân tích cho hiệu quả khác nhau theo tầng

Phân tầng trước randomization giúp các nhóm **có đại diện ở cả hai arm**, nhưng không bảo đảm đủ **power** để ước lượng tác động nhỏ riêng cho mỗi tầng.

Trong ví dụ, mọi tầng có 40–60 user mỗi arm, nên dù hiệu quan sát +10 pp, **CI của mỗi tầng có thể rộng**. Hãy phân biệt:

- **Primary ITT:** hiệu chung trên population đã định, **+10 pp trong bảng giả lập**.
- **Pre-specified subgroup effects:** hiệu theo tầng được công bố kèm độ bất định.
- **Interaction test:** hỏi liệu hiệu treatment khác nhau đáng kể giữa các tầng hay không.
- **Exploratory slicing:** phát hiện nhóm thú vị sau thử nghiệm, cần tránh chọn kết luận chắc chắn từ nhiều phép thử.

### 18.1. Không suy ra “không có interaction” chỉ từ p-value lớn

Nếu test interaction có p-value lớn:

- Có thể thật sự không có khác biệt tác động.
- Có thể cỡ mẫu từng tầng quá nhỏ để phát hiện khác biệt.
- Có thể outcome rất nhiễu hoặc phân tầng chưa đủ sắc nét.

**Không bác bỏ được heterogeneity** không có nghĩa “hiệu ứng chắc chắn bằng nhau ở mọi nhóm”.

### 18.2. Multiple comparisons

Nếu thử 40 tầng, 20 KPI, nhiều cửa sổ và nhiều mô hình rồi chỉ báo nơi p<0,05, nguy cơ **false discoveries** tăng.

Một kế hoạch tốt chỉ định:

- Một **primary estimand/metric** để quyết định.
- Một tập nhỏ **subgroup/interaction** quan trọng đã chốt trước.
- Phương pháp điều chỉnh multiple testing hoặc phân cấp câu hỏi nếu cần.
- Phân tích sau xem dữ liệu phải được gắn nhãn **exploratory**.

Không dùng phân tầng làm cái cớ để đổi primary metric sau khi biết nơi treatment thắng.

## 19. Checklist vận hành và mẫu báo cáo

### 19.1. Trước khi phân nhóm

| Kiểm tra | Câu hỏi phải trả lời |
| --- | --- |
| **Randomization unit** | user_id, session_id hay cửa hàng? Có interference không? |
| **Estimand** | ITT trên ai, trong kỳ nào, outcome nào? |
| **Strata** | Những biến nào thật sự có trước treatment tại t0? |
| **Missing covariate** | Unknown được phân tầng hay loại theo rule đã định? |
| **Số tầng** | Mỗi tầng dự kiến có đủ người cho cả arm không? |
| **Block design** | Size, ratio, cách chọn ngẫu nhiên thứ tự, độ che giấu lịch? |
| **Idempotency** | Gán lặp user_id có truy lại cùng assignment? |
| **Power/precision** | Tính với design và outcome dự kiến, có xét cụm/ICC? |
| **Analysis plan** | Weights, primary effect, SE/inference, multiple comparisons? |
| **Guardrail** | Có quy tắc stop/rollback và owner được chỉ định? |

### 19.2. Trong thử nghiệm

| Kiểm tra | Tần suất/đích |
| --- | --- |
| Số assignment mỗi tầng/arm | Theo kỳ và qua từng block |
| Độ đầy block | Không tưởng khối chưa đầy là bug ngay |
| Tính ổn định user_id | Không được đổi arm hoặc gán hai lần |
| Eligible → assigned → rendered → outcome | Đối soát cùng user_id, theo arm |
| Data maturity | Mỗi user có đủ cửa sổ outcome? |
| An toàn | Crash, thanh toán, hỗ trợ, hủy booking |
| Phiên bản tầng và code phân nhóm | Có audit khi thay flag/rule? |
| Monitoring efficacy | Không peeking với fixed-horizon p-value tùy tiện |

### 19.3. Khi kết thúc

1. Đối soát population, số người chưa đủ maturity, missing và exclusion.
2. Xác minh assignment/stratum tại **t0**, không tính lại bằng biến sau treatment.
3. Báo số người mỗi tầng và arm, số block đầy/chưa đầy.
4. Báo cân bằng covariate tiền kỳ ngoài những biến đã phân tầng.
5. Báo **primary ITT theo đúng trọng số target**, effect theo tầng, uncertainty phù hợp.
6. Kiểm tra guardrail, exposure và ảnh hưởng của noncompliance.
7. Không gọi kết quả theo tầng là causal effect riêng nếu interference/selection đáng kể hoặc thiếu power.
8. Ghi rõ bất kỳ deviation nào so với preregistration/analysis plan.
9. Kết luận lợi ích/rủi ro, khả năng triển khai và dữ liệu còn thiếu.

### 19.4. Đoạn báo cáo mẫu cho bảng giả lập

> “Thử nghiệm minh họa được thiết kế randomize 400 người dùng đủ điều kiện theo bốn tầng **lifecycle New/Returning × channel Web/App**, dùng các khối 4 người với 2 control và 2 treatment trong mỗi khối. Tổng assignment là **200 control và 200 treatment**, đúng tỷ lệ 50/50 trong từng tầng. Trên bảng outcome giả lập đã đủ bảy ngày, tỷ lệ conversion là **35,5%** ở control và **45,5%** ở treatment. Hiệu ITT được chuẩn hóa theo tỷ trọng tầng là **+10 điểm phần trăm**, với khoảng Wald 95% xấp xỉ theo mô hình Bernoulli **[+0,66; +19,34] điểm phần trăm**. Đây là một minh họa phép tính; trước khi dùng kết quả thật để quyết định, cần xác minh randomization theo block, outcome source, maturity, interference, guardrail và phương pháp suy luận tương ứng thiết kế.”

**Không thêm câu “đảm bảo tất cả nhóm cân bằng tuyệt đối về mọi yếu tố”**. Thiết kế chỉ chủ động cân bằng những yếu tố đã dùng trong tầng, cùng tỷ lệ assignment theo block hoàn chỉnh.

## 20. Các lỗi thường gặp và cách phòng tránh

| Lỗi | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Dùng lifecycle cập nhật sau booking để phân tầng | Biến có thể bị treatment ảnh hưởng | Lưu snapshot lifecycle_at_t0 |
| Chỉ sort user rồi gán T,C,T,C | Dễ dự đoán và thao túng thứ tự | Randomize thứ tự thực trong block, concealment |
| Một người truy cập nhiều lần bị randomize lại | Phụ thuộc và contamination giữa arm | Idempotent assignment theo user_id |
| Quá nhiều tầng ít người | Thiếu support và block không đầy | Chọn vài strata tiên lượng quan trọng |
| Tính 200/200 rồi khẳng định toàn bộ dữ liệu đúng | Assignment count không nói về delivery/outcome | Audit toàn pipeline |
| Dùng \(\chi^2\) Bernoulli như kiểm định exact của block 2/2 | Cơ chế null khác độc lập Bernoulli | Audit từng block, inference theo thiết kế |
| Đếm lượt render thay vì user cho sample size | Sai randomization unit | ITT theo user assignment |
| Chỉ giữ người đã render rồi gọi ITT | Lọc hậu randomization gây selection | Giữ assignment gốc |
| Ghép nhiều thử nghiệm cùng outcome thành một | Design/population thay đổi | Phân tích đúng một experiment ID |
| Tổng hiệu bằng trung bình đơn giản của 4 tầng dù size khác | Bỏ trọng số target | Dùng \(w_s=N_s/N\) hoặc weights hợp lệ |
| Chọn target weights sau xem hiệu tầng | Tối ưu kết quả hậu kiểm | Chốt target population trước |
| Hoán đổi assignment giữa mọi user khi randomization test | Phá ràng buộc block | Permute theo những phân bổ hợp lệ trong block |
| Nhầm +10 pp với +10% tương đối | Khác mẫu số và đơn vị | Báo absolute và relative lift riêng |
| Dùng OR logistic như risk difference | Khác effect scale, non-collapsibility | Xác định estimand và scale trước |
| P-value balance lớn nên tuyên bố mọi nhóm giống hệt | Kiểm định thiếu power, chỉ đo X đã có | SMD, phân phối, audit assignment |
| Khối chưa đầy bị coi là bug | Stopping khi đang tuyển | Báo slot thực, không thêm/xóa người |
| Đổi tỷ lệ phân bổ hoặc block size giữa kỳ không ghi phiên bản | Không tái lập cơ chế gán | Version randomization, amendment |
| Chạy 50 subgroup, chỉ báo subgroup thắng | Multiple testing/selection bias | Pre-specify primary và subgroup |
| Hiệu trong nhóm nhỏ bằng 0 nên kết luận không hiệu | Cỡ mẫu nhỏ và CI rộng | Báo uncertainty, không đồng nhất absence of evidence |
| Phân tầng theo kênh nhưng bỏ qua spillover tại cửa hàng | SUTVA có thể sai | Cân nhắc cluster/switchback |
| Chỉ xét conversion, bỏ crash/giá trị booking | Thiếu guardrail và lợi ích ròng | Báo đầy đủ an toàn, chi phí, guardrail |

## 21. Bài tập thực hành

Mọi bài tập dưới đây chỉ dùng **dữ liệu giả lập trong chính bài**. **Ví dụ Simpson ở mục 12 là một trường hợp độc lập**, không được cộng các số conversion của nó vào 400 người ở mục 8.

### Bài 1 — Định nghĩa thiết kế

Một A/B test thử gợi ý khung giờ nhận hàng. Người dùng có thể có nhiều phiên truy cập.

1. Đơn vị randomization nên là gì nếu muốn ITT trên người dùng?
2. Outcome chuyển đổi trong bảy ngày được định nghĩa ra sao?
3. Biến New/Returning nên lấy tại thời điểm nào?
4. Vì sao không nên phân tầng bằng số booking sau khi thấy tính năng?

### Bài 2 — Đếm số tầng

Dùng hai biến: lifecycle có hai mức New/Returning; channel có hai mức Web/App.

1. Có bao nhiêu tầng?
2. Nếu thêm 5 vùng địa lý, tổng số tầng tối đa là bao nhiêu?
3. Vì sao nhiều tầng quá có thể làm kế hoạch khó triển khai?

### Bài 3 — Block size 4

Một block phân bổ 1:1 cho bốn user_id.

1. Mỗi block có mấy control và mấy treatment?
2. Có bao nhiêu thứ tự hợp lệ?
3. Vì sao dùng mãi chuỗi CCTT là không tốt?
4. Nếu mới cấp ba slot thì không có 2/2 có tự là bug không?

### Bài 4 — Allocation 400 người

Dùng bảng mục 3:

1. Tính số block của mỗi tầng.
2. Tính tổng số control và treatment.
3. Tính tỷ trọng tầng New × App trong target population.
4. Nếu block 4 đầy đủ, mỗi tầng phải có bao nhiêu control/treatment?

### Bài 5 — Outcome theo tầng

Với New × App: control 18/60, treatment 24/60.

1. Tính hai tỷ lệ conversion.
2. Tính hiệu tuyệt đối theo pp.
3. Tính relative lift so với control.
4. Khi viết báo cáo có được gọi +10 pp là +10% tương đối không?

### Bài 6 — Trọng số và tổng ITT

Dùng bốn hiệu theo tầng đều +10 pp, trọng số 0,20; 0,30; 0,25; 0,25.

1. Tính hiệu có trọng số.
2. Vì sao không nên lấy trung bình đều bốn tầng khi cỡ tầng khác nhau, nếu các hiệu không giống nhau?
3. Nếu hiệu của các tầng lần lượt +5, +10, −2, +8 pp, tính hiệu giả định với cùng weights.

### Bài 7 — Sai số chuẩn phân tầng

Dùng bảng mục 10:

1. Tổng variance contributions bằng bao nhiêu?
2. Tính SE từ variance tổng.
3. Tính CI Wald 95% cho +10 pp.
4. Vì sao CI đó chưa phải một phép randomization inference exact theo block 4?

### Bài 8 — SRM và audit

Một báo cáo cho biết 200/200 assignment nhưng 150/190 người có render event.

1. Assignment gộp có mất cân bằng không?
2. Có được dùng chỉ người có render để tính ITT không?
3. Những kiểm tra block và log nào cần làm?
4. Vì sao SRM \(\chi^2\) độc lập Bernoulli không phải mô hình null exact cho khối cố định 2/2?

### Bài 9 — Simpson's paradox

Dùng **ví dụ độc lập** ở mục 12: Low treatment 20/80, control 4/20; High treatment 13/20, control 48/80.

1. Tính hiệu trong hai tầng.
2. Tính hiệu thô gộp.
3. Tính hiệu chuẩn hóa nếu target weights 50/50.
4. Có đủ cơ sở gọi đó là tác động nhân quả không, nếu biết dữ liệu chỉ là observational?

### Bài 10 — Strata quá nhiều

Có 400 user và 160 tầng khả dĩ theo lifecycle × channel × khu vực × hạng sản phẩm.

1. Trung bình mỗi tầng có bao nhiêu người?
2. Khi chia 1:1 bằng block 4, rủi ro vận hành và phân tích là gì?
3. Đề xuất ba cách thu hẹp hoặc thay thiết kế mà vẫn giữ ngẫu nhiên hóa đúng.

### Bài 11 — Block predictability

Một đội tuyển dụng biết chuỗi phân bổ theo block luôn CCTT và có thể quyết định lúc nào đưa user đủ điều kiện vào.

1. Tại sao điều này nguy hiểm?
2. Biện pháp nào giảm dự đoán assignment?
3. Tại sao variable block sizes vẫn cần concealment và audit?

### Bài 12 — Outcome maturity và ITT

Tại thời điểm phân tích, 20% user treatment mới nhận assignment hai ngày trước trong khi outcome là conversion trong bảy ngày.

1. Có thể gán họ chưa converted =0 không?
2. Phải làm gì trước khi tính ITT?
3. Nếu lọc theo “đủ bảy ngày” mà thời gian tuyển và arm không cân bằng, cần kiểm tra điều gì?

### Bài 13 — Hồi quy và trọng số

Một người chạy logistic regression có strata fixed effects và báo odds ratio của treatment =1,4, rồi nói: “Như vậy conversion tăng tuyệt đối 40 điểm phần trăm”.

Sai ở đâu? Hãy phân biệt **odds ratio, risk ratio và risk difference**, và nêu vì sao scale/estimand phải được chốt.

### Bài 14 — Tầng nhỏ và hiệu không ổn định

Một tầng có n_T=3, n_C=2, không ai converted ở cả hai arm.

1. Chênh lệch quan sát bằng bao nhiêu?
2. Có được kết luận tác động thật bằng 0 không?
3. Nên trình bày rủi ro inference nào?
4. Nếu tầng không có arm control, có thể tính hiệu nội tầng không?

### Bài 15 — Python end-to-end

Dùng code mục 5 và 11:

1. Tạo 400 assignment theo bốn tầng, block 4, 2C/2T.
2. Kiểm tra 100 block, user_id duy nhất, 200/200.
3. Tính stratified ITT từ bảng conversion minh họa.
4. Tính variance contributions và SE xấp xỉ.
5. In CI theo pp và ghi rõ giới hạn thiết kế.

### Bài 16 — R end-to-end

Dùng code mục 17:

1. Tạo 400 assignment, kiểm tra block 4.
2. Tính hiệu theo tầng và tổng.
3. So với crude effect.
4. Giải thích vì sao R và Python có thể tạo **thứ tự assignment khác** dù cùng seed số.

### Bài 17 — Spillover

Một cửa hàng chỉ có 10 slot khung giờ; khi một người treatment được gợi ý giờ tốt, control mất slot đó.

1. Giả định nào của user-level A/B test có nguy cơ vi phạm?
2. Phân tầng lifecycle/channel đã giải quyết chưa?
3. Đề xuất một thiết kế randomization khác phù hợp hơn và xác định đơn vị phân bổ.

### Bài 18 — Viết khuyến nghị kinh doanh

Một nhóm báo “Chúng ta đã chia strata 2×2 và block 4 nên các nhóm chắc chắn công bằng tuyệt đối; conversion treatment hơn control 10 pp, phải rollout”.

Hãy viết lại 5–7 câu nêu đúng: thiết kế, trọng số, bất định, quality audit, các giả định, guardrail và điều kiện triển khai.

### Gợi ý tự đối chiếu

1. **Bài 1:** Randomization unit **user_id**, mỗi người gán một lần. converted_7d=1 khi có ≥1 booking hoàn tất trong cửa sổ đủ 7 ngày từ t0. New/Returning lấy **lịch sử trước t0**, không lấy kết quả sau treatment làm strata.
2. **Bài 2:** \(2\times2=\mathbf4\) tầng. Thêm 5 vùng thành **20 tầng**. Nhiều tầng khiến số user từng tầng ít, block không đầy, khó kiểm tra precision và báo subgroup.
3. **Bài 3:** 2 control + 2 treatment; **6** chuỗi hợp lệ. CCTT cố định dễ đoán và thao túng. Khi mới có 3 người chưa hoàn tất block, không bắt buộc 2/2.
4. **Bài 4:** Số block là **20,30,25,25**, tổng **100**. Control=200, treatment=200. New × App có trọng số **120/400=0,30**; số mỗi tầng C/T lần lượt **40/40,60/60,50/50,50/50**.
5. **Bài 5:** Control **30%**, treatment **40%**, absolute **+10 pp**, relative lift \((40-30)/30=\mathbf{33{,}33\%}\); không gọi +10 pp là +10% tương đối.
6. **Bài 6:** Hiệu chính **+10 pp**. Với bốn hiệu giả định +5,+10,−2,+8 pp: \(0,2(5)+0,3(10)+0,25(-2)+0,25(8)=\boxed{+5,5\text{ pp}}\). Bình quân đều có thể trả lời sai estimand nếu size khác.
7. **Bài 7:** Phương sai xấp xỉ **0,00227**, SE **0,04764** tức **4,764 pp**, CI Wald 95% khoảng **[+0,66; +19,34] pp**. Count tổng không giữ cấu trúc block, phương sai exact design-based cần cơ chế gán và chi tiết dữ liệu phù hợp.
8. **Bài 8:** Assignment 200/200 gộp không lệch. Nhưng render 150/190 cần kiểm tra delivery/logging; không lọc theo render rồi gọi ITT. Audit từng block, nhóm phân tầng, idempotency và funnel. Kiểm định Pearson iid Bernoulli không mô tả chính xác block bị ràng buộc 2/2.
9. **Bài 9:** Mỗi tầng có hiệu **+5 pp**; gộp thô **33%−52%=−19 pp**; chuẩn hóa 50/50 **+5 pp**. Với dữ liệu observational, không thể nhận dạng causal chỉ bằng stratification nếu confounding chưa được giải quyết.
10. **Bài 10:** \(400/160=2,5\) user/tầng trung bình. Khối 4 thường không đầy, khó có cả hai arm. Cân nhắc ít biến tiên lượng mạnh, nhóm category hợp lý trước thử nghiệm, hoặc thiết kế covariate-adaptive có yếu tố ngẫu nhiên; kiểm tra target estimand và power.
11. **Bài 11:** CCTT cố định tạo allocation predictable, có thể bị chọn lọc. Dùng lịch randomize trong block, central assignment, không lộ sequence/size, khóa eligibility trước gán, audit timeline. Block size biến thiên không thay thế concealment.
12. **Bài 12:** User mới 2 ngày chưa đủ maturity, không gán 0. Chờ đủ 7 ngày và độ trễ nguồn giao dịch; nếu tập mature khác nhau theo arm cần audit thời điểm vào, SRM/filter và khả năng selection.
13. **Bài 13:** OR=1,4 nói **odds treatment gấp 1,4 lần odds control có điều kiện theo mô hình**, không phải xác suất tăng 40 pp. Risk ratio là tỷ lệ xác suất, risk difference là hiệu xác suất; xác định estimand/scale và quy tắc chuẩn hóa.
14. **Bài 14:** Hiệu quan sát **0**, không chứng minh thật bằng 0. n nhỏ, ít event, CI rất rộng, Wald dễ sai; thiếu control không thể tính direct within-stratum contrast.
15. **Bài 15:** 400 user, 100 block ×4, 200/200, bốn strata, stratified effect **+10 pp**; variance **0,00227**, SE khoảng **4,764 pp**, CI xấp xỉ **[+0,66;+19,34] pp**; không gọi đây là randomization test exact.
16. **Bài 16:** R tạo 400 assignment 2C/2T mỗi block; hiệu phân tầng và crude cùng **+10 pp** trong bảng giả lập. Seed giống khác ngôn ngữ không bắt buộc tạo cùng dãy random vì RNG/thuật toán lấy mẫu khác nhau.
17. **Bài 17:** Nguy cơ **interference/spillover** do khung giờ chung. Stratification New/Returning và App/Web không sửa được. Cân nhắc randomize **cửa hàng (cluster)** hoặc **khung giờ (switchback)** và suy luận theo đơn vị gán thật.
18. **Bài 18:** Ví dụ: “Trong thiết kế minh họa, 400 user được phân theo bốn tầng New/Returning × Web/App, randomize 1:1 trong 100 khối 4. Assignment 200/200 cân bằng về tỷ trọng bốn tầng, không bảo đảm mọi biến hay exposure đều cân bằng. Bảng outcome giả lập cho hiệu ITT có trọng số **+10 pp**, khoảng Wald 95% xấp xỉ **[+0,66;+19,34] pp** theo các giả định đã nêu. Cần kiểm tra tính đúng của block assignment, user_id, exposure, outcome maturity, missing và guardrail. Cũng cần xem interference, precision, độ lớn lợi ích kinh doanh và lựa chọn inference phù hợp thiết kế. Chỉ nên quyết định rollout khi có kết quả thật đã qua kiểm tra chất lượng và đáp ứng ngưỡng an toàn/hiệu quả định trước.”

## Kết luận

**Phân tầng và chia khối trước khi ngẫu nhiên hóa là công cụ thiết kế thử nghiệm, không chỉ là kỹ thuật xử lý bảng sau khi thu thập dữ liệu.** Phân tầng giúp kiểm soát cơ cấu của những biến tiên lượng quan trọng, còn permuted blocks giúp tỷ lệ allocation cân bằng sau mỗi khối hoàn chỉnh. Muốn bảo vệ ý nghĩa nhân quả, các biến tầng phải được đo **trước treatment**, thứ tự slot phải thật sự ngẫu nhiên, lịch gán phải được che giấu thích hợp và assignment phải ổn định theo đơn vị.

Trong DATA_ANALYTICS, hãy xác định **estimand ITT, population, trọng số tầng và phương pháp suy luận** trước khi xem outcome; kiểm tra assignment, block, funnel dữ liệu, thời gian quan sát và guardrail. Python hoặc R giúp tái tạo lịch randomize, kiểm tra block và tính hiệu theo tầng, nhưng **bảng 50/50 đẹp hoặc một p-value nhỏ không tự xác nhận delivery đúng, không có interference hay sản phẩm an toàn**. Kết hợp thiết kế và chẩn đoán chất lượng với bối cảnh quyết định là cách đưa ra **khuyến nghị kinh doanh có căn cứ**.
