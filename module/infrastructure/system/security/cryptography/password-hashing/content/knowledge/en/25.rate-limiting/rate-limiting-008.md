# Đo false positive của rate limiting trong luồng đăng nhập

Rate limiting là một lớp bảo vệ thiết yếu của hệ thống xác thực: nó giới hạn số lượt thử, tốc độ hoặc tài nguyên mà một nguồn yêu cầu có thể sử dụng. Khi password verifier được lưu bằng **Argon2id, scrypt, bcrypt hoặc PBKDF2** với salt riêng và work factor phù hợp, một phép xác minh có thể tiêu tốn CPU và RAM đáng kể. Nếu cho phép yêu cầu đăng nhập không giới hạn, kẻ tấn công vừa có thể thử nhiều mật khẩu trực tuyến vừa có thể buộc máy chủ thực hiện nhiều phép KDF tốn kém.

Tuy nhiên, rate limiting được cấu hình quá chặt cũng có thể **chặn nhầm người dùng hợp lệ**. Một gia đình, văn phòng hoặc nhà mạng di động có thể có nhiều thiết bị dùng chung IP; người dùng có thể gõ sai mật khẩu vài lần; mạng có thể tự retry; một ứng dụng có thể vô tình gửi các request trùng. Những trường hợp đó không nhất thiết là tấn công, nhưng vẫn có thể chạm ngưỡng giới hạn.

**False positive (FP)** trong bài này là **một yêu cầu hoặc người dùng hợp lệ bị rate limiter đánh dấu hoặc áp dụng biện pháp hạn chế không phù hợp**, theo định nghĩa đo lường đã công bố. Đo false positive giúp trả lời: *“Chúng ta đang ngăn tấn công hiệu quả tới đâu, và phải trả bao nhiêu chi phí trải nghiệm cho những người dùng không lạm dụng?”*

Điểm khó nhất không nằm ở phép chia phần trăm mà ở việc xác định **đơn vị đo**, **nhãn hợp lệ/độc hại đáng tin**, **đường quan sát khi request bị chặn** và **mối quan hệ giữa false positive với false negative**. Bài học này hướng dẫn cách thiết kế bộ đo, thử nghiệm shadow mode, phân tích theo nhóm, cải thiện chính sách và triển khai an toàn mà không làm suy yếu password hashing.

## 1. Đặt false positive vào đúng phạm vi bảo vệ

Một luồng đăng nhập có thể thực hiện các bước:

1. Kiểm tra đầu vào, kích thước request và chính sách định danh.
2. Áp dụng **rate limiting/admission control** trước khi chạy KDF đắt đỏ.
3. Tra cứu bản ghi người dùng, lấy thuật toán, salt và work factor.
4. Xác minh mật khẩu bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp với bản ghi.
5. Kiểm tra trạng thái tài khoản, MFA, rủi ro và chính sách tạo phiên.
6. Trả kết quả hoặc tiến hành rehash sau khi xác minh thành công nếu cần.

Rate limiting giúp giảm **dò đoán trực tuyến** và bảo vệ **khả năng phục vụ** của endpoint. Nó **không ngăn việc đối thủ đã lấy được CSDL hash thử đoán ngoại tuyến**: khi có dữ liệu hash, salt và tham số, đối thủ có thể tính trên máy của họ, không đi qua API để chịu giới hạn số request.

Do đó, tối ưu false positive không phải là lý do để thay Argon2id bằng SHA-256 nhanh hoặc tự động giảm work factor. Phải **đo và quản lý riêng** chi phí KDF, số tác vụ đồng thời, queue wait, tài nguyên CPU/RAM và hành vi chính sách rate limit.

### False positive ở đây không phải lỗi so khớp mật khẩu

Một hàm password hashing được triển khai đúng thường trả **khớp** hoặc **không khớp** khi so sánh mật khẩu ứng viên với verifier. Bài này không bàn về “hash trả đúng dù mật khẩu sai”; nó bàn về **bộ quyết định giới hạn lưu lượng** nhận nhầm một yêu cầu hợp lệ là cần hạn chế.

Ví dụ, người dùng nhập đúng mật khẩu nhưng nhận `429 Too Many Requests` vì một người khác ở cùng mạng đã thử đăng nhập liên tục. Đó có thể là **false positive của chính sách rate limiting**, dù password verifier không hề có lỗi.

## 2. Định nghĩa bộ nhãn và confusion matrix

Muốn nói “false positive giảm”, trước hết phải thống nhất điều gì được xem là **positive**.

Trong một phép đánh giá nhị phân minh họa:

- **Positive theo dự đoán:** rate limiter quyết định **hạn chế** yêu cầu, chẳng hạn chặn/throttle theo một quy tắc xác định trước.
- **Negative theo dự đoán:** rate limiter quyết định **cho đi tiếp**.
- **Positive theo thực tế:** yêu cầu được xác định là **lạm dụng** theo bộ nhãn đánh giá.
- **Negative theo thực tế:** yêu cầu được xác định là **hợp lệ** (*benign*) theo bộ nhãn đánh giá.

| Quyết định của rate limiter | Yêu cầu lạm dụng (thực tế) | Yêu cầu hợp lệ (thực tế) |
| --- | --- | --- |
| **Hạn chế** | **TP — True positive:** ngăn đúng | **FP — False positive:** hạn chế nhầm |
| **Cho tiếp tục** | **FN — False negative:** bỏ lọt | **TN — True negative:** cho đúng |

Từ đó:

\[
\text{FPR}=\frac{FP}{FP+TN}
\]

\[
\text{TPR / Recall}=\frac{TP}{TP+FN}
\]

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

**False Positive Rate (FPR)** là tỷ lệ **yêu cầu hợp lệ bị hạn chế nhầm trên tổng các yêu cầu hợp lệ đã gán nhãn**, chứ không phải số request bị chặn chia cho tổng request.

**Recall** đo phần yêu cầu lạm dụng đã bị hạn chế, còn **precision** đo phần quyết định hạn chế thực sự nhắm đúng yêu cầu lạm dụng trong tập có nhãn. Không được tối ưu FPR mà bỏ qua recall hoặc khả năng bảo vệ CPU/RAM.

### Ví dụ giả định có đầy đủ nhãn

Một bộ thử nghiệm đã được xác minh độc lập gồm:

| Nhãn thực tế | Hạn chế | Cho tiếp tục | Tổng |
| --- | ---: | ---: | ---: |
| Hợp lệ | 80 (**FP**) | 9.920 (**TN**) | 10.000 |
| Lạm dụng | 450 (**TP**) | 50 (**FN**) | 500 |

Khi đó:

- **FPR = 80 / 10.000 = 0,8%**.
- **Recall = 450 / 500 = 90%**.
- **Precision = 450 / 530 ≈ 84,9%**.

Đây là **dữ liệu minh họa có nhãn**, không phải kết quả production hay ngưỡng mục tiêu bắt buộc. Nếu tăng ngưỡng chặn để giảm 80 trường hợp FP nhưng khiến nhiều request lạm dụng được qua hơn, cần xem xét toàn bộ đánh đổi chứ không chỉ công bố FPR mới.

## 3. Xác định đơn vị đo: request, lần thử, người dùng hay phiên?

“10 false positive” có thể có ý nghĩa rất khác nhau:

