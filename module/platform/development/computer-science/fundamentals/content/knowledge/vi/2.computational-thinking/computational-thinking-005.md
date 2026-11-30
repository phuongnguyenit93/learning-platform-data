# Mô hình hóa trạng thái và các phép chuyển trạng thái

> **Chương:** Tư duy tính toán  
> **Chủ đề:** Chuyển một quy trình hoặc hệ thống thay đổi theo thời gian thành mô hình có trạng thái, sự kiện, quy tắc chuyển và các điều kiện có thể kiểm tra.

Một ứng dụng thư viện nhận yêu cầu mượn sách. Khi vừa gửi yêu cầu, người đọc thấy **Chờ duyệt**; sau khi được chấp thuận, yêu cầu thành **Đang mượn**; khi trả sách, nó thành **Đã trả**. Nếu yêu cầu bị hủy trước khi được duyệt, ứng dụng hiển thị **Đã hủy**.

Những nhãn này không chỉ để trang trí giao diện. Chúng biểu thị **trạng thái** của một đối tượng tại từng thời điểm và quyết định thao tác nào được phép tiếp theo. Ví dụ, không thể trả một cuốn sách chưa được mượn; một yêu cầu đã hủy cũng không được phê duyệt tùy ý. Mô tả rõ các trạng thái và cách chúng thay đổi giúp người phát triển biến quy tắc nghiệp vụ thành thuật toán, kiểm thử và thiết kế hệ thống đáng tin cậy.

Đó là mục tiêu của **mô hình hóa trạng thái** (*state modeling*) và **phép chuyển trạng thái** (*state transition*), một công cụ quan trọng trong tư duy tính toán, logic, thuật toán, kỹ nghệ phần mềm và các hệ thống có tương tác theo thời gian.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Xác định trạng thái của một đối tượng hoặc hệ thống ở mức trừu tượng phù hợp với bài toán.
2. Phân biệt **trạng thái**, **sự kiện**, **điều kiện gác** (*guard*), **hành động** và **phép chuyển trạng thái**.
3. Biểu diễn các phép chuyển bằng sơ đồ, bảng và hàm chuyển; lập luận về trạng thái hợp lệ, trạng thái không thể tới và quy tắc bất biến.
4. Thiết kế cách xử lý sự kiện không hợp lệ, trùng lặp, chậm trễ hoặc diễn ra đồng thời.
5. Chuyển mô hình thành chương trình, kiểm thử và liên hệ với hệ điều hành, mạng, cơ sở dữ liệu.

## 2. Trạng thái là gì?

**Trạng thái** là tập hợp thông tin cần biết về một đối tượng hoặc hệ thống tại một thời điểm để xác định hành vi được phép và cách hệ thống phản ứng với sự kiện tiếp theo, trong phạm vi mô hình đang xét.

Hãy xét một phiếu mượn sách có bốn trạng thái:

| Trạng thái | Ý nghĩa | Thao tác được phép trong mô hình đơn giản |
| --- | --- | --- |
| `CHO_DUYET` | Người đọc đã gửi yêu cầu; chưa có quyết định. | Phê duyệt, từ chối hoặc hủy yêu cầu. |
| `DANG_MUON` | Yêu cầu đã được duyệt; người đọc đang mượn sách. | Ghi nhận trả sách. |
| `DA_TRA` | Sách đã được trả, quy trình mượn kết thúc. | Chỉ xem lịch sử. |
| `DA_HUY` | Yêu cầu không được thực hiện do bị hủy hoặc từ chối. | Chỉ xem lý do và lịch sử. |

Ở ví dụ này, `DA_TRA` và `DA_HUY` là **trạng thái kết thúc**: mô hình không định nghĩa phép chuyển nào từ chúng sang trạng thái khác. Đây là lựa chọn thiết kế của bài toán đang xét, không có nghĩa mọi hệ thống đều phải cấm mở lại yêu cầu.

### 2.1. Trạng thái khác dữ liệu và sự kiện như thế nào?

- **Dữ liệu** là những giá trị được lưu, ví dụ `ma_sach = "000127"` hoặc `so_ban_con = 2`.
- **Trạng thái** là góc nhìn về những giá trị có ảnh hưởng tới hành vi, ví dụ một yêu cầu đang `CHO_DUYET` và kho còn hai bản sách.
- **Sự kiện** (*event*) là một điều đã xảy ra hoặc được yêu cầu xử lý, ví dụ `PHE_DUYET` hay `TRA_SACH`.
- **Phép chuyển trạng thái** là kết quả áp dụng một sự kiện, với điều kiện thích hợp, để biến trạng thái trước thành trạng thái sau.

Sự kiện `TRA_SACH` không đồng nghĩa trạng thái `DA_TRA`. Một yêu cầu trả sách có thể được gửi khi phiếu vẫn `CHO_DUYET`; lúc đó sự kiện không hợp lệ và trạng thái không nên bị đổi.

### 2.2. Thế nào là trạng thái “đủ”?

Nếu chỉ muốn quyết định có hiển thị nút **Trả sách** hay không, nhãn `DANG_MUON` có thể là đủ. Nhưng để quyết định **có phê duyệt được yêu cầu mượn hay không**, chỉ biết `CHO_DUYET` là chưa đủ: hệ thống còn phải biết số bản sách còn khả dụng, quyền mượn của người dùng, và có thể cả giới hạn số sách đang mượn.

Vì vậy trạng thái đầy đủ của mô hình có thể là một bộ giá trị:

```text
trạng_thái_toàn_cục = (
    trạng_thái_phiếu_mượn,
    số_bản_còn,
    điều_kiện_người_mượn,
    ...
)
```

Mô hình **không cần chứa tất cả chi tiết** của thế giới thực. Nó chỉ cần giữ những thông tin liên quan tới câu hỏi đang giải. Ví dụ, màu bìa sách thường không ảnh hưởng việc phê duyệt; lịch sử nợ sách có thể ảnh hưởng. Đây là **trừu tượng hóa**: giữ lại đặc điểm cần thiết và bỏ qua chi tiết không quyết định hành vi.

Một mô hình chỉ lưu nhãn trạng thái nhưng quên biến quan trọng có thể cho cùng một đầu vào mà ra hai kết quả không giải thích được. Đó là dấu hiệu nên bổ sung dữ liệu trạng thái hoặc khai báo một **đầu vào từ môi trường**.

## 3. Phép chuyển trạng thái: sự kiện, điều kiện và hành động

Một phép chuyển thường được mô tả theo mẫu:

```text
TRẠNG THÁI TRƯỚC
    -- sự_kiện [điều_kiện_gác] / hành_động -->
TRẠNG THÁI SAU
```

Trong đó:

- **Trạng thái trước:** điểm xuất phát của phép chuyển.
- **Sự kiện kích hoạt (*trigger*):** sự kiện mà hệ thống vừa nhận hoặc phát hiện.
- **Điều kiện gác (*guard*):** biểu thức logic phải đúng để phép chuyển xảy ra.
- **Hành động (*action*):** công việc cần thực hiện khi chuyển, như cập nhật số bản sách hoặc ghi lịch sử.
- **Trạng thái sau:** kết quả mới khi phép chuyển được chấp nhận.

Ví dụ, xét quy tắc:

```text
CHO_DUYET
  -- PHE_DUYET [so_ban_con > 0 AND nguoi_muon_hop_le]
     / so_ban_con := so_ban_con - 1 -->
DANG_MUON
```

Nếu kho hết sách hoặc người dùng không đủ điều kiện, guard là `false`, nên phép chuyển này **không xảy ra**. Hệ thống có thể phản hồi lý do thất bại, yêu cầu thử lại hoặc xử lý một sự kiện khác, tùy đặc tả. Không nên âm thầm đổi trạng thái khi điều kiện chưa thỏa mãn.

### 3.1. Sơ đồ trạng thái

Sơ đồ giúp người đọc hình dung những đường đi hợp lệ:

```mermaid
stateDiagram-v2
    [*] --> CHO_DUYET: Tạo yêu cầu
    CHO_DUYET --> DANG_MUON: PHE_DUYET [còn bản và hợp lệ]
    CHO_DUYET --> DA_HUY: HUY_YEU_CAU
    CHO_DUYET --> DA_HUY: TU_CHOI
    DANG_MUON --> DA_TRA: TRA_SACH
    DA_TRA --> [*]
    DA_HUY --> [*]
```

Mũi tên `[*]` ban đầu chỉ **điểm bắt đầu** của quá trình tạo phiếu. Những nút `DA_TRA` và `DA_HUY` dẫn tới điểm kết thúc vì vòng đời của phiếu trong mô hình này đã hoàn tất.

Không có mũi tên `DA_HUY → DANG_MUON`, nên phê duyệt một phiếu đã hủy là thao tác không hợp lệ. Sơ đồ nói rõ một quy tắc mà nếu chỉ viết “ứng dụng cho phép mượn và trả sách” thì dễ bỏ sót.

### 3.2. Bảng chuyển trạng thái

Để triển khai và kiểm thử, bảng thường thuận tiện hơn sơ đồ:

| Trạng thái trước | Sự kiện | Guard | Trạng thái sau | Hành động |
| --- | --- | --- | --- | --- |
| `CHO_DUYET` | `PHE_DUYET` | `so_ban_con > 0` và người dùng hợp lệ | `DANG_MUON` | Giảm một bản khả dụng; ghi nhận phiếu mượn. |
| `CHO_DUYET` | `HUY_YEU_CAU` | Yêu cầu hủy được phép | `DA_HUY` | Ghi nhận việc hủy. |
| `CHO_DUYET` | `TU_CHOI` | Người xử lý có quyền từ chối | `DA_HUY` | Ghi nhận lý do từ chối. |
| `DANG_MUON` | `TRA_SACH` | Xác minh việc trả | `DA_TRA` | Tăng một bản khả dụng; ghi nhận ngày trả. |

Bảng trên chỉ mô tả các phép chuyển **được phép**. Những cặp trạng thái–sự kiện không xuất hiện, ví dụ `(DA_TRA, TRA_SACH)`, là **không được định nghĩa**. Trong chương trình, cần lựa chọn rõ: trả lỗi, ghi nhận sự kiện bị từ chối hay xử lý lặp an toàn nếu cùng một yêu cầu đã được ghi nhận từ trước.

Một **phép chuyển tự thân** (*self-transition*) là phép chuyển có trạng thái trước và sau cùng một nhãn. Ví dụ, từ `DANG_MUON` nhận `GUI_NHAC_HAN`, vẫn ở `DANG_MUON` nhưng ghi nhận đã gửi thông báo. Tự chuyển có thể tạo tác dụng phụ dù nhãn trạng thái không đổi; phải xác định có chấp nhận gửi lặp hay không.

## 4. Biểu diễn chính xác bằng mô hình toán học

Đối với **máy trạng thái hữu hạn** (*finite-state machine — FSM*) đơn giản, có thể mô tả:

\[
M = (S, E, \delta, s_0)
\]

Trong đó:

- \(S\) là tập các trạng thái, chẳng hạn \(\{\text{CHO\_DUYET}, \text{DANG\_MUON}, \text{DA\_TRA}, \text{DA\_HUY}\}\).
- \(E\) là tập sự kiện: \(\{\text{PHE\_DUYET}, \text{HUY\_YEU\_CAU}, \text{TU\_CHOI}, \text{TRA\_SACH}\}\).
- \(s_0\) là trạng thái ban đầu, ở đây là \(\text{CHO\_DUYET}\) sau khi tạo phiếu.
- \(\delta\) là **hàm chuyển**: nhận trạng thái và sự kiện, trả về trạng thái tiếp theo nếu phép chuyển hợp lệ.

Với cách định nghĩa này, một số cặp \((s,e)\) không có kết quả. Ta gọi \(\delta\) là **hàm bộ phận**:

\[
\delta: S \times E \rightharpoonup S.
\]

Ví dụ:

\[
\delta(\text{DANG\_MUON},\text{TRA\_SACH}) = \text{DA\_TRA}.
\]

Ngược lại, \(\delta(\text{DA\_HUY},\text{TRA\_SACH})\) không được định nghĩa.

### 4.1. Guard và biến dữ liệu mở rộng mô hình

Một máy trạng thái chỉ có nhãn trạng thái thường không diễn đạt được điều kiện như `so_ban_con > 0`. Ta có thể mở rộng mô hình bằng biến:

```text
x = (trạng_thái_phiếu, so_ban_con, ...)
```

Và định nghĩa:

\[
\delta(x,e) = x'
\]

chỉ khi guard của phép chuyển tương ứng là đúng. Đây là cách nhìn của **máy trạng thái hữu hạn mở rộng** (*extended finite-state machine — EFSM*). Khi biến có miền giá trị lớn, tập trạng thái cụ thể có thể rất lớn hoặc không còn hữu hạn theo giả định mô hình; lúc này sơ đồ dùng các nhãn cùng guard để tránh liệt kê từng tổ hợp.

Cần phân biệt:

1. **Trạng thái điều khiển:** các pha `CHO_DUYET`, `DANG_MUON`, ...
2. **Biến trạng thái:** số lượng sách còn, hạn trả, số lần gia hạn, ...
3. **Đầu vào/sự kiện:** yêu cầu phê duyệt, tín hiệu trả sách, thời gian hiện tại được đưa vào quy tắc, ...

Nếu môi trường ảnh hưởng quyết định, mô hình phải thể hiện nó dưới dạng biến đã biết hoặc đầu vào của phép chuyển. Khi tất cả thông tin đó xác định và quy tắc ưu tiên rõ ràng, mô hình có thể là **tất định**: cùng trạng thái và cùng sự kiện/đầu vào hợp lệ luôn dẫn tới cùng kết quả.