- **Theo request:** 10 request hợp lệ bị hạn chế, có thể đều của một người.
- **Theo đợt đăng nhập:** một người gõ sai ba lần, sau đó bị rate limit trong cả đợt.
- **Theo người dùng duy nhất:** 10 tài khoản hợp lệ bị ảnh hưởng, mỗi tài khoản có thể bị chặn nhiều lần.
- **Theo phiên thiết bị hoặc hành trình xác thực:** một request trong cả hành trình đăng nhập có thể gây thất bại sau nhiều bước.
- **Theo thời gian:** một người phải chờ 10 giây khác với việc không thể đăng nhập trong hàng giờ.

Vì vậy nên công bố **ít nhất hai tầng**:

1. **FPR theo attempt/request có nhãn**, tính theo confusion matrix.
2. **Tỷ lệ người dùng hợp lệ bị ảnh hưởng**, ví dụ số người dùng có ít nhất một lần bị hạn chế nhầm trên số người dùng hợp lệ tham gia luồng đo trong cửa sổ thời gian.

Có thể bổ sung **thời gian chờ trước khi thử lại thành công**, tỷ lệ bỏ cuộc sau khi bị chặn, số lần yêu cầu hỗ trợ và số lần ứng dụng phải retry.

### Ba mẫu số khác nhau không được trộn

| Phép đo | Tử số | Mẫu số |
| --- | --- | --- |
| **Request-level FPR** | Request có nhãn hợp lệ nhưng bị hạn chế | **Tất cả request có nhãn hợp lệ** trong tập đánh giá |
| **Benign-user impact** | Người dùng hợp lệ có ít nhất một lần bị hạn chế nhầm | **Người dùng hợp lệ duy nhất** trong tập đánh giá |
| **Overall throttle rate** | Mọi request bị rate limiter hạn chế | **Mọi request** được đánh giá, kể cả chưa gán nhãn |

**Overall throttle rate không phải FPR.** Nếu một botnet tăng lượng request lạm dụng, throttle rate có thể tăng dù FPR không đổi. Nếu có ít người dùng hợp lệ hơn trong tập thử nghiệm, một số tỷ lệ cũng thay đổi do cơ cấu dữ liệu.

Một người dùng bị chặn 20 lần có thể làm request-level FPR tăng mạnh nhưng chỉ tính là **một người** trong benign-user impact. Cả hai góc nhìn đều có giá trị.

## 4. Gán nhãn “hợp lệ” và “lạm dụng” là bước khó nhất

Không thể kết luận một request là tấn công chỉ vì:

- Mật khẩu nhập sai.
- Tài khoản chưa tồn tại trong CSDL.
- Request xuất phát từ IP công cộng, VPN hoặc mạng dùng chung.
- Người dùng đang đi du lịch hoặc đổi thiết bị.
- Rate limiter đã đánh dấu request có rủi ro.

Những dấu hiệu này có thể tham gia **đánh giá rủi ro**, nhưng **không phải ground truth độc lập**.

### Nguồn nhãn đáng tin có thể dùng

| Nguồn nhãn | Điểm mạnh | Hạn chế cần ghi nhận |
| --- | --- | --- |
| **Traffic tổng hợp được thiết kế trước trong staging** | Biết chắc request nào thuộc luồng người dùng hợp lệ/luồng tấn công mô phỏng | Chưa phản ánh hết mạng, hành vi và thiết bị thực |
| **Tài khoản kiểm thử nội bộ có danh tính xác nhận** | Kiểm soát được ai gửi và mục đích | Không đại diện cho mọi nhóm khách hàng |
| **Phiên đăng nhập hoàn tất xác minh mạnh** | Bằng chứng tương đối tốt về một hành trình hợp lệ | Request đã bị chặn không thể hoàn tất, gây thiên lệch chọn mẫu |
| **Ticket hỗ trợ được xác minh và điều tra bảo mật** | Nhận diện được trường hợp chặn nhầm trong production | Chỉ một phần người dùng liên hệ hỗ trợ; mẫu không ngẫu nhiên |
| **Sự kiện tấn công được xác nhận độc lập** | Dùng để đánh giá recall và rủi ro bỏ lọt | Không phải mọi request bất thường đều được phân loại chắc chắn |
| **Đánh giá thủ công có quy trình, bảo vệ quyền riêng tư** | Có thể giải quyết các trường hợp mơ hồ | Tốn công, có thể bất đồng giữa người đánh giá |

**Đừng dùng đầu ra của chính rate limiter làm nhãn thực tế.** Ví dụ “mọi request 429 đều là bot” dẫn đến FPR bằng 0 một cách vòng tròn, vì các request bị chặn nhầm cũng mang mã 429.

### Bị chặn nên không thể chứng minh đăng nhập đúng

Nếu chỉ lấy các phiên **đăng nhập thành công** làm tập yêu cầu hợp lệ, mọi request bị chặn trước KDF bị loại khỏi mẫu. Khi ấy hệ thống có thể báo FPR cực thấp một cách sai lệch, bởi những người bị chặn không có cơ hội trở thành “successful login”.

Giải pháp là kết hợp dữ liệu kiểm thử có nhãn trước, phiên được xác minh qua kênh khác, phản hồi hỗ trợ, sampling và đánh giá có kiểm soát. Với request chưa đủ bằng chứng, hãy dùng nhãn **`UNKNOWN`**, không tự điền là `BENIGN` hay `ABUSIVE`.

Những kết luận từ production cần trình bày **phương pháp gán nhãn, tỷ lệ thiếu nhãn và nguồn sai lệch**, không chỉ một con số phần trăm.

## 5. Phân loại hành động: chặn, làm chậm hay yêu cầu xác minh thêm

Nhiều hệ thống rate limiting không chỉ có hai hành động `allow` và `block`.

| Hành động | Tác động | Có phải false positive khi áp dụng nhầm? |
| --- | --- | --- |
| **Allow** | Cho request đi vào xác minh mật khẩu | Có thể là FN nếu request lạm dụng |
| **Throttle / 429** | Không xử lý ngay, yêu cầu chờ/thử lại | **Có**, nếu request hợp lệ bị hạn chế ngoài ý muốn |
| **Delay / queue** | Trì hoãn trong giới hạn, vẫn có thể xử lý | Có thể là FP về **trải nghiệm/độ trễ**, cần ngưỡng định nghĩa riêng |
| **Challenge (ví dụ MFA/kiểm tra bổ sung phù hợp)** | Yêu cầu thêm công sức trước khi tiếp tục | Có thể là FP nhẹ/mềm nếu đưa ra không cần thiết |
| **Hard block / tạm khóa** | Ngăn đăng nhập trong một khoảng thời gian | FP nặng, thường cần theo dõi riêng |

Trước khi tính FPR, hãy viết rõ **nhóm hành động nào được coi là “positive”**. Nếu phép đo A tính mọi challenge là hạn chế, còn phép đo B chỉ tính hard block, không được so sánh hai FPR như cùng một chỉ số.

Nên theo dõi **FPR theo mức độ ảnh hưởng**: `challenge_fp_rate`, `throttle_fp_rate` và `hard_block_fp_rate`. Chúng có thể chồng lấp trên cùng một request; không cộng các tỷ lệ nếu chưa định nghĩa quy tắc ưu tiên khi nhiều chính sách cùng kích hoạt.

Một challenge được đưa ra sai vẫn có chi phí, nhưng không tương đương việc khóa người dùng nhiều giờ. Nếu chỉ đo “có bị chặn vĩnh viễn hay không”, tổ chức sẽ bỏ qua nhiều ma sát thực tế.

## 6. Log những gì để đo được mà không lộ mật khẩu?

Để phân tích, cần biết **rate limiter đã quyết định gì**, **vì sao**, và **quyết định đó ảnh hưởng tới luồng xác thực thế nào**.

Một sự kiện kiểm tra chính sách có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `event_time` và `request_id` | Liên kết một quyết định với hành trình request |
| `policy_version` | Phiên bản ngưỡng, thuật toán và cấu hình |
| `rule_id` | Quy tắc kích hoạt, ví dụ theo nguồn, tài khoản hoặc nhóm rủi ro |
| `enforcement_mode` | `enforce`, `shadow` hoặc `disabled` có kiểm soát |
| `decision` | `allow`, `throttle`, `challenge` hoặc `block` |
| `decision_reason` | Mã lý do ở mức kỹ thuật, không chứa dữ liệu bí mật |
| `cohort` | Nhóm đo tổng hợp: mạng dùng chung, mobile, ứng dụng phiên bản cũ… |
| `kdf_queue_wait_ms` hoặc thời gian API | Phân tích tải và tác động với trải nghiệm |
| `ground_truth_label` và `label_source`, nếu có | Ghi **nguồn nhãn** riêng, không suy từ quyết định |
| `outcome` của hành trình xác thực | Kết quả sau cùng, nếu quan sát được; không nhầm với ground truth |

**Không log** mật khẩu ứng viên, mật khẩu sau chuẩn hóa Unicode, bản ghi Argon2id đầy đủ, salt, pepper, mã MFA, reset token hoặc request body. Địa chỉ IP, email và fingerprint thiết bị cũng là dữ liệu cần bảo vệ quyền riêng tư; nếu cần liên kết sự kiện, dùng cơ chế định danh giả được kiểm soát, quyền truy cập hạn chế và thời hạn lưu thích hợp.

Không nên dùng digest **SHA-256 trực tiếp của email/mật khẩu** làm nhãn định danh “ẩn danh”: những trường đầu vào dễ đoán có thể bị thử lại. Nếu cần pseudonym hóa một định danh có entropy thấp, cân nhắc **HMAC có khóa được quản lý riêng**, vòng đời khóa và mục đích liên kết đã xác định; không để khóa HMAC trong log.

### Cẩn trọng với rule attribution

Một request có thể vi phạm đồng thời quy tắc theo IP và quy tắc theo tài khoản. Nếu log hai sự kiện `blocked` rồi cộng tổng, có thể đếm một request **hai lần**.

Nên lưu **một quyết định cuối cùng cho mỗi request** và danh sách quy tắc có đóng góp, hoặc xác định rõ quy tắc ưu tiên. Khi đánh giá tác động riêng của một quy tắc, sử dụng **counterfactual/shadow evaluation** hoặc thử nghiệm có kiểm soát; đừng suy nguyên nhân chỉ từ rule_id xuất hiện.

## 7. Python: tính FPR, recall và precision từ dữ liệu có nhãn

Ví dụ sau dùng **dữ liệu tổng hợp** và thư viện chuẩn Python. Mỗi bản ghi tương ứng **một request được đánh giá**, có nhãn đã xác nhận độc lập và quyết định cuối cùng của policy. Không chứa mật khẩu, email, IP hoặc thông tin tài khoản.

```python
from dataclasses import dataclass
from typing import Literal


Truth = Literal["benign", "abusive"]
Decision = Literal["allow", "throttle"]


@dataclass(frozen=True)
class LabeledAttempt:
    truth: Truth
    decision: Decision


def confusion_matrix(attempts: list[LabeledAttempt]) -> dict[str, int]:
    result = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for item in attempts:
        if item.truth == "abusive" and item.decision == "throttle":
            result["tp"] += 1
        elif item.truth == "benign" and item.decision == "throttle":
            result["fp"] += 1
        elif item.truth == "abusive" and item.decision == "allow":
            result["fn"] += 1
        elif item.truth == "benign" and item.decision == "allow":
            result["tn"] += 1
        else:
            raise ValueError("Unsupported label or decision")
    return result


def safe_ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def evaluate(attempts: list[LabeledAttempt]) -> dict:
    counts = confusion_matrix(attempts)
    tp, fp = counts["tp"], counts["fp"]
    fn, tn = counts["fn"], counts["tn"]
    return {
        **counts,
        "fpr": safe_ratio(fp, fp + tn),
        "recall": safe_ratio(tp, tp + fn),
        "precision": safe_ratio(tp, tp + fp),
        "labeled_requests": len(attempts),
    }


# Dữ liệu hoàn toàn giả định, không phải log thật.
fixture = (
    [LabeledAttempt("benign", "throttle")] * 80
    + [LabeledAttempt("benign", "allow")] * 9920
    + [LabeledAttempt("abusive", "throttle")] * 450
    + [LabeledAttempt("abusive", "allow")] * 50
)

metrics = evaluate(fixture)
assert metrics["fp"] == 80
assert metrics["tn"] == 9920
assert metrics["tp"] == 450
assert metrics["fn"] == 50
assert abs(metrics["fpr"] - 0.008) < 1e-12
assert abs(metrics["recall"] - 0.90) < 1e-12

print({
    "fpr_pct": round(100 * metrics["fpr"], 2),
    "recall_pct": round(100 * metrics["recall"], 2),
    "precision_pct": round(100 * metrics["precision"], 2),
})
```

**Dự kiến in:** FPR 0,8%, recall 90% và precision khoảng 84,9%. Những giá trị này **chỉ đúng với dữ liệu giả có nhãn đầy đủ**.

Ở production, cần ghi số lượng `UNKNOWN` và tỷ lệ không được gán nhãn. Không âm thầm bỏ những request khó phân loại rồi trình bày kết quả như một đại diện không thiên lệch của mọi request. Khi phải lấy mẫu, cần mô tả chiến lược sampling và xử lý mẫu không cân bằng.

### Trường hợp thiếu mẫu số

Nếu tập dữ liệu không có request hợp lệ nào, `FP + TN = 0`. Khi ấy **FPR không xác định**, chứ không phải 0%. Tương tự, nếu không có request lạm dụng trong tập đo, recall không xác định. Mã ví dụ trả `None` để tránh báo một con số gây hiểu nhầm.

## 8. Độ bất định và khoảng tin cậy

Một tỷ lệ đo được không phải giá trị chính xác tuyệt đối, nhất là khi:

- Số request hợp lệ được gán nhãn còn ít.
- Một người hoặc một nhóm thiết bị tạo nhiều request tương quan.
- Mẫu chỉ đến từ một mạng, múi giờ hoặc giai đoạn lưu lượng.
- Nhãn được xác minh qua support hoặc challenge, khiến một số nhóm được đại diện nhiều hơn.
- Phân loại lạm dụng có lỗi, dẫn tới FP/FN quan sát bị sai.

Với quan sát độc lập lý tưởng, có thể dùng **khoảng tin cậy Wilson** cho tỷ lệ nhị thức. Ví dụ code thuần Python:

```python
import math


def wilson_interval(
    positives: int, total: int, z: float = 1.96
) -> tuple[float, float] | None:
    if total <= 0:
        return None
    if not 0 <= positives <= total:
        raise ValueError("Invalid positive count")

    p_hat = positives / total
    z2 = z * z
    denom = 1 + z2 / total
    center = (p_hat + z2 / (2 * total)) / denom
    radius = z * math.sqrt(
        p_hat * (1 - p_hat) / total + z2 / (4 * total * total)
    ) / denom
    return max(0.0, center - radius), min(1.0, center + radius)


# Ví dụ từ bộ dữ liệu tổng hợp: 80 request hợp lệ bị hạn chế
# trên 10.000 request hợp lệ có nhãn.
lower, upper = wilson_interval(80, 10_000)
print(round(lower * 100, 3), round(upper * 100, 3))
```