Một mô hình **không tất định** có thể cho phép nhiều trạng thái tiếp theo từ cùng một tình huống trừu tượng. Đây là công cụ lý thuyết hữu ích khi mô tả nhiều khả năng chưa biết, chẳng hạn gói tin có thể tới hoặc bị mất; nó không nhất thiết có nghĩa chương trình thực hiện phép chọn ngẫu nhiên.

### 4.2. Dãy chuyển và tính đạt tới

**Vết thực thi** (*execution trace*) là chuỗi các trạng thái và sự kiện theo thời gian:

```text
CHO_DUYET
  -- PHE_DUYET -->
DANG_MUON
  -- TRA_SACH -->
DA_TRA
```

Một trạng thái là **đạt tới được** (*reachable*) nếu có ít nhất một dãy chuyển hợp lệ từ trạng thái ban đầu dẫn tới nó.

Ví dụ, `DA_TRA` có thể đạt tới qua `CHO_DUYET → DANG_MUON → DA_TRA`; còn một “trạng thái” giả định `DA_TRA_VA_DANG_MUON` không thuộc tập trạng thái đã định nghĩa. Trạng thái không đạt tới do cấu hình sai hoặc vì không có đường đi hợp lệ thường gợi ý một quy tắc thiếu sót, một trạng thái thừa hoặc một sai sót trong dữ liệu ban đầu.

Sự khác biệt giữa *tập trạng thái có thể tưởng tượng* và *tập trạng thái có thể đạt tới* rất quan trọng khi kiểm chứng chương trình.

## 5. Thiết kế mô hình từ yêu cầu thực tế

Quy trình sau áp dụng được cho vòng đời một phiếu mượn, đơn hàng, phiên đăng nhập, công việc nền hoặc kết nối mạng.

### Bước 1 — Chọn đối tượng và ranh giới

Hãy xác định “trạng thái của **cái gì**?”. Ở ví dụ trên là **một phiếu mượn**, không phải toàn bộ thư viện. Trạng thái tồn kho là dữ liệu chung có thể ảnh hưởng nhiều phiếu, không nên lẫn lộn nhãn của một phiếu với nhãn của sách hoặc người dùng.

Một câu đặc tả rõ:

> “Theo dõi vòng đời của một phiếu mượn từ lúc yêu cầu được tạo tới lúc bị hủy hoặc sách được trả.”

### Bước 2 — Liệt kê các trạng thái khác nhau về hành vi

Đặt câu hỏi: khi ở trạng thái này, thao tác nào hợp lệ và điều kiện nào cần đúng? Nếu hai nhãn có mọi quy tắc giống nhau, có thể chúng không cần tách riêng. Ngược lại, nếu cùng một nhãn mà hệ thống có các quyền thao tác rất khác nhau, mô hình có thể đang thiếu trạng thái hoặc biến.

Đừng vội tạo trạng thái riêng cho mọi cờ hoặc thuộc tính. Ví dụ, “đang mượn và đã nhắc hạn” có thể được biểu diễn bằng `trang_thai = DANG_MUON` cùng `da_nhac_han = true`, thay vì tạo một nhãn mới cho mọi tổ hợp.

### Bước 3 — Liệt kê sự kiện và nguồn phát

Phân biệt **lệnh** (*command*) “hãy duyệt phiếu” với **sự kiện** theo nghĩa đã xảy ra “phiếu được duyệt”. Một yêu cầu `PHE_DUYET` có thể thất bại khi hết sách; chỉ sau khi được chấp nhận mới có sự kiện nghiệp vụ “đã phê duyệt”. Trong ví dụ học thuật, ta dùng từ “sự kiện” cho tín hiệu đầu vào, nhưng khi thiết kế hệ thống thực cần phân biệt rõ hai loại thông điệp này.

| Tín hiệu | Nguồn có thể phát | Cần kiểm tra |
| --- | --- | --- |
| `PHE_DUYET` | Thủ thư hoặc dịch vụ duyệt | Quyền duyệt, số bản còn, điều kiện người mượn. |
| `HUY_YEU_CAU` | Người đọc | Người yêu cầu có quyền hủy, phiếu còn chờ duyệt. |
| `TU_CHOI` | Thủ thư | Người xử lý được phép từ chối, lý do hợp lệ. |
| `TRA_SACH` | Nhân viên hoặc máy nhận sách | Đúng phiếu, đúng cuốn, thao tác trả chưa ghi nhận. |

### Bước 4 — Viết guard và hành động

Mọi mũi tên trên sơ đồ cần được giải thích bằng quy tắc có thể kiểm tra được. Ví dụ:

```text
Điều kiện trước:
    phiếu.trạng_thái = CHO_DUYET
    số_bản_còn > 0
    người_mượn_hợp_lệ = true

Chuyển:
    phiếu.trạng_thái := DANG_MUON
    số_bản_còn := số_bản_còn - 1

Điều kiện sau:
    phiếu.trạng_thái = DANG_MUON
    số_bản_còn_mới = số_bản_còn_cũ - 1
```

Đây là một dạng **tiền điều kiện** (*precondition*) và **hậu điều kiện** (*postcondition*). Tiền điều kiện mô tả lúc nào thao tác được dùng; hậu điều kiện mô tả điều phải đúng sau khi thao tác hoàn tất thành công.

### Bước 5 — Xác định bất biến

**Bất biến** (*invariant*) là thuộc tính phải luôn đúng ở các trạng thái hợp lệ của hệ thống. Ví dụ:

- Số bản còn khả dụng không âm: \(available \ge 0\).
- Một phiếu đã `DA_TRA` không đồng thời ở `DANG_MUON`.
- Trong mô hình không cho mượn vượt kho, tổng số bản khả dụng và số bản đang mượn bằng tổng số bản có thể lưu thông, **nếu** không có trạng thái giữ chỗ, mất hoặc hư hỏng, và dữ liệu tổng số bản không bị điều chỉnh ngoài quy trình.
- Chỉ phiếu ở `DANG_MUON` mới được ghi nhận phép chuyển `TRA_SACH`.

Bất biến khác với quy tắc giao diện: ẩn nút “Trả sách” chỉ giúp người dùng thao tác đúng, nhưng không bảo vệ hệ thống nếu một yêu cầu trái phép được gửi trực tiếp tới API. Bất biến phải được bảo vệ tại nơi cập nhật dữ liệu có thẩm quyền.

### Bước 6 — Thiết kế lỗi và trường hợp biên

Các tình huống cần quyết định rõ:

- Hết sách khi phê duyệt: giữ `CHO_DUYET` và báo hết sách, hay chuyển sang một trạng thái “Chờ bổ sung” nếu nghiệp vụ yêu cầu?
- Yêu cầu hủy được gửi đúng lúc nhân viên phê duyệt: thao tác nào được chấp nhận trước?
- Phiếu đã `DA_TRA` mà nhận lại sự kiện `TRA_SACH`: báo trùng, trả cùng kết quả hay ghi lỗi?
- Nếu hệ thống gặp lỗi giữa lúc giảm số bản và ghi phiếu, dữ liệu được phục hồi như thế nào?
- Nếu người dùng không còn đủ quyền, lời gọi API có bị từ chối trước khi chuyển trạng thái?

Không có một đáp án cố định cho mọi hệ thống. Giá trị của mô hình là bắt buộc những lựa chọn ấy trở nên **rõ ràng và kiểm chứng được**.

## 6. Hiện thực máy trạng thái bằng Python

Để tách logic chuyển trạng thái khỏi lưu trữ và giao diện, ta có thể viết **hàm chuyển thuần**: nhận trạng thái và sự kiện, trả về trạng thái mới mà không trực tiếp gửi mạng hay ghi cơ sở dữ liệu.

Ví dụ dưới đây mô hình hóa **một phiếu mượn cùng số bản khả dụng của một đầu sách**. Nó minh họa quy tắc ở mức một tiến trình; một hệ thống nhiều người dùng còn cần cơ chế đồng bộ dữ liệu như ở phần sau.

```python
from dataclasses import dataclass
from enum import Enum, auto


class TrangThai(Enum):
    CHO_DUYET = auto()
    DANG_MUON = auto()
    DA_TRA = auto()
    DA_HUY = auto()


class SuKien(Enum):
    PHE_DUYET = auto()
    HUY_YEU_CAU = auto()
    TU_CHOI = auto()
    TRA_SACH = auto()


@dataclass(frozen=True)
class DuLieu:
    trang_thai: TrangThai
    so_ban_con: int


def chuyen(du_lieu: DuLieu, su_kien: SuKien, *,
           nguoi_muon_hop_le: bool = False) -> DuLieu:
    """Trả về trạng thái mới hoặc ném lỗi nếu chuyển không hợp lệ."""
    if du_lieu.so_ban_con < 0:
        raise ValueError("Dữ liệu kho không hợp lệ")

    if du_lieu.trang_thai == TrangThai.CHO_DUYET:
        if su_kien == SuKien.PHE_DUYET:
            if not nguoi_muon_hop_le:
                raise ValueError("Người mượn không đủ điều kiện")
            if du_lieu.so_ban_con == 0:
                raise ValueError("Đã hết sách")
            return DuLieu(
                trang_thai=TrangThai.DANG_MUON,
                so_ban_con=du_lieu.so_ban_con - 1,
            )

        if su_kien in (SuKien.HUY_YEU_CAU, SuKien.TU_CHOI):
            return DuLieu(TrangThai.DA_HUY, du_lieu.so_ban_con)

    if (du_lieu.trang_thai == TrangThai.DANG_MUON
            and su_kien == SuKien.TRA_SACH):
        return DuLieu(TrangThai.DA_TRA, du_lieu.so_ban_con + 1)

    raise ValueError(
        f"Không cho phép {su_kien.name} khi ở "
        f"{du_lieu.trang_thai.name}"
    )


# Một đường đi hợp lệ
ban_dau = DuLieu(TrangThai.CHO_DUYET, so_ban_con=2)
da_duyet = chuyen(
    ban_dau, SuKien.PHE_DUYET, nguoi_muon_hop_le=True
)
da_tra = chuyen(da_duyet, SuKien.TRA_SACH)

assert da_duyet == DuLieu(TrangThai.DANG_MUON, 1)
assert da_tra == DuLieu(TrangThai.DA_TRA, 2)
assert ban_dau.so_ban_con == 2  # Đầu vào không bị sửa đổi
```

Điểm đáng chú ý:

1. `Enum` chỉ cho phép dùng các tên trạng thái/sự kiện đã khai báo, giúp tránh sai khác giữa nhiều chuỗi tự do.
2. `@dataclass(frozen=True)` tạo đối tượng dữ liệu không thể gán lại trường sau khi tạo trong cách dùng thông thường; hàm `chuyen` tạo giá trị mới thay vì sửa đối tượng cũ.
3. Điều kiện gác được kiểm tra **trước** khi thay đổi dữ liệu.
4. Những phép chuyển không có trong bảng bị từ chối bằng lỗi rõ ràng.
5. Vì hàm không có tác dụng phụ bên ngoài, có thể kiểm thử riêng từng trường hợp một cách đơn giản.

Hàm này cố ý đơn giản: nó chưa định nghĩa danh tính người thực hiện, quyền từ chối/hủy, hạn trả, lịch sử giao dịch, hay bảo đảm nguyên tử khi nhiều yêu cầu cùng cập nhật kho. Những trách nhiệm ấy phải được bổ sung ở lớp phù hợp khi triển khai hệ thống thật.

### 6.1. Không dùng nhiều biến Boolean để thay thế trạng thái loại trừ nhau

Một cách thiết kế dễ gây lỗi:

```python
# Có thể tạo trạng thái mâu thuẫn:
da_duyet = True
da_huy = True
da_tra = True
```

Ba biến Boolean độc lập cho \(2^3 = 8\) tổ hợp, trong khi vòng đời phiếu trên chỉ có bốn trạng thái loại trừ nhau. Phần lớn tổ hợp không có ý nghĩa. Dùng một `Enum` cho **pha chính** sẽ làm miền trạng thái hợp lệ rõ hơn.

Tuy nhiên, không phải mọi thuộc tính đều phải nhét vào cùng Enum. Ví dụ `da_gui_thong_bao` có thể là một cờ độc lập với việc phiếu đang `DANG_MUON`, nếu hành vi nghiệp vụ cần theo dõi cờ đó. Quy tắc chọn mô hình là: dùng một trạng thái loại trừ nhau cho các **pha loại trừ nhau**, và dùng biến riêng cho các chiều thông tin độc lập thật sự.

## 7. Kiểm chứng bằng bất biến, tính an toàn và tính tiến triển

Một mô hình đẹp về mặt sơ đồ chưa đủ. Ta phải xem tất cả đường đi hợp lệ có đáp ứng điều mong muốn không.

### 7.1. Tính an toàn (*safety*)

Tính an toàn phát biểu rằng **điều xấu không được xảy ra**. Ví dụ:

- Không cho mượn khi kho không còn bản khả dụng.
- Không có bản ghi số lượng sách âm.
- Không thực hiện chuyển `DA_HUY → DANG_MUON` ngoài quy trình.
- Không cho người thiếu quyền phê duyệt phiếu.

Trong ví dụ Python, giả sử đầu vào hợp lệ có `so_ban_con >= 0`. Nếu phê duyệt, hàm chỉ giảm một khi `so_ban_con > 0` nên kết quả vẫn không âm. Các phép chuyển khác giữ nguyên hoặc tăng số bản. Vì vậy, **trong phạm vi một lời gọi tuần tự của hàm**, bất biến không âm được duy trì.