**Không lạm dụng khoảng tin cậy:** công thức Wilson giả định quan sát gần như độc lập và nhãn đúng. Với các request lặp của cùng người, lỗi theo mạng dùng chung, phân bố nhiều giờ khác nhau hoặc chọn mẫu có điều kiện, khoảng Wilson đơn giản có thể quá hẹp. Khi đó nên xem xét **ước lượng theo cụm người dùng/phiên, bootstrap theo cụm hoặc cách tiếp cận thống kê phù hợp**, đồng thời ghi nhận sai lệch nhãn.

**Zero FP được quan sát không chứng minh FPR bằng 0.** Nếu thử trên số lượng nhỏ, khoảng trên vẫn có thể đáng kể. Khi báo kết quả, nên đưa ra cả **số đếm, mẫu số, cửa sổ thời gian, phạm vi và phương pháp phân loại**, không chỉ phần trăm.

## 9. Vì sao một rate limiter có thể chặn nhầm?

Nguồn false positive thường là **sự không khớp giữa “đơn vị được giới hạn” và “người thật đang sử dụng hệ thống”**.

| Hiện tượng | Ví dụ hợp lệ | Rủi ro với cách giới hạn đơn giản |
| --- | --- | --- |
| **NAT / IP dùng chung** | Văn phòng có hàng trăm nhân viên dùng cùng IP công cộng | Một người tạo tải khiến mọi người khác cùng bị hạn chế |
| **Mạng di động/CGNAT** | Nhiều thuê bao chia IP hoặc đổi IP khi di chuyển | Ngưỡng theo IP gây FP hoặc theo dõi không ổn định |
| **VPN doanh nghiệp** | Nhân viên kết nối qua một gateway được quản lý | Nhiều request hợp lệ cùng tích lũy trong một bucket |
| **Thiết bị hoặc ứng dụng tự retry** | Client thử lại khi mạng chập chờn | Một hành động của người dùng sinh nhiều request |
| **Người dùng nhập sai mật khẩu** | Quên mật khẩu hoặc nhầm bố cục bàn phím | Sai mật khẩu không tự động là lạm dụng |
| **MFA hoặc đăng nhập nhiều bước** | Client tạo nhiều request cho một hành trình | Đếm mọi endpoint như một lần thử mật khẩu |
| **Tấn công vào định danh nạn nhân** | Đối thủ cố tình tạo nhiều lần thử cho account người khác | Giới hạn/khóa theo account có thể gây từ chối dịch vụ cho chủ tài khoản |
| **Sai nhận diện IP sau proxy** | Mọi request bị thấy như cùng IP của load balancer | Hầu hết lưu lượng vào chung bucket |
| **Chênh lệch đồng hồ/đếm phân tán** | Nhiều replica tăng counter không nhất quán | Rate limit kích hoạt sớm hoặc bất ngờ |
| **Retry sau 429 thiếu phối hợp** | Client bỏ qua Retry-After và gửi lại ngay | Kéo dài thời gian bị hạn chế dù người dùng không chủ ý |

### Không mặc định “một IP = một người”

IP có thể là tín hiệu vận hành hữu ích, nhưng không phải định danh cá nhân đáng tin. Hạn chế theo IP chỉ nên là **một thành phần** trong chiến lược nhiều tín hiệu. Cần đánh giá cụ thể với mạng NAT, VPN, nhà mạng di động và người dùng có quyền truy cập đặc biệt, thay vì dùng một ngưỡng cố định toàn cục rồi cho rằng mọi trường hợp vượt ngưỡng đều là bot.

Khi đứng sau reverse proxy, chỉ tin header địa chỉ nguồn từ **proxy/gateway đã cấu hình tin cậy**. Không đọc tùy tiện giá trị `X-Forwarded-For` do client tự gửi rồi dùng làm khóa rate limit; như vậy có thể tạo hành vi không nhất quán và làm sai số liệu.

### Giới hạn theo tài khoản có thể bị lợi dụng để khóa người khác

Nếu hệ thống khóa tài khoản sau vài lần sai mật khẩu bất kể ai gửi, một đối thủ có thể làm gián đoạn người dùng thật bằng cách thử sai vào định danh họ biết. Đây là dạng **attacker-induced false positive/denial of service**.

Cần tách chính sách **thử đăng nhập**, **thử khôi phục**, **MFA** và **xác minh tài khoản**, kết hợp các tín hiệu và thời gian chờ phù hợp, tránh cấm truy cập quá mức chỉ vì một nguồn không đáng tin liên tục nhập sai. Thông báo ra ngoài cũng không nên tiết lộ tài khoản có tồn tại thông qua khác biệt mã lỗi hoặc ngưỡng 429.

## 10. Shadow mode: đo chính sách mới trước khi thực thi

**Shadow mode** nghĩa là một policy ứng viên **tính quyết định như thể đang được áp dụng**, nhưng không thực sự chặn người dùng. Đây là cách hữu ích để ước lượng tác động của thay đổi mà chưa gây gián đoạn tức thì.

```mermaid
flowchart TD
    A[Request đăng nhập] --> B[Kiểm tra đầu vào]
    B --> C[Policy hiện hành - enforce]
    B --> D[Policy ứng viên - shadow]
    C --> E{Cho đi tiếp?}
    E -->|Có| F[Hàng đợi KDF có giới hạn]
    E -->|Không| G[429 / challenge theo chính sách]
    D --> H[Chỉ ghi decision giả định, không chặn]
    F --> I[Argon2id/scrypt/bcrypt/PBKDF2 verify]
    H --> J[(Metrics tổng hợp, dữ liệu kiểm định)]
    G --> J
    I --> J
    J --> K[Đánh giá FP, FN, latency và nhóm bị ảnh hưởng]
```

Một số yêu cầu quan trọng:

- **Policy shadow có state riêng:** với token bucket, sliding window hoặc fixed window, phải cập nhật bộ đếm giả định riêng. Không lấy riêng các request mà policy hiện hành cho phép rồi coi như đã quan sát toàn bộ lưu lượng.
- **Không gây tác dụng ngoài ý muốn:** shadow không gửi 429, không khóa account và không phát challenge thật.
- **Không coi shadow là dữ liệu ground truth:** nó chỉ mô phỏng quyết định; nhãn hợp lệ/lạm dụng phải lấy độc lập.
- **Không làm tăng chi phí KDF:** policy shadow chỉ tính decision, không tự chạy thêm một phép password verify giả nếu không có một thử nghiệm có kiểm soát riêng.
- **Kiểm soát cardinality và quyền riêng tư:** có thể ghi metric tổng hợp theo rule/version/cohort nhưng không xuất email/password/IP thô trong event công khai.
- **Tính đến can thiệp của policy hiện hành:** nếu policy hiện hành chặn request trước KDF, outcome sau đó không thể được quan sát. Đây là vấn đề kiểm duyệt dữ liệu (*censoring*) khi đánh giá counterfactual.