Lập luận này có dạng **quy nạp theo số bước chuyển**:

1. Bất biến đúng ở trạng thái ban đầu.
2. Với mỗi phép chuyển hợp lệ, nếu bất biến đúng trước bước thì nó vẫn đúng sau bước.
3. Do đó bất biến đúng sau mọi dãy phép chuyển hợp lệ bắt đầu từ trạng thái ban đầu.

Nếu một phép chuyển mới được thêm vào mà không xét lại bước 2, kết luận bảo đảm có thể không còn đúng.

### 7.2. Tính tiến triển (*liveness*)

Tính tiến triển phát biểu rằng **điều tốt cuối cùng sẽ xảy ra** trong những giả định nhất định. Ví dụ: “mọi phiếu `CHO_DUYET` được hệ thống xử lý cuối cùng sẽ nhận quyết định, nếu có người xử lý, dịch vụ hoạt động và yêu cầu không bị bỏ quên”.

Không thể suy ra tính tiến triển chỉ từ bảng trạng thái. Nếu không ai duyệt phiếu, nó có thể ở `CHO_DUYET` mãi mãi. Muốn bảo đảm một yêu cầu không chờ vô hạn, hệ thống có thể thêm thời hạn xử lý, sự kiện hết hạn và tác vụ theo dõi; đồng thời cần giả định về việc bộ lập lịch và dịch vụ thực sự chạy.

### 7.3. Kẹt trạng thái và trạng thái kết thúc

**Bế tắc trong mô hình** (*deadlock*) có thể xảy ra khi hệ thống còn cần tiến triển nhưng không có phép chuyển nào có thể thực hiện. Không nên gọi `DA_TRA` là bế tắc: đó là trạng thái kết thúc **chủ đích**. Ngược lại, một phiếu chờ duyệt trong quy trình bắt buộc phải hoàn tất nhưng không có người xử lý hoặc cơ chế hết hạn có thể là vấn đề tiến triển.

Trong hệ thống đồng thời, “deadlock” còn có nghĩa cụ thể là các luồng/tiến trình chờ tài nguyên lẫn nhau tạo thành vòng chờ. Khái niệm liên quan nhưng cần phân biệt với một trạng thái kết thúc hợp lệ.

## 8. Thời gian: trạng thái hiện tại và điều kiện suy ra

Một câu hỏi thường gặp: **“Quá hạn” có nhất thiết là một trạng thái riêng?**

Giả sử phiếu có:

```text
trang_thai = DANG_MUON
han_tra = 2026-12-05T17:00:00+07:00
```

Tại thời điểm đánh giá, ta có thể tính:

```text
qua_han = (trang_thai == DANG_MUON) AND (hien_tai > han_tra)
```

Trong cách thiết kế này, “quá hạn” là một **điều kiện suy ra** từ trạng thái và thời gian, không nhất thiết phải lưu thành một nhãn riêng. Cùng một phiếu có thể đang mượn và quá hạn đồng thời, nên gộp cả hai khái niệm vào một Enum có thể gây khó diễn đạt.

Nếu nghiệp vụ yêu cầu quy trình riêng khi quá hạn — ví dụ gửi cảnh báo một lần, áp dụng mức phạt, hoặc chuyển hồ sơ sang xử lý đặc biệt — mô hình có thể thêm sự kiện `HET_HAN`, biến `da_nhac_han` hoặc một máy trạng thái phụ. Điều quan trọng là nêu rõ **thời điểm nào** được coi là quá hạn và ai phát sinh/ghi nhận sự kiện.

**Lưu ý:** thời gian hệ thống và múi giờ phải được xử lý nhất quán. Một giá trị giờ không kèm ngày/múi giờ có thể không đủ để xác định “đã quá hạn”. Khi kiểm thử, nên cho phép truyền “thời gian hiện tại” vào hàm thay vì phụ thuộc hoàn toàn vào đồng hồ máy.

## 9. Nhiều đối tượng và các sự kiện xảy ra đồng thời

Trạng thái của một phiếu là vấn đề cục bộ; số sách còn lại là dữ liệu chung cho nhiều phiếu. Đây là ranh giới nơi mô hình trạng thái gặp bài toán **đồng thời**.

Giả sử còn đúng một bản sách, có hai phiếu A và B đều `CHO_DUYET`:

```text
Ban đầu: available = 1
Nhân viên A đọc available = 1
Nhân viên B đọc available = 1
Nhân viên A phê duyệt A
Nhân viên B cũng phê duyệt B
Kết quả có nguy cơ: hai phiếu được duyệt cho một bản sách
```

Kiểm tra `available > 0` trên mỗi bản sao dữ liệu riêng lẻ không đủ. Điều cần bảo đảm là **kiểm tra điều kiện và cập nhật số lượng được xử lý nguyên tử** tại nơi sở hữu dữ liệu, đồng thời phối hợp việc ghi trạng thái phiếu.

### 9.1. Mô hình trạng thái tổng thể

Khi có nhiều phiếu, trạng thái toàn cục có thể viết:

\[
X = (\text{trạng thái A},\text{trạng thái B},\text{số bản còn},\ldots).
\]

Một phép chuyển của A có thể thay đổi cả `trạng_thái_A` lẫn `số_bản_còn`. Sau đó phép chuyển của B phải quan sát giá trị tồn kho đã được cập nhật theo cơ chế nhất quán.

Khi ghép nhiều máy trạng thái độc lập, số tổ hợp có thể tăng rất nhanh. Nếu mỗi đối tượng có 4 trạng thái, \(n\) đối tượng có tối đa \(4^n\) tổ hợp nhãn trước khi áp dụng ràng buộc. Đây là **bùng nổ không gian trạng thái** (*state-space explosion*) và là lý do cần trừu tượng hóa, phân rã, bất biến và công cụ kiểm chứng phù hợp.

### 9.2. Giao dịch cơ sở dữ liệu và cập nhật có điều kiện

Một ví dụ thao tác cập nhật số bản khả dụng trong cơ sở dữ liệu quan hệ:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = '000127'
  AND available_copies > 0;