Shadow mode cho biết **policy ứng viên sẽ đánh dấu những request đã quan sát ra sao**, nhưng không tự chứng minh chính xác điều gì xảy ra nếu policy mới được bật toàn phần: hành vi bot, retry của client và phân bố tải có thể thay đổi theo phản hồi thật.

## 11. Replay theo thời gian để so sánh ngưỡng

Rate limiter thường là **bộ máy có trạng thái**. Quyết định cho request thứ năm phụ thuộc vào những request trước, nên chỉ lấy tổng request mỗi ngày để dự đoán chính xác một giới hạn theo cửa sổ là không đủ.

Để thử các ngưỡng mới trên dữ liệu có nhãn:

1. Chuẩn bị **chuỗi sự kiện tổng hợp hoặc dữ liệu đã được phép sử dụng**, gồm thứ tự thời gian, khóa bucket giả và nhãn kiểm định.
2. Duy trì một bộ đếm **độc lập cho mỗi cấu hình ứng viên**.
3. Phát lại sự kiện theo **thứ tự thời gian**, tôn trọng cách xử lý thời gian và khóa bucket.
4. Ghi quyết định shadow của từng cấu hình và tính FPR, recall, tác động người dùng.
5. Kiểm tra lại bằng shadow mode trực tiếp rồi thử nghiệm canary; replay không thay thế kiểm thử hạ tầng phân tán.

### Ví dụ Python: fixed-window shadow trên dữ liệu giả

Để dễ hiểu, ví dụ dùng **fixed window** đơn giản. Cửa sổ cố định có hiệu ứng biên, nên ví dụ **không phải một rate limiter production được khuyến nghị**. Các bucket là ký hiệu thử nghiệm, không phải email hoặc IP thật. Đoạn mã dưới đây **dùng lại `LabeledAttempt` và `evaluate()` từ mục 7**; khi chạy độc lập, đặt các định nghĩa đó trong cùng tệp thử nghiệm.

```python
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class SyntheticEvent:
    at_second: int
    bucket: str
    truth: Literal["benign", "abusive"]


def shadow_fixed_window(
    events: list[SyntheticEvent],
    window_seconds: int,
    max_events_per_window: int,
) -> list[LabeledAttempt]:
    if window_seconds <= 0 or max_events_per_window <= 0:
        raise ValueError("Invalid rate limit configuration")
    counters: dict[tuple[str, int], int] = defaultdict(int)
    decisions: list[LabeledAttempt] = []

    for event in sorted(events, key=lambda e: e.at_second):
        window_id = event.at_second // window_seconds
        key = (event.bucket, window_id)
        counters[key] += 1
        decision = (
            "throttle"
            if counters[key] > max_events_per_window
            else "allow"
        )
        decisions.append(LabeledAttempt(event.truth, decision))

    return decisions


synthetic_events = [
    SyntheticEvent(0, "shared-network", "benign"),
    SyntheticEvent(2, "shared-network", "benign"),
    SyntheticEvent(4, "shared-network", "benign"),
    SyntheticEvent(6, "shared-network", "benign"),
    SyntheticEvent(8, "shared-network", "benign"),
    SyntheticEvent(10, "isolated-test-source", "abusive"),
    SyntheticEvent(12, "isolated-test-source", "abusive"),
    SyntheticEvent(14, "isolated-test-source", "abusive"),
    SyntheticEvent(16, "isolated-test-source", "abusive"),
    SyntheticEvent(18, "isolated-test-source", "abusive"),
]

for limit in (3, 4, 5):
    decisions = shadow_fixed_window(synthetic_events, 60, limit)
    print(limit, evaluate(decisions))
```

**Cách đọc:** trong bucket `shared-network`, các request hợp lệ tới từ nhiều người có thể bị giới hạn dù mỗi người chỉ thử một lần. Nếu giảm ngưỡng, số false positive trong fixture tăng. Đồng thời, cùng ngưỡng đó có thể bắt thêm request lạm dụng ở bucket riêng. Phải đo **cả hai vế**, không chỉ số lượng request `throttle`.

Code chỉ dùng để mô phỏng, **không gửi yêu cầu mạng, không tạo tải vào dịch vụ thật và không lưu dữ liệu cá nhân**. Một hệ thống production cần xử lý đồng thời nguyên tử giữa nhiều worker, phân phối counter, quản lý clock, TTL, giới hạn bộ nhớ, Redis/storage failures và tính nhất quán khi deploy; mô phỏng fixed-window này không thay thế những kiểm thử đó.

## 12. Đo theo cohort để tìm điểm đau bị trung bình che khuất

Một FPR toàn hệ thống thấp vẫn có thể đi cùng một nhóm người dùng chịu ảnh hưởng rất lớn. Nên phân tích theo **các nhóm có ý nghĩa vận hành**, miễn là đáp ứng nguyên tắc bảo vệ dữ liệu:

| Cohort minh họa | Vấn đề có thể gặp | Câu hỏi phân tích |
| --- | --- | --- |
| Mạng doanh nghiệp dùng chung IP | Nhiều tài khoản hợp lệ chung bucket | FPR theo mạng dùng chung có cao hơn nhóm khác không? |
| Nhà mạng di động/CGNAT | IP biến động và dùng chung | Có tăng chặn nhầm vào giờ cao điểm không? |
| Người dùng có MFA | Nhiều bước xác thực | Đang đếm đúng lượt thử mật khẩu hay vô tình đếm thêm bước MFA? |
| Ứng dụng phiên bản cũ | Retry không có backoff | Có bug client làm số request cao bất thường không? |
| Người mới đăng ký hoặc khôi phục tài khoản | Dễ nhập sai, nhiều thao tác liên tiếp | Có đang chặn sai những hành trình cần hỗ trợ không? |
| Người dùng có kết nối không ổn định | Request timeout, client gửi lại | Có cơ chế idempotency/backoff hay đang đếm trùng? |
| Khung giờ/cụm máy chủ | Tải theo giờ hoặc region | Ngưỡng và counter có nhất quán giữa replica không? |

Ví dụ chỉ mang tính giả định:

| Nhóm có nhãn hợp lệ | Số request hợp lệ | FP | FPR |
| --- | ---: | ---: | ---: |
| Kết nối riêng biệt | 8.000 | 16 | 0,2% |
| Mạng dùng chung | 2.000 | 64 | 3,2% |
| **Tổng** | **10.000** | **80** | **0,8%** |

Toàn hệ thống có **FPR 0,8%**, nhưng mạng dùng chung có FPR **3,2%**. Nếu chỉ xem tổng, nhóm gặp khó khăn cao hơn 16 lần so với kết nối riêng biệt có thể bị bỏ qua.

**Lưu ý:** các nhóm trên chỉ nên được xác định bằng dữ liệu cần thiết cho mục tiêu đo và có cơ sở sử dụng hợp lệ. Không cần tự suy đoán các thuộc tính nhạy cảm của người dùng từ IP hoặc fingerprint. Với cohort có kích thước nhỏ, tránh báo cáo chi tiết có thể làm lộ hành vi cá nhân.

## 13. Giảm false positive mà không mở cửa cho tấn công

Sau khi xác nhận một nguồn FP, lựa chọn điều chỉnh phải **nhắm đúng nguyên nhân**:

| Chẩn đoán | Hướng thay đổi có thể thử | Guardrail cần giữ |
| --- | --- | --- |
| Nhiều người dùng chung IP bị chặn | Kết hợp thêm tín hiệu theo thiết kế, điều chỉnh ngưỡng theo bối cảnh, hạn chế phụ thuộc duy nhất IP | Không cho phép thử mật khẩu vô hạn trên nhiều tài khoản |
| Client gửi retry trùng | Sửa client, backoff phù hợp, nhận diện thử lại theo protocol | Không bỏ đếm những lần thử mật khẩu thực sự |
| Hard block tồn tại quá lâu | Rút ngắn thời gian chặn hoặc dùng bước xác minh bổ sung có kiểm soát | Không làm giảm khả năng ngăn tấn công tự động |
| Rate limiter theo account bị đối thủ lợi dụng | Tránh khóa cứng do lỗi từ nguồn không tin cậy; phối hợp tín hiệu | Vẫn phát hiện lạm dụng hướng vào account |
| Nhiều bước MFA bị đếm chung | Tách bucket và ngân sách cho password attempts, MFA attempts và reset | Mỗi bước vẫn có giới hạn chống brute force riêng |
| Policy mới quá nhạy sau rollout | Rollback qua version, canary lại với tập có nhãn | Không tắt toàn bộ rate limiting không giới hạn |
| KDF bị nghẽn do burst hợp lệ | Quản lý slot KDF và queue hữu hạn, mở rộng năng lực có đo đạc | Không hạ work factor password hash một cách tùy tiện |

**Không đặt mục tiêu FPR bằng 0 bằng mọi giá.** Một bộ lọc luôn `allow` cho mọi request sẽ có **FPR = 0**, nhưng đồng thời **recall = 0** trên tập có lạm dụng. Nó không còn thực hiện nhiệm vụ bảo vệ.

Tối ưu có thể được phát biểu dưới dạng:

> Giảm FPR và mức ảnh hưởng tới người dùng hợp lệ, **với điều kiện** tỷ lệ phát hiện lạm dụng, giới hạn chi phí KDF, khả năng sẵn sàng và các chỉ số bảo mật tối thiểu vẫn đạt yêu cầu.

Các ngưỡng mục tiêu là **quyết định theo rủi ro và SLO của tổ chức**, không có con số phổ quát áp dụng cho mọi ứng dụng. Với tài khoản đặc quyền hoặc hệ thống chứa dữ liệu nhạy cảm, mục tiêu và các bước xác minh bổ sung có thể nghiêm ngặt hơn.

## 14. Tính công suất: rate limiting là lớp bảo vệ trước password KDF

Một phép Argon2id có `memory_cost=65536` sử dụng **64 MiB** theo tham số bộ nhớ, chưa kể overhead. Nếu 20 phép xác minh chạy đồng thời, chỉ riêng bộ nhớ cấu hình của các phép KDF đã khoảng:

\[
20 \times 64\ \text{MiB} = 1280\ \text{MiB} \approx 1{,}25\ \text{GiB}.
\]

Giảm false positive bằng cách **cho mọi request qua KDF không giới hạn** có thể dẫn đến OOM hoặc timeout, làm hại cả người dùng hợp lệ và dịch vụ. Bên cạnh rate limiting, cần:

- **Giới hạn số phép KDF chạy đồng thời**, tính theo CPU/RAM của từng container, worker và toàn deployment.
- **Hàng đợi hữu hạn**, có timeout và phân loại lỗi quá tải.
- **Rate limiting theo nhiều lớp**, trước các thao tác tiêu tốn nhiều tài nguyên, nhưng không phụ thuộc duy nhất vào tín hiệu dễ gây chặn nhầm.
- **Benchmark** thời gian hash/verify và p50/p95/p99 toàn API; đo peak RSS/native memory và CPU throttling.
- **Mô phỏng rehash sau đăng nhập**: tài khoản hash cũ có thể phải verify rồi hash lại bằng cost mới, tăng tải tạm thời.

Không nhầm `429 Too Many Requests` do policy cố ý hạn chế với `503 Service Unavailable` do hạ tầng hoặc bộ KDF đang hết khả năng. Cả hai ảnh hưởng trải nghiệm nhưng **không được cộng mọi 503 thành false positive của rate limiter**. Theo dõi riêng lý do từng loại.

Khi áp dụng dummy verifier để giảm khả năng dò sự tồn tại tài khoản qua thời gian phản hồi, cả định danh không tồn tại cũng có thể tiêu tốn một phép KDF. Rate limiting cần bảo vệ đường đó khỏi abuse; việc giảm FP không được khiến đối thủ dùng tên ngẫu nhiên để bắt máy chủ chạy KDF vô hạn.

## 15. HTTP, UX và recovery khi người dùng bị hạn chế nhầm

Một rate limiter tốt còn phải tạo ra **đường phục hồi hợp lý**. Người dùng bị chặn nhầm không nên bị mắc kẹt vô thời hạn hoặc bị thúc đẩy thực hiện những hành động không an toàn.

### Phản hồi phù hợp

Ví dụ khi policy thực sự áp dụng hạn chế tạm thời:

```json
{
  "code": "TOO_MANY_ATTEMPTS",
  "message": "Có quá nhiều lần thử trong thời gian ngắn. Vui lòng thử lại sau.",
  "request_id": "req_example_8c"
}
```

HTTP `429` có thể đi kèm header `Retry-After` theo hợp đồng API. Client nên tôn trọng hướng dẫn chờ, tránh tự retry liên tục làm thời gian bị hạn chế kéo dài. Nếu người dùng quên mật khẩu, cung cấp luồng khôi phục tài khoản an toàn, nhưng **không biến khôi phục thành đường bỏ qua các giới hạn chống abuse**.

**Chống account enumeration:** không để việc rate limit theo tài khoản trả phản hồi rõ ràng khác nhau giữa định danh tồn tại và không tồn tại khi người gửi chưa được xác thực. Ngưỡng, trạng thái CAPTCHA/challenge, timing và side effect có thể làm lộ thông tin ngay cả khi câu chữ giống nhau.

### Biện pháp giảm tổn hại cho người bị chặn nhầm

- Cho biết **thời gian thử lại hoặc hướng dẫn chung** nếu có thể công bố an toàn.
- Tránh khóa tài khoản vô thời hạn chỉ vì một nguồn thứ ba nhập sai.
- Có kênh hỗ trợ và xác minh danh tính với mức đảm bảo phù hợp.
- Theo dõi **thời gian người dùng phục hồi** sau 429/challenge và tỷ lệ bỏ cuộc, không chỉ FP count.
- Đừng yêu cầu người dùng tắt MFA, giảm độ mạnh mật khẩu hoặc gửi mật khẩu cho nhân viên hỗ trợ.

Chỉ số tốt cần trả lời không chỉ *“bao nhiêu request bị chặn nhầm?”*, mà còn *“những người bị ảnh hưởng có thể đăng nhập lại an toàn sau bao lâu?”*.

## 16. Quy trình triển khai: baseline → shadow → canary → mở rộng

Một thay đổi chính sách giới hạn số lần thử nên được xem như thay đổi **chức năng bảo mật có ảnh hưởng trải nghiệm**, cần đo đạc và có khả năng quay lui.

**Bước 1 — Baseline.** Thu thập trạng thái quyết định hiện tại, 401/429/503, p50/p95/p99, tỷ lệ challenge, người dùng bị ảnh hưởng và công suất KDF. Xác định cửa sổ đo, đơn vị và nguồn nhãn.

**Bước 2 — Tạo bộ dữ liệu kiểm định.** Kết hợp luồng người dùng tổng hợp, ca hỗ trợ được xác minh và mẫu production được phép sử dụng; giữ nhóm `UNKNOWN` riêng. Không dùng quyết định policy làm ground truth.

**Bước 3 — Shadow policy ứng viên.** Chạy song song state và ghi quyết định giả định, không chặn thêm. Phân tích confusion matrix, nhóm FP cao và thay đổi recall.

**Bước 4 — Kiểm tra tải và mô hình đe dọa.** Với chính sách mới, điều gì xảy ra nếu lưu lượng tăng, KDF memory cost cao, cache/counter store lỗi hoặc nhiều worker hoạt động đồng thời? Không chỉ đánh giá nhãn.

**Bước 5 — Canary nhỏ có kiểm soát.** Triển khai cho một nhóm lưu lượng có khả năng quan sát và rollback. Theo dõi 429, người dùng hợp lệ bị chặn, ticket hỗ trợ, tỷ lệ đăng nhập hoàn tất và các cảnh báo abuse.

**Bước 6 — Mở rộng có điều kiện.** So với baseline/nhóm đối chứng phù hợp, đánh giá FPR, recall, p99, KDF concurrency và mất mát trải nghiệm. Chỉ mở rộng khi guardrail an ninh và vận hành đạt yêu cầu.

**Bước 7 — Rà soát định kỳ.** Mô hình lưu lượng, các mạng dùng chung, chiến thuật tấn công và cấu hình Argon2id thay đổi theo thời gian. Kiểm tra lại sau khi nâng hash cost, đổi kiến trúc proxy, triển khai MFA hoặc cập nhật client.

### Tránh hai bẫy khi thử nghiệm

**Selection bias:** nếu canary chỉ áp dụng cho nhóm người dùng ít bị spam, FPR có thể thấp hơn mà không phải do policy tốt hơn. Cần xác định rõ nhóm so sánh, khung giờ và mức tải.

**Feedback loop:** bật rate limit mới làm thay đổi số retry, hành vi bot, khả năng hoàn tất đăng nhập và cả dữ liệu dùng để gán nhãn. Kết quả shadow/replay cần được kiểm chứng dưới enforcement thật có kiểm soát.

Không tự động chọn ngưỡng mới chỉ vì giảm số lượng 429; điều đó có thể làm tăng thử đoán trực tuyến hoặc cho phép quá nhiều phép KDF chạy.

## 17. Checklist dashboard và cảnh báo vận hành

Một dashboard có thể gồm:

| Chỉ số | Phân tích | Nguyên tắc cảnh báo |
| --- | --- | --- |
| `rate_limit_decision_total` | Theo policy version, rule và action | Phát hiện spike bất thường ở 429/challenge |
| `labeled_benign_requests` và `labeled_fp_requests` | Phục vụ FPR có mẫu số đúng | Báo khi đủ mẫu hoặc có thay đổi đáng kể theo kỳ |
| `labeled_abusive_requests` và `labeled_tp_requests` | Phục vụ recall/precision | Báo khi năng lực hạn chế lạm dụng suy giảm |
| `unknown_label_fraction` | Biết phạm vi bất định | Cảnh báo khi tỷ lệ không thể phân loại tăng |
| `affected_benign_users` | Số người dùng hợp lệ bị ảnh hưởng | Theo dõi nhóm bị chặn lặp lại |
| `retry_success_after_throttle` | Khả năng phục hồi | Phát hiện người dùng không quay lại được |
| `login_request_duration_ms` | p50/p95/p99 toàn API | Guardrail trải nghiệm và tài nguyên |
| `active_kdf_operations`, peak RSS, CPU throttling | Bảo vệ công suất Argon2id/scrypt | Guardrail trước OOM/timeout |
| `auth_429_rate` và `auth_503_rate` | Phân biệt rate limit và lỗi dịch vụ | Không trộn 503 vào nhãn FP |

Một số metric chỉ đo được trên **tập có nhãn**, không thể là số liệu chắc chắn cho toàn production nếu việc gán nhãn chưa đầy đủ. Nên gắn chú thích “estimated”, “labeled cohort” hoặc phương pháp lấy mẫu tương ứng thay vì đặt tên chung gây hiểu nhầm.

Nên xem dashboard theo **khoảng thời gian và cohort**, không chỉ biểu đồ tổng. Theo dõi thay đổi sau deploy, giờ cao điểm, các khu vực mạng và phiên bản ứng dụng nếu hợp pháp/khả thi. Một policy có FPR thấp toàn hệ thống nhưng làm hỏng đăng nhập của người dùng VPN doanh nghiệp vẫn cần điều tra.

## 18. Những sai lầm đo false positive thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Lấy tổng HTTP 429 chia mọi request và gọi là FPR | Mẫu số sai, không biết request có hợp lệ hay không | Chỉ tính FPR từ request hợp lệ có nhãn |
| Coi mọi request nhập sai mật khẩu là tấn công | Người dùng quên mật khẩu bị gán là bot | Dùng nhãn độc lập và nguồn chứng cứ rõ ràng |
| Chỉ gán nhãn hợp lệ cho đăng nhập thành công | Không thấy người bị chặn trước KDF, FPR bị đánh giá thấp | Bổ sung test có nhãn trước, support và nghiên cứu có kiểm soát |
| Coi mọi request bị policy chặn là true positive | Đánh giá vòng tròn, FPR = 0 giả | Tách policy decision và ground truth |
| Đo FPR theo request nhưng trình bày như tỷ lệ người dùng | Một người bị chặn nhiều lần làm thay đổi kết quả | Báo cả request-level và user-level impact |
| Gộp hard block và challenge không quy tắc | Không so sánh được kỳ hoặc nhóm | Định nghĩa trước ngưỡng hành động và mức độ ảnh hưởng |
| Dùng tập kiểm thử quá ít rồi kết luận FPR bằng 0 | Không đủ độ tin cậy | Báo số đếm, khoảng bất định và mẫu số |
| Bỏ qua mạng dùng chung hoặc thời điểm cao điểm | FPR trung bình che nhóm chịu ảnh hưởng nặng | Phân tích cohort và khung thời gian |
| Cộng FP của từng rule khi một request kích hoạt nhiều rule | Đếm trùng | Ghi quyết định cuối cùng và attribution phù hợp |
| Shadow policy dùng chung state với enforce policy | Dữ liệu mô phỏng sai và có thể thay đổi quyết định thật | Dùng bộ đếm/state shadow độc lập |
| Replay bỏ thứ tự thời gian | Rate limiter có trạng thái trả quyết định sai | Replay theo thời gian và cửa sổ riêng từng cấu hình |
| Tự giảm chi phí Argon2id để giảm 429 | Giảm bảo vệ trước dò đoán ngoại tuyến | Sửa hạn mức/tải, giữ password hashing phù hợp |
| Chỉ nhìn FPR, bỏ qua FN/recall | Policy có thể cho gần mọi tấn công đi qua | Dùng guardrail bảo mật song song |
| Đưa email/password/IP thô vào metric | Rò rỉ bí mật, tăng cardinality | Dùng thống kê tổng hợp và liên kết được kiểm soát |
| Coi lỗi DB/secret manager là mật khẩu sai hoặc 429 | Che lỗi vận hành, đo FP sai | Phân loại 503/unavailable riêng, không fail-open |

## 19. Bài tập tự đánh giá

### Tình huống A — Sai mẫu số

Trong một giờ, API nhận 100.000 request; có 8.000 request nhận HTTP 429. Một kỹ sư báo “FPR của rate limiter là 8%”.