```

Ứng dụng cần kiểm tra số hàng được cập nhật; nếu bằng 0, yêu cầu không được phê duyệt theo điều kiện trên. Việc cập nhật tồn kho và chuyển phiếu sang `DANG_MUON` cần được phối hợp trong **cùng giao dịch** nếu cùng cơ sở dữ liệu hỗ trợ giao dịch thích hợp, hoặc qua một cơ chế bảo đảm nhất quán được thiết kế rõ nếu dữ liệu phân tán ở nhiều dịch vụ.

Ví dụ SQL chỉ thể hiện một phần thao tác; chưa phải quy trình mượn sách hoàn chỉnh. Ngoài số hàng cập nhật, còn phải kiểm tra quyền, danh tính phiếu, giao dịch, lỗi khi ghi lịch sử và các chính sách nghiệp vụ.

### 9.3. Thứ tự sự kiện có thể thay đổi kết quả

Hai sự kiện `HUY_YEU_CAU` và `PHE_DUYET` tới gần như đồng thời có thể dẫn tới hai kết quả khác nhau:

| Thứ tự được chấp nhận | Kết quả trong mô hình |
| --- | --- |
| Hủy trước, duyệt sau | Phiếu chuyển `DA_HUY`; phê duyệt sau đó bị từ chối. |
| Duyệt trước, hủy sau | Phiếu chuyển `DANG_MUON`; hủy yêu cầu theo quy tắc chỉ hủy khi chờ duyệt bị từ chối. |

Một hệ thống đúng cần quy định điểm quyết định thứ tự ở nơi cập nhật trạng thái, kiểm tra điều kiện trên **trạng thái mới nhất**, và bảo đảm không chấp nhận cả hai thao tác trái ngược. Quy tắc có thể dựa trên khóa giao dịch, cập nhật có điều kiện, số phiên bản (*optimistic concurrency control*) hoặc những cơ chế tương đương.

Một máy trạng thái cục bộ với hàm đúng chưa đủ chứng minh hệ thống đồng thời đúng. Ta còn phải nghiên cứu cách các phép chuyển được **tuần tự hóa hoặc phối hợp** trong môi trường thực.

## 10. Trùng sự kiện, thử lại và lỗi một phần

Khi ứng dụng gửi yêu cầu phê duyệt, máy chủ có thể xử lý thành công nhưng kết nối bị ngắt trước khi phản hồi tới người dùng. Ứng dụng thử lại cùng yêu cầu. Nếu cứ nhận `PHE_DUYET` là trừ tồn kho, có thể trừ hai lần.

Cách xử lý phụ thuộc ngữ nghĩa mong muốn:

- **Từ chối phép chuyển không hợp lệ:** nếu phiếu đã `DANG_MUON`, lệnh phê duyệt lần hai bị từ chối. Cách này ngăn một số cập nhật sai, nhưng ứng dụng cần biết vì sao phản hồi khác lần đầu.
- **Xử lý yêu cầu lặp an toàn:** dùng mã định danh duy nhất cho thao tác (*idempotency key*) và lưu kết quả xử lý, để cùng một thao tác gửi lại không tạo thêm lần cập nhật.
- **Đảm bảo hiệu ứng nghiệp vụ đúng một lần:** cần thiết kế phối hợp giữa nơi nhận lệnh, nơi lưu trạng thái và kết quả đã xử lý. Việc truyền thông điệp có thể xảy ra nhiều lần; không nên mặc định mạng tự bảo đảm lệnh chỉ đến một lần.

**Tính lũy đẳng** (*idempotency*) của một thao tác nghĩa là áp dụng lặp lại nó có cùng tác động như áp dụng một lần theo ngữ nghĩa đã định. “Trả về cùng kết quả cho cùng mã yêu cầu” là một cách thiết kế API lũy đẳng; chỉ đơn giản nuốt mọi lỗi ở trạng thái hiện tại chưa chắc đủ.

### 10.1. Ghi lịch sử và tái dựng trạng thái

Hệ thống có thể lưu **trạng thái hiện tại**, chẳng hạn `DANG_MUON`, và thêm **lịch sử sự kiện**:

```text
10:00 TAO_YEU_CAU (phiếu #M41)
10:05 DA_PHE_DUYET (phiếu #M41)
16:10 DA_TRA_SACH (phiếu #M41)
```

Nhờ lịch sử, người vận hành có thể biết *vì sao* phiếu có trạng thái hiện tại. Trong kiến trúc **event sourcing**, chuỗi sự kiện là nguồn sự thật để tái dựng trạng thái; nhưng không phải hệ thống có nhật ký sự kiện nào cũng dùng event sourcing. Thiết kế lưu lịch sử, xử lý lỗi khi ghi và cách tái dựng phụ thuộc yêu cầu riêng.

Khi thiết kế máy trạng thái, nên xác định sự khác biệt giữa:

1. **Yêu cầu đầu vào:** “Hãy phê duyệt phiếu”.
2. **Quyết định:** “Có chấp nhận thao tác này trong trạng thái hiện tại hay không?”.
3. **Sự kiện nghiệp vụ đã xảy ra:** “Phiếu đã được phê duyệt”.
4. **Trạng thái mới:** `DANG_MUON` và dữ liệu liên quan.

Phân biệt các tầng này giúp suy luận đúng khi cần thử lại, đối soát hay khắc phục sau lỗi.

## 11. Kiểm thử theo mô hình trạng thái

Kiểm thử từng hàm mà không dựa trên sơ đồ/bảng chuyển dễ bỏ qua đường đi hoặc sự kiện trái phép. Từ mô hình, ta có thể lập bộ kiểm thử có hệ thống.

### 11.1. Kiểm thử các phép chuyển hợp lệ

| Trạng thái đầu | Sự kiện / dữ liệu | Kết quả kỳ vọng |
| --- | --- | --- |
| `CHO_DUYET`, còn 2 bản | Phê duyệt, người mượn hợp lệ | `DANG_MUON`, còn 1 bản. |
| `CHO_DUYET`, còn 2 bản | Hủy yêu cầu | `DA_HUY`, vẫn còn 2 bản. |
| `CHO_DUYET`, còn 2 bản | Từ chối | `DA_HUY`, vẫn còn 2 bản. |
| `DANG_MUON`, còn 1 bản | Trả sách | `DA_TRA`, còn 2 bản. |

### 11.2. Kiểm thử chuyển không hợp lệ và biên

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Phê duyệt khi còn 0 bản | Từ chối; không giảm kho và không chuyển `DANG_MUON`. |
| Phê duyệt khi người mượn không hợp lệ | Từ chối; giữ nguyên dữ liệu. |
| Trả sách khi phiếu `CHO_DUYET` | Từ chối phép chuyển. |
| Phê duyệt khi phiếu đã `DA_HUY` | Từ chối phép chuyển. |
| Trả sách lần hai sau `DA_TRA` | Không cộng kho thêm lần nữa. |
| Trạng thái đầu vào có `so_ban_con = -1` | Báo dữ liệu không hợp lệ. |
| Hai yêu cầu duyệt cùng một bản | Chỉ một yêu cầu được chấp nhận theo giao dịch nhất quán. |

Một số kỹ thuật kiểm thử:

- **Bao phủ trạng thái:** thử ghé thăm mỗi trạng thái hợp lệ.
- **Bao phủ phép chuyển:** thử đi qua mỗi mũi tên của sơ đồ ít nhất một lần.
- **Bao phủ cặp phép chuyển:** kiểm tra các cặp bước liên tiếp để phát hiện lỗi phụ thuộc lịch sử.
- **Kiểm thử guard:** thử cả trường hợp guard đúng và sai, nhất là ranh giới `0` và `1`.
- **Kiểm thử thuộc tính:** sinh nhiều chuỗi sự kiện, xác nhận bất biến như `so_ban_con >= 0` vẫn đúng với mọi bước hợp lệ.
- **Kiểm thử đồng thời:** phát sinh các lệnh xung đột gần nhau và xác nhận số phiếu duyệt, tồn kho, lịch sử đều nhất quán.

**Bao phủ các mũi tên không chứng minh hệ thống hoàn toàn đúng.** Guard, dữ liệu biên, đồng thời và lỗi một phần vẫn cần kiểm thử riêng; với hệ thống quan trọng có thể dùng thêm phương pháp kiểm chứng hình thức.

## 12. Phân biệt sơ đồ trạng thái với sơ đồ luồng

Hai loại sơ đồ có liên quan nhưng phục vụ các câu hỏi khác nhau.

| Tiêu chí | Sơ đồ luồng (*flowchart*) | Sơ đồ trạng thái (*state diagram*) |
| --- | --- | --- |
| Trọng tâm | Các bước và điều kiện của **quy trình xử lý**. | Vòng đời và các **trạng thái có thể tồn tại** của đối tượng. |
| Nút | Bước xử lý, đầu vào/đầu ra, quyết định. | Trạng thái hoặc nhóm trạng thái. |
| Mũi tên | Luồng điều khiển chuyển từ bước này sang bước khác. | Phép chuyển do sự kiện và guard kích hoạt. |
| Hữu ích khi | Mô tả thuật toán tính tổng, tìm kiếm, xác thực dữ liệu. | Mô tả phiên đăng nhập, đơn hàng, kết nối mạng, tiến trình. |

Ví dụ, thuật toán xử lý lệnh `PHE_DUYET` có thể dùng sơ đồ luồng với các bước “kiểm tra quyền → kiểm tra kho → cập nhật”. Còn vòng đời của phiếu từ `CHO_DUYET` tới `DA_TRA` hợp với sơ đồ trạng thái. Một hệ thống lớn thường cần **cả hai**: sơ đồ trạng thái xác định phép chuyển hợp lệ, sơ đồ luồng hoặc mã chương trình chỉ ra cách thực hiện từng phép chuyển.

### Máy trạng thái và quy trình xử lý liên tục

Không phải mọi bài toán đều cần một FSM. Bài toán tính giá trị trung bình của mảng thường được mô tả bằng vòng lặp và biến tích lũy, dù vẫn có thể xem biến ấy là một dạng trạng thái của phép tính. Mô hình trạng thái đặc biệt hữu ích khi **hành vi phụ thuộc lịch sử**, nhiều loại sự kiện được xử lý theo thời gian, hoặc có những trạng thái chờ/kết thúc rõ ràng.

## 13. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

Khái niệm trạng thái không chỉ xuất hiện trong ứng dụng thư viện:

| Lĩnh vực | Đối tượng có trạng thái | Ví dụ phép chuyển | Điều cần chú ý |
| --- | --- | --- | --- |
| **Hệ điều hành** | Tiến trình/luồng | `READY → RUNNING` khi được CPU lập lịch; `RUNNING → WAITING` khi chờ I/O. | Lịch lập CPU, tài nguyên và đồng bộ. |
| **Mạng** | Kết nối TCP | Các trạng thái như `LISTEN`, `SYN_SENT`, `ESTABLISHED` và `TIME_WAIT`. | Thông điệp có thể tới trễ, mất, lặp; phải tuân thủ giao thức. |
| **Cơ sở dữ liệu** | Giao dịch | `ACTIVE → COMMITTED` hoặc `ACTIVE → ABORTED` trong một mô hình đơn giản. | Nguyên tử, cô lập, nhất quán và phục hồi. |
| **Ứng dụng web** | Phiên đăng nhập | `CHUA_DANG_NHAP → DA_XAC_THUC → HET_PHIEN`. | Thời hạn, quyền, thu hồi phiên và đăng nhập đồng thời. |
| **Hệ thống nền** | Công việc trong hàng đợi | `CHO_XU_LY → DANG_CHAY → HOAN_TAT` hoặc `THAT_BAI`. | Thử lại, xử lý trùng, giới hạn số lần thất bại. |

Các tên trạng thái trong bảng chỉ là **minh họa** cho những mô hình cụ thể, không phải danh sách đầy đủ của mọi hệ điều hành, giao thức hay cơ sở dữ liệu.

Với hệ điều hành, trạng thái giúp bộ lập lịch biết tiến trình nào có thể chạy. Với mạng, máy trạng thái giúp hai đầu kết nối phản ứng đúng với gói tin và thời gian chờ. Với cơ sở dữ liệu, quy tắc giao dịch bảo vệ tính hợp lệ trước nhiều thao tác đồng thời. Cùng một tư duy mô hình hóa có thể áp dụng qua các tầng kỹ thuật khác nhau, nhưng ràng buộc của từng tầng phải được diễn đạt riêng.

## 14. Những lỗi mô hình hóa thường gặp

**Lỗi 1 — Lẫn sự kiện với trạng thái.** Viết `CLICK_HUY` như một trạng thái trong khi đó là yêu cầu do người dùng tạo ra. Hãy hỏi: đối tượng *đang ở tình trạng nào*, và *điều gì vừa xảy ra*?

**Lỗi 2 — Đặt nhãn quá mơ hồ.** `DANG_XU_LY` có thể che giấu nhiều tình huống có phép chuyển khác nhau. Nếu cần phân biệt chờ thanh toán, chờ phê duyệt và chờ vận chuyển, nên bổ sung pha hoặc biến phù hợp.

**Lỗi 3 — Thiếu đường chuyển ngoại lệ.** Chỉ mô tả trường hợp thành công và quên trường hợp bị từ chối, hết hạn, hủy, lỗi kết nối hoặc thử lại.

**Lỗi 4 — Cho phép mọi sự kiện ở mọi trạng thái.** Một bộ xử lý chỉ dựa vào loại sự kiện mà không kiểm tra trạng thái hiện tại có thể cho phép trả sách hai lần hoặc khôi phục trái phép một yêu cầu đã hủy.

**Lỗi 5 — Cất mọi thứ vào một Enum khổng lồ.** Kết hợp tình trạng mượn, thông báo, quyền, thanh toán và đồng bộ thành hàng trăm nhãn gây khó kiểm chứng. Nên phân rã thành những chiều trạng thái thích hợp và quy định quan hệ giữa chúng.

**Lỗi 6 — Đồng nhất kiểm tra giao diện với bảo đảm nghiệp vụ.** Ẩn nút phê duyệt trên màn hình không ngăn một yêu cầu API khác thực hiện phép chuyển trái phép. Quy tắc phải được xác nhận tại thành phần xử lý có thẩm quyền.

**Lỗi 7 — Quên đồng thời và sự kiện lặp.** Một phép chuyển đúng trong chương trình tuần tự có thể sai khi nhiều yêu cầu cùng sửa dữ liệu; phải thiết kế giao dịch, thứ tự ghi nhận và xử lý thử lại.

## 15. Bài luyện tập có hướng dẫn

### Bài A — Cửa ra vào dùng thẻ

Một cửa thông minh có hai trạng thái `KHOA` và `MO`. Những sự kiện có thể xảy ra gồm `QUET_THE`, `DONG_CUA` và `HET_THOI_GIAN`.

Hãy làm các việc sau:

1. Xác định trạng thái ban đầu khi hệ thống khởi động theo quy tắc an toàn của bài toán.
2. Xây bảng chuyển cho trường hợp thẻ hợp lệ, thẻ không hợp lệ, đóng cửa và hết thời gian.
3. Nêu một bất biến: chẳng hạn khi cửa đang `KHOA`, lệnh mở khóa chỉ được chấp nhận nếu có quyền phù hợp.
4. Giải thích vì sao trạng thái **khóa điện tử** không nhất thiết đồng nghĩa trạng thái **cánh cửa đang đóng vật lý**.
5. Đề xuất cần thêm biến hay trạng thái gì để mô hình kiểm soát được lỗi cảm biến hoặc mất điện.

*Gợi ý:* Bài toán này cho thấy **ranh giới mô hình** quan trọng: ổ khóa có thể ở trạng thái “đã mở khóa” trong khi cánh cửa thực sự vẫn đóng; nếu cần đảm bảo an toàn vật lý, phải mô hình cả cảm biến và cơ chế điều khiển.

### Bài B — Kiểm tra một mô hình mượn sách

Giả sử phiếu có `trang_thai = CHO_DUYET` và kho còn một bản. Hai nhân viên đồng thời gửi `PHE_DUYET` cho hai phiếu khác nhau. Hãy trả lời:

1. Vì sao hai lần kiểm tra `so_ban_con > 0` độc lập có thể không đủ?
2. Cần đưa thông tin nào vào trạng thái toàn cục để xét đồng thời?
3. Nêu cách bảo vệ bất biến `so_ban_con >= 0` **và** tránh hai phiếu cùng được phê duyệt cho một bản sách.
4. Nếu khách gửi lại lệnh sau khi không nhận được phản hồi, làm sao xác định đây là yêu cầu lặp?
5. Những trường hợp nào phải kiểm thử ngoài đường đi thành công?

*Hướng trả lời:* kiểm tra và cập nhật tồn kho tại nơi lưu dữ liệu phải được phối hợp nguyên tử với việc đổi trạng thái phiếu; kết quả giao dịch quyết định phiếu nào được duyệt. Yêu cầu lặp cần được nhận diện theo định danh thao tác và kết quả đã xử lý. Nên kiểm thử đồng thời, hết sách, phiếu bị hủy và phản hồi bị mất.

### Bài C — Xác định trạng thái tối thiểu

Một trang đặt vé có các thuộc tính: `da_thanh_toan`, `da_huy`, `da_gui_email` và `da_xuat_ve`. Hãy xem thuộc tính nào biểu thị **pha chính loại trừ nhau**, thuộc tính nào là thông tin độc lập; thiết kế mô hình mà không cho phép đồng thời tồn tại trạng thái “đã hủy” và “vé vẫn hợp lệ để vào cửa”.

*Gợi ý:* Thử xây bảng các tổ hợp hợp lệ trước khi tạo Enum. Hãy nêu rõ trường hợp tiền đã thanh toán nhưng đơn bị hủy thì hệ thống hoàn tiền, giữ nguyên khoản thu hay xử lý theo chính sách nào; đừng đoán một quy tắc chung cho mọi dịch vụ.

## 16. Bảng tự kiểm tra khi thiết kế

Trước khi triển khai một mô hình trạng thái, hãy tự trả lời:

| Câu hỏi | Dấu hiệu mô hình đã rõ |
| --- | --- |
| Đối tượng và phạm vi là gì? | Có một câu mô tả ranh giới cụ thể. |
| Tập trạng thái có nghĩa rõ ràng không? | Mỗi trạng thái có hành vi và điều kiện riêng; nhãn không chồng chéo vô tình. |
| Trạng thái ban đầu/kết thúc ở đâu? | Có quy tắc tạo mới, kết thúc và (nếu có) mở lại. |
| Sự kiện đến từ đâu? | Xác định người dùng, hệ thống, bộ định thời hoặc dịch vụ khác. |
| Guard có đủ dữ liệu không? | Không dựa trên thông tin không được mô hình hóa hoặc đầu vào không xác định. |
| Tác dụng phụ được xử lý thế nào? | Biết khi nào cập nhật dữ liệu, phát sinh sự kiện và ghi lịch sử. |
| Bất biến quan trọng là gì? | Có thể phát biểu dưới dạng logic và kiểm chứng qua các phép chuyển. |
| Điều gì xảy ra khi sự kiện không hợp lệ hoặc lặp? | Phản hồi và chính sách thử lại được đặc tả. |
| Có đồng thời không? | Biết nơi cần giao dịch, khóa, phiên bản hoặc cơ chế phối hợp tương đương. |
| Đã kiểm thử đầy đủ các đường chính và biên chưa? | Bao phủ trạng thái, phép chuyển, guard và lỗi, với kiểm thử đồng thời nếu cần. |

## 17. Tổng kết

Mô hình hóa trạng thái biến câu nói mơ hồ như “ứng dụng xử lý việc mượn sách” thành các quy tắc chính xác:

> **Trạng thái hiện tại + sự kiện + điều kiện hợp lệ → trạng thái tiếp theo và hành động tương ứng.**

Những điểm cần ghi nhớ là:

1. **Trạng thái** phải đủ để giải thích hành vi trong ranh giới bài toán; sự kiện là điều kích hoạt thay đổi, không phải một nhãn trạng thái.
2. **Sơ đồ và bảng chuyển** làm rõ các đường hợp lệ, còn **guard**, tiền/hậu điều kiện và **bất biến** giúp kiểm chứng tính đúng đắn.
3. **Trừu tượng hóa** và **phân rã** giúp tránh mô hình quá lớn hoặc chứa những tổ hợp vô nghĩa.
4. **Đồng thời, sự kiện lặp và lỗi một phần** có thể làm hỏng các bảo đảm đúng đắn vốn có trong một hàm chạy tuần tự; hệ thống thực cần cơ chế phối hợp dữ liệu và xử lý lỗi.
5. Cùng tư duy này xuất hiện trong **tiến trình hệ điều hành, kết nối mạng, giao dịch cơ sở dữ liệu, phiên đăng nhập và hàng đợi xử lý**.

Khi tiếp tục học thuật toán, cấu trúc dữ liệu, hệ điều hành hay mạng máy tính, hãy luôn đặt ba câu hỏi: **Hệ thống đang ở trạng thái nào? Điều gì được phép làm nó thay đổi? Thuộc tính nào phải tiếp tục đúng sau mọi phép chuyển?**