**Câu hỏi:** Thiếu thông tin gì?

**Gợi ý trả lời:** Chưa biết request nào hợp lệ và request nào lạm dụng. Tỷ lệ 8% là **overall throttle rate**, không phải FPR. Cần tập có nhãn và tính `FP/(FP+TN)`; cần thông báo phạm vi nhãn và tác động theo người dùng.

### Tình huống B — NAT tạo chặn nhầm

Một văn phòng có 300 nhân viên dùng một IP công cộng. Một số tài khoản nhập sai nhiều lần khiến người khác nhận 429 dù chỉ đăng nhập một lần.

**Câu hỏi:** Vấn đề thuộc về password hash hay rate limit?

**Gợi ý trả lời:** Chủ yếu là **bucket/chính sách rate limiting** gộp nhiều người dùng theo IP. Cần đo FPR theo cohort mạng dùng chung, xem xét tín hiệu và ngân sách khác, giữ chống abuse nhưng không coi một IP bằng một người.

### Tình huống C — Chỉ giữ login thành công

Pipeline đánh dấu mọi request đăng nhập thành công là benign, bỏ các request 429 vì không có kết quả verify. Báo cáo cho thấy không có FP.

**Câu hỏi:** Vì sao không đáng tin?

**Gợi ý trả lời:** Người bị chặn không thể hoàn tất login để nhận nhãn benign. Đây là **selection bias**. Cần nguồn nhãn độc lập và nhóm UNKNOWN; không loại bỏ có hệ thống những trường hợp có thể là FP.

### Tình huống D — Giảm FPR bằng cách tắt bộ lọc

Nhóm vận hành tăng threshold rất cao, làm FPR trong tập test gần bằng 0 nhưng hầu hết request lạm dụng đều qua được.

**Câu hỏi:** Có thể tuyên bố tối ưu thành công không?

**Gợi ý trả lời:** Không. Recall/khả năng chống dò đoán giảm mạnh. Phải đánh giá FP cùng TP/FN, năng lực KDF, mức abuse và mục tiêu SLO; FPR thấp không phải toàn bộ mục tiêu bảo mật.

### Tình huống E — Shadow không độc lập

Policy mới chạy ở shadow mode nhưng ghi vào cùng Redis counter của policy đang enforce. Sau khi bật shadow, lượng 429 thật tăng.

**Câu hỏi:** Sai ở đâu?

**Gợi ý trả lời:** Shadow đã **thay đổi trạng thái quyết định thật**, không còn chỉ quan sát. Cần bộ đếm/state độc lập và tách hành động thực thi khỏi counterfactual; kiểm chứng không có side effect.

### Tình huống F — Báo cáo “0 false positive” từ 20 mẫu

Một policy thử trên 20 request hợp lệ và không chặn nhầm lần nào. Nhóm phát triển nói “FPR chắc chắn bằng 0”.

**Câu hỏi:** Kết luận có cơ sở không?

**Gợi ý trả lời:** Không. Số mẫu quá ít; 0/20 là tỷ lệ quan sát chứ không chứng minh FPR thực bằng 0. Cần nhiều mẫu, đại diện đa dạng và trình bày khoảng bất định/phương pháp gán nhãn.

### Tình huống G — Phản hồi 503 bị tính thành FP

Một thời điểm secret manager không cung cấp pepper. API trả 503 và nhóm phân tích đưa mọi 503 vào số “tài khoản bị rate limit nhầm”.

**Câu hỏi:** Có đúng không?

**Gợi ý trả lời:** Không. Đây là lỗi **không thể xác minh do hạ tầng**, khác với policy cố ý hạn chế. Cần tách `AUTH_UNAVAILABLE`/503 khỏi quyết định rate limit và không bỏ pepper để cho phép đăng nhập.

### Tình huống H — FPR tổng thấp nhưng một nhóm cao

FPR tổng là 0,8%. Nhóm mạng dùng chung có FPR 3,2% còn nhóm kết nối riêng chỉ 0,2%.

**Câu hỏi:** Nên tiếp tục đánh giá gì?

**Gợi ý trả lời:** Phân tích false positive theo cohort, số người dùng bị ảnh hưởng, thời gian phục hồi, ngưỡng và tín hiệu bucket. Tập trung xử lý nguyên nhân theo mạng dùng chung, nhưng phải giữ guardrail phát hiện lạm dụng và giới hạn công suất KDF.

## 20. Checklist thực hành trước khi phát hành

1. **Định nghĩa chính xác positive:** request bị throttle/challenge/hard block theo một quy tắc đã thống nhất.
2. **Chọn đơn vị đo:** request, hành trình đăng nhập và người dùng; không dùng lẫn mẫu số.
3. **Xây bộ nhãn độc lập:** benign/abusive/unknown, ghi nguồn và giới hạn tin cậy.
4. **Không bỏ người bị chặn khỏi đánh giá:** giải quyết selection bias do không có login success.
5. **Tính đủ bốn số TP/FP/FN/TN:** theo từng policy version, cohort và cửa sổ thời gian.
6. **Báo FPR, recall, precision đúng nghĩa:** kèm số lượng mẫu, nhãn UNKNOWN và độ bất định.
7. **Tách mức độ ảnh hưởng:** challenge khác tạm hoãn, hard block, lỗi dịch vụ hoặc khóa account.
8. **Quan sát cohort:** NAT/CGNAT, VPN, retry, MFA và những nhóm có tỷ lệ chặn nhầm cao.
9. **Không log bí mật:** password, salt, pepper, verifier, token và thông tin cá nhân không cần thiết phải được loại khỏi telemetry.
10. **Thử shadow mode có state độc lập:** không tạo 429/challenge thật và không làm thay đổi counter enforce.
11. **Replay đúng thứ tự:** rate limiter có trạng thái, cửa sổ/TTL và nhiều quy tắc.
12. **Giữ guardrail bảo mật:** recall, chống brute force/credential stuffing, giới hạn CPU/RAM và KDF concurrency.
13. **Phân loại lỗi riêng:** 429 do policy, 503 do hạ tầng, 401 do thông tin đăng nhập không khớp.
14. **Canary và rollback:** so với baseline, giám sát FPR, người dùng bị ảnh hưởng, p99, tỷ lệ abandon và lạm dụng.
15. **Có đường phục hồi:** hướng dẫn retry/backoff, hỗ trợ và luồng khôi phục an toàn cho người bị chặn nhầm.
16. **Đánh giá lại sau thay đổi:** client retry, proxy, MFA, work factor Argon2id và mô hình lưu lượng có thể làm phân bố FP đổi theo.

**Đo false positive của rate limiting là đo mức độ ảnh hưởng sai tới người dùng hợp lệ, không chỉ đếm bao nhiêu HTTP 429.** Một quy trình đáng tin phải xác định nhãn độc lập, đúng mẫu số, báo cả tác động theo người dùng, so sánh với khả năng ngăn lạm dụng và kiểm thử shadow/canary dưới tải thực. Khi điều chỉnh chính sách, hãy tiếp tục bảo vệ đường xác minh mật khẩu bằng **salt riêng, Argon2id hoặc password KDF phù hợp, work factor đã benchmark, giới hạn tác vụ đồng thời và phản hồi không tiết lộ sự tồn tại tài khoản**. Nhờ đó, hệ thống giảm chặn nhầm mà không biến đăng nhập thành đường thử mật khẩu vô hạn hoặc gây quá tải máy chủ.
