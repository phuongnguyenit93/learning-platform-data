# Chọn phễu mở hoặc phễu đóng khi người dùng có thể bắt đầu từ nhiều bước

> **Chương:** Funnel và chuyển đổi  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt phễu đóng (*closed funnel*) và phễu mở (*open funnel*) khi hành trình có nhiều điểm vào; xác định đơn vị, chuỗi bước, ranh giới thời gian, điều kiện đi qua và mẫu số; tính đúng tỷ lệ theo từng nhóm điểm vào; phát hiện sự kiện bỏ qua, lặp, sai thứ tự hoặc tới muộn; dựng bảng kiểm toán và triển khai bằng Python hoặc R trước khi diễn giải kết quả kinh doanh.

## 1. Bài toán: không phải ai cũng đi qua trang đầu tiên

Giả sử một nền tảng thương mại điện tử muốn cải thiện khả năng người dùng đi từ khám phá sản phẩm tới thanh toán. Nhóm dữ liệu nhận được bốn sự kiện:

1. **A — `home_view`:** xem trang chủ;
2. **B — `search_results_view`:** xem kết quả tìm kiếm;
3. **C — `product_detail_view`:** xem chi tiết sản phẩm;
4. **D — `order_paid`:** đơn hàng thanh toán hợp lệ.

Một hành trình có thể là `A → B → C → D`. Nhưng người dùng cũng có thể:

- Nhấp kết quả từ công cụ tìm kiếm bên ngoài và **vào thẳng B**;
- Mở liên kết sản phẩm trong tin nhắn và **vào thẳng C**;
- Mở lối mua lại một chạm và tạo `order_paid` mà hệ thống **không ghi nhận A, B hoặc C trong phiên đang xét**;
- Vào A rồi đi **thẳng C**, không có hành vi tìm kiếm B;
- Xem B nhiều lần, quay lại A hoặc hoàn tất D **sau** cửa sổ chuyển đổi.

Nếu lấy tất cả người đã thanh toán làm tử số và người xem trang chủ làm mẫu số, tỷ lệ có thể cao một cách vô lý vì **có người mua không hề vào trang chủ trong hành trình đo**.

Nếu ngược lại chỉ cho phép người bắt đầu ở A vào báo cáo, ta sẽ bỏ mất hành vi xuất phát từ B, C hoặc D — vốn có thể là một phần quan trọng của lưu lượng từ deep link và mua lại.

**Vấn đề phải giải quyết trước khi tính số:** muốn đo **chất lượng luồng chuẩn bắt đầu ở trang chủ** hay **toàn bộ hành trình quan sát được với nhiều điểm vào hợp lệ**? Hai câu hỏi cần hai thiết kế phễu và **hai mẫu số khác nhau**.

## 2. Định nghĩa thao tác của phễu đóng và phễu mở

### 2.1. Phễu đóng — có một điểm vào bắt buộc

Trong bài này, **phễu đóng** được định nghĩa như sau:

- Đơn vị là **một hành trình đầu tiên trên một tài khoản đủ điều kiện** trong kỳ đo.
- **Sự kiện phễu sớm nhất** của hành trình phải là **A**.
- Sau A, muốn được ghi nhận B phải có sự kiện B **sau A**; muốn được ghi nhận C phải có C **sau B**; muốn tới D phải có D **sau C**.
- Các bước phải xuất hiện **đúng thứ tự**, nhưng giữa hai bước có thể có sự kiện khác.
- Toàn bộ chuỗi phải nằm trong **24 giờ liên tục từ sự kiện đầu tiên**.
- Mỗi tài khoản chỉ đóng góp **một** hành trình đầu tiên trong bộ ví dụ; việc quay lại sau hạn không được tự tạo thêm một lượt vào phễu.

Ký hiệu `S_A` là tập hành trình bắt đầu ở A:

\[
\operatorname{CR}_{\text{closed},A\to D}
=\frac{\#\{\text{hành trình vào A rồi đạt B,C,D đúng thứ tự và hạn}\}}
{\#\{\text{hành trình bắt đầu ở A đủ điều kiện}\}}.
\]

**Điều phễu đóng đo:** “Trong những hành trình **bắt đầu bằng trang chủ**, bao nhiêu hành trình đi qua đủ các bước bắt buộc và thanh toán trong 24 giờ?”

Phễu đóng thích hợp để đánh giá luồng onboarding hoặc luồng sản phẩm **bắt buộc có điểm khởi đầu xác định**, chẳng hạn đăng ký → xác minh → kích hoạt. Nó **không phải** tỷ lệ mua hàng của toàn nền tảng.

### 2.2. Phễu mở — cho phép bắt đầu ở một bước bất kỳ

Trong bài này, **phễu mở** là phễu **cho phép điểm vào đầu tiên nằm ở A, B, C hoặc D**:

- Nếu điểm vào là A, người dùng cần B → C → D để hoàn tất các bước còn lại.
- Nếu điểm vào là B, người dùng cần C → D; không tự giả định rằng họ đã xem A.
- Nếu điểm vào là C, người dùng cần D; không tự thêm A hay B vào lịch sử.
- Nếu điểm vào là D, hành trình được ghi ở **D trực tiếp**, không phải “chuyển đổi A→D”.
- Thời hạn 24 giờ vẫn tính từ **sự kiện phễu đầu tiên của hành trình**, không bắt đầu lại mỗi khi đạt thêm bước.
- Nếu bỏ qua một bước sau điểm vào, bài **không** tự cho phép nhảy tới bước tiếp theo. Đây là quy tắc **strict ordered suffix**.

**Điều phễu mở đo:** “Trong các hành trình quan sát được, người dùng vào từ bước nào, đi được bao xa theo chuỗi còn lại, và bao nhiêu hành trình có thể đi đến D?”

Đây là một **định nghĩa thao tác cụ thể**. Các công cụ phân tích sản phẩm có thể triển khai “open funnel” khác nhau: một số cho phép tính điểm ở mọi bước sau, một số cho phép re-entry, một số xử lý bỏ bước hoặc nhiều phiên theo cách khác. **Đừng chỉ viết ‘open funnel’ trong tài liệu mà không ghi rõ quy tắc entry, ordering, conversion window và re-entry.**

### 2.3. Vì sao quy tắc bắt đầu cũng cần được chốt?

Bài dùng **sự kiện thuộc tập A/B/C/D sớm nhất** của mỗi tài khoản trong kỳ để quyết định điểm vào. Do đó:

- Người có `B → A → B → C → D` được xếp là **vào ở B** trong phễu mở. Sự kiện A xảy ra sau không biến điểm vào thành A.
- Trong phễu đóng **nghiêm ngặt của bài**, người này **không thuộc mẫu số**, vì sự kiện phễu đầu tiên không phải A.

Một sản phẩm khác có thể định nghĩa phễu đóng theo cách **bắt đầu một hành trình mới tại lần A đầu tiên**, dù trước đó đã có B. Cách đó có thể hợp lệ nếu được chọn trước và tách hành trình rõ ràng, nhưng sẽ cho **mẫu số khác**. Đây không phải tranh cãi thuật ngữ: kết quả chỉ so sánh được khi **hợp đồng hành trình giống nhau**.

### 2.4. Sơ đồ tư duy

```mermaid
flowchart TD
    S["Sự kiện phễu đầu tiên của một hành trình"] --> Q{"Bước đầu là gì?"}
    Q -->|"A"| A["Cả closed và open: A"]
    Q -->|"B"| B["Open: bắt đầu B; closed: ngoài mẫu"]
    Q -->|"C"| C["Open: bắt đầu C; closed: ngoài mẫu"]
    Q -->|"D"| D["Open: tới D trực tiếp; closed: ngoài mẫu"]
    A --> AB["Cần B rồi C rồi D trong 24h"]
    B --> BC["Cần C rồi D trong 24h"]
    C --> CD["Cần D trong 24h"]
    D --> DD["Không được suy ra đã đi qua A/B/C"]
```

**A, B, C, D ở đây là nhãn bước phễu, không phải các biến thể A/B trong thử nghiệm ngẫu nhiên.**

## 3. Chốt hợp đồng dữ liệu trước khi đếm

### 3.1. Tập người và đơn vị phân tích

Trong ví dụ, có **16 tài khoản đủ điều kiện**, ký hiệu `u01` tới `u16`. Mỗi tài khoản chỉ được chọn **hành trình đầu tiên** bắt đầu trong ngày **10/11/2026 UTC**, với `event_at` làm thời điểm sự kiện thực xảy ra. Một hành trình có thể kéo tới ngày 11/11 nếu còn trong 24 giờ.

**Đơn vị đếm:** tài khoản/hành trình đầu tiên, không phải số event, không phải số phiên hay số click.

Đây là lựa chọn minh họa có chủ đích: số người và số hành trình bằng nhau **chỉ vì bài đã chọn một hành trình đầu tiên cho mỗi người**. Nếu đo tất cả phiên hoặc tất cả lần thử mua của cùng tài khoản, một người có thể đóng góp nhiều hành trình; kết quả **không còn là tỷ lệ người duy nhất** và sai số chuẩn/độ độc lập cũng cần được xét lại.

### 3.2. Bảng nguồn event tối thiểu

| Trường | Định nghĩa | Kiểm tra |
|:--|:--|:--|
| `event_id` | Mã sự kiện logic duy nhất | Khử event retry trùng ID; phát hiện bản ghi cùng ID nhưng nội dung xung đột. |
| `user_id` | Tài khoản đủ điều kiện, đã đối soát | Không gộp tài khoản chỉ vì cùng cookie/thiết bị. |
| `event_name` | A/B/C/D theo schema đã chốt | Không tự coi `order_created` là `order_paid`. |
| `event_at` | Thời điểm hành vi, UTC | Xếp thứ tự và kiểm 24 giờ. |
| `ingested_at` | Thời điểm dữ liệu được nạp | Kiểm tra late arrival, watermark và backfill. |
| `session_id` | Phiên ứng dụng/trình duyệt | Có ích để kiểm tra, nhưng không tự là người. |
| `source`, `schema_version` | Nguồn và version tracking | Chẩn đoán event thiếu hoặc đổi ý nghĩa. |
| `order_id` / trạng thái hợp lệ | Định danh giao dịch tại D | Đảm bảo D là giao dịch thật, không phải click “Mua”. |

**Nếu người dùng chưa đăng nhập:** cần chốt đơn vị đo là anonymous journey hay authenticated account; không nối các cookie dùng chung máy thành một người. Ví dụ này **giả định `user_id` đã được xác minh** để tập trung vào logic phễu.

### 3.3. Thứ tự và cửa sổ

Gọi `t_0(u)` là thời gian của sự kiện phễu đầu tiên của tài khoản `u` trong kỳ.

\[
\text{Cửa sổ của }u=[t_0(u),\,t_0(u)+24\text{ giờ}).
\]

Để đi từ bước `j` sang bước `j+1`, phải tồn tại một event của bước tiếp theo với thời gian **không sớm hơn** event bước trước và **nhỏ hơn** `t_0+24h`. Trong dữ liệu thật, khi nhiều event có timestamp bằng nhau, cần quy tắc thứ tự đáng tin như **server sequence ID**, không suy ra nhân quả chỉ từ thứ tự chữ cái event ID. Bộ ví dụ có timestamp phân biệt trong từng hành trình nên không có tình huống hòa thời gian.

Trong bài, các bước xuất hiện **đúng tại +24 giờ** bị coi là **ngoài hạn** vì dùng khoảng nửa mở. Sự kiện sau 25 giờ hiển nhiên không thuộc hành trình hiện tại, dù là một giao dịch hợp lệ của sản phẩm.

### 3.4. Quy tắc không tự sửa dữ liệu

Không được tự tạo một sự kiện `B` còn thiếu chỉ vì đã thấy `C`; không thêm `C` khi thấy `D`; không kéo event thanh toán sau deadline vào cửa sổ; không đổi điểm vào vì muốn tăng tỷ lệ. Nếu thật sự sản phẩm cho phép bỏ qua B/C, có thể cần thiết kế **branching funnel hoặc nhiều đường đi hợp lệ**, chứ không phải “đắp” event giả cho đủ mẫu.

## 4. Bộ dữ liệu xuyên suốt: 16 hành trình, 40 sự kiện

**Toàn bộ dữ liệu ở mục này là giả định để học, không phải sự kiện người dùng thực.** Mọi hành trình đều bắt đầu tại **10/11/2026 09:00 UTC** trong dữ liệu minh họa (mỗi tài khoản độc lập). Ký hiệu `A(0)` nghĩa là bước A tại **phút thứ 0** của hành trình; `D(1501)` nghĩa là D xuất hiện **1.501 phút = 25 giờ 1 phút** sau sự kiện đầu.

| Tài khoản | Chuỗi sự kiện theo `event_at` | Điểm vào đầu | Ghi chú |
|:--|:--|:--|:--|
| **u01** | A(0) → B(3) → C(6) → D(12) | **A** | Chuỗi đầy đủ trong hạn. |
| **u02** | A(0) → B(4) → C(6) | A | Dừng ở C. |
| **u03** | A(0) → B(4) | A | Dừng ở B. |
| **u04** | A(0) | A | Dừng ở A. |
| **u05** | A(0) → B(2) → B(4) → C(5) → D(8) | A | B lặp **hai event khác nhau**, không đếm hai người. |
| **u06** | A(0) → C(6) → D(8) | A | **Bị thiếu bước B** trong chuỗi strict. |
| **u07** | B(0) → C(4) → D(10) | **B** | Vào từ kết quả tìm kiếm, hoàn tất suffix. |
| **u08** | B(0) → C(3) | B | Không tới D. |
| **u09** | B(0) | B | Không có C. |
| **u10** | C(0) → D(5) | **C** | Vào thẳng chi tiết sản phẩm. |
| **u11** | C(0) | C | Không có D. |
| **u12** | D(0) | **D** | Mua lại một chạm; không có A/B/C trong hành trình. |
| **u13** | B(0) → D(3) | B | **Bỏ qua C** theo chuỗi strict. |
| **u14** | A(0) → B(3) → C(6) → D(1501) | A | Có D nhưng **quá 24 giờ**. |
| **u15** | B(0) → C(7) → D(1501) | B | Có D nhưng **quá 24 giờ**. |
| **u16** | C(0) → B(2) → D(6) | C | B xuất hiện **sau C**; không đổi điểm vào C. |

### 4.1. Kiểm tra số lượng sự kiện

```text
Số tài khoản: 16.
Số event theo từng bước thô:
  A: 7 event.
  B: 12 event (u05 có hai B).
  C: 11 event.
  D: 10 event.
Tổng event = 7 + 12 + 11 + 10 = 40.

Distinct user có event D bất kể thứ tự/thời hạn: 10.
Distinct user có event B thô: 11 (khác 12 event B).
```

**Bốn tổng 7/12/11/10 là số event thô**, không phải số người đi qua phễu theo trình tự. Nếu một dashboard dùng `COUNT(*)` từ event log để tính phần trăm qua bước, kết quả sẽ phụ thuộc số lần lặp click và không trả lời câu hỏi về **người/hành trình**.

### 4.2. Vì sao u06, u13 và u16 quan trọng?

- `u06: A→C→D`: có D trong 24 giờ, nhưng **không hoàn tất A→B→C→D** vì B không xảy ra.
- `u13: B→D`: có D trong 24 giờ, nhưng **không hoàn tất suffix B→C→D** vì C không xảy ra.
- `u16: C→B→D`: vào tại C. B xuất hiện muộn hơn, nhưng không nằm trong suffix bắt buộc **C→D** và cũng không biến u16 thành người đã đi theo chuỗi **B→C→D**. Khi D đến sau C trong hạn, u16 **đạt D** ở nhóm bắt đầu tại C.

**Đặt lại mốc mỗi khi có event khác** hoặc **đếm mọi bước từng thấy không xét thứ tự** sẽ cho kết quả khác. Phương pháp phải được giải thích trước khi tính.

## 5. Phân tích phễu đóng: chỉ những người bắt đầu ở A

Trong 16 tài khoản, có **bảy** người có sự kiện phễu đầu tiên là A:

`u01, u02, u03, u04, u05, u06, u14`.

Tiếp tục xét trong cửa sổ 24 giờ và theo chuỗi `A→B→C→D`.

| Bước phễu đóng | Người đã đạt bước theo thứ tự | Số người | Tỷ lệ so với bước trước | Tỷ lệ so với A |
|:--|:--|--:|--:|--:|
| **A** | u01, u02, u03, u04, u05, u06, u14 | **7** | — | **100%** |
| **B sau A** | u01, u02, u03, u05, u14 | **5** | **5/7 = 71,43%** | 71,43% |
| **C sau B** | u01, u02, u05, u14 | **4** | **4/5 = 80,00%** | 57,14% |
| **D sau C trong 24h** | u01, u05 | **2** | **2/4 = 50,00%** | **2/7 = 28,57%** |

**Kết quả phễu đóng:** tỷ lệ hoàn tất hành trình chuẩn từ A đến D là:

\[
\operatorname{CR}_{A\to D}^{\mathrm{closed}}=\frac{2}{7}\approx28,57\%.
\]

Người bị loại hoặc dừng:

- `u06` dừng ở A **trong logic phễu strict**, mặc dù có C và D. Đây không phải tuyên bố họ không mua.
- `u14` đã đạt A, B, C nhưng D sau 25 giờ 1 phút, nên dừng ở C trong cửa sổ này.
- `u07` và những người bắt đầu ở B/C/D **không thuộc mẫu số** phễu đóng — không được coi là “rơi rụng khỏi A”.

### 5.1. Dấu hiệu vận hành từ số liệu đóng

Tại bước A→B, có `2/7` người bắt đầu tại A nhưng không đạt B trong logic này. Điều đó có thể phản ánh:

- Người không quan tâm tìm kiếm;
- Luồng cho phép đi thẳng C;
- Event B bị tracking thiếu;
- Người rời ứng dụng;
- Thử nghiệm/chiến dịch đưa người vào hành trình khác.

**Không tự kết luận** nút tìm kiếm là nguyên nhân rơi rụng. Phễu cho thấy **điểm không khớp với chuỗi được định nghĩa**, cần kết hợp luồng thực tế, sự kiện rẽ nhánh và điều tra log.

### 5.2. Phễu đóng phù hợp khi nào?

Nên chọn khi cần:

- Đo **hành trình chuẩn** từ một điểm khởi đầu có ý nghĩa nghiệp vụ;
- So sánh phiên bản của một luồng onboarding có **bước đầu bắt buộc**;
- Kiểm tra thay đổi từng bước trong **cùng một mẫu người vào ở A**;
- Tính tỷ lệ hoàn tất từ A mà không pha trộn các điểm vào B/C/D.

Không nên gọi `2/7` là “tỷ lệ thanh toán của mọi người dùng” hay so thẳng với tỷ lệ doanh thu toàn nền tảng.

## 6. Phân tích phễu mở: giữ riêng điểm vào A, B, C, D

Phân nhóm theo **sự kiện phễu đầu tiên**, mỗi người thuộc **chính xác một** nhóm điểm vào:

| Nhóm bắt đầu | Người | Số hành trình | Các bước suffix cần để tới D | Tới D đúng chuỗi/hạn |
|:--|:--|--:|:--|--:|
| **A** | u01,u02,u03,u04,u05,u06,u14 | **7** | B→C→D | **2** |
| **B** | u07,u08,u09,u13,u15 | **5** | C→D | **1** (u07) |
| **C** | u10,u11,u16 | **3** | D | **2** (u10,u16) |
| **D** | u12 | **1** | Không có bước sau | **1** (D trực tiếp) |
| **Tổng** | 16 tài khoản | **16** | Khác nhau theo điểm vào | **6** |

### 6.1. Đọc đúng “đến D” khi điểm vào khác nhau

```text
Nhóm vào A: 2/7 ≈ 28,57% đạt D theo A→B→C→D.
Nhóm vào B: 1/5 = 20,00% đạt D theo B→C→D.
Nhóm vào C: 2/3 ≈ 66,67% đạt D theo C→D.
Nhóm vào D: 1/1 = 100% đã ở D khi vào.

Tổng số hành trình tới D theo suffix đã định:
  2 + 1 + 2 + 1 = 6.

Tỷ lệ tới D trên toàn bộ 16 hành trình quan sát được:
  6/16 = 37,50%.
```

**`6/16` không phải một ước lượng thay thế trực tiếp cho `2/7`.** Nhóm vào D đã đạt mục tiêu ngay tại điểm vào, và nhóm vào C chỉ phải vượt một bước. Trộn các nhóm này vào một tỷ lệ duy nhất có thể làm kết quả có vẻ tốt lên **chỉ vì traffic chuyển từ A sang C/D**, không phải vì từng bước của sản phẩm được cải thiện.

**Nhãn báo cáo được khuyến nghị:** “Tỷ lệ hành trình đạt D **từ điểm vào đầu tiên quan sát**, trong 24 giờ, strict ordered suffix”, kèm **phân bố điểm vào** và tỷ lệ theo từng nhóm. Không đặt tên ngắn “funnel conversion” mà không mô tả.

### 6.2. Số người có mặt ở từng bước của phễu mở

Vì cho phép **người mới vào** ở B/C/D, số người đạt từng bước trong phễu mở được cộng từ nhiều nhóm:

| Bước được ghi nhận trong phễu mở | Từ nhóm vào A | Từ nhóm vào B | Từ nhóm vào C | Từ nhóm vào D | **Tổng** |
|:--|--:|--:|--:|--:|--:|
| **A** | 7 | — | — | — | **7** |
| **B** | 5 | 5 | — | — | **10** |
| **C** | 4 | 3 | 3 | — | **10** |
| **D** | 2 | 1 | 2 | 1 | **6** |

**Một phễu mở có thể có B lớn hơn A:** trong bài `10>7` là bình thường, vì **5 người bước vào thẳng B**. Nó không nghĩa là 142,86% người xem trang chủ đã tới B.

**Lỗi mẫu số nguy hiểm:**

```text
10 người đạt B / 7 người đạt A = 142,86%.
→ KHÔNG phải chuyển đổi A→B.

6 người đạt D / 7 người đạt A = 85,71%.
→ KHÔNG phải chuyển đổi từ trang chủ A tới D.
```

Hai phép chia trộn những người có điểm vào khác nhau. Tỷ lệ A→D đúng cho nhóm A vẫn là **2/7 = 28,57%**, ngay cả khi dashboard có phễu mở.

### 6.3. Tỷ lệ chuyển bước có điều kiện, không dùng mẫu số sai

Nếu muốn báo chuyển từ bước `j` sang `j+1` trong **phần đã đạt j**, mẫu số phải là **những hành trình thật sự đạt j trong chuỗi đã định**:

| Chuyển bước | Mẫu số đúng | Đã đạt bước kế tiếp | Tỷ lệ |
|:--|:--|--:|--:|
| **A→B** | 7 hành trình thuộc nhóm A đã đạt A | 5 | **5/7 = 71,43%** |
| **B→C** | 10 hành trình đã đạt B (5 từ A + 5 bắt đầu B) | 7 (4 từ A + 3 từ B) | **7/10 = 70,00%** |
| **C→D** | 10 hành trình đã đạt C (4 từ A + 3 từ B + 3 bắt đầu C) | 5 (2 từ A + 1 từ B + 2 từ C) | **5/10 = 50,00%** |

**D trực tiếp:** `u12` được ghi riêng **1**. Không được đưa người này vào tử số `C→D` vì không có C trong hành trình.

Những tỷ lệ trong bảng là **conditional transitions theo những người đã đạt bước nguồn**. Không thể nhân `5/7 × 7/10 × 5/10` để suy ra tỷ lệ toàn bộ nhóm A hoàn tất: sau mỗi bước trong phễu mở có **người vào mới**, nên quần thể mẫu số đã đổi. Muốn biết A→D, hãy dùng đúng **2/7**.

### 6.4. Một bảng có thể dùng để kiểm toán

| Điểm vào | Số người | Đạt A | Đạt B | Đạt C | Đạt D |
|:--|--:|--:|--:|--:|--:|
| A | **7** | 7 | 5 | 4 | 2 |
| B | **5** | 0 | 5 | 3 | 1 |
| C | **3** | 0 | 0 | 3 | 2 |
| D | **1** | 0 | 0 | 0 | 1 |
| **Tổng** | **16** | **7** | **10** | **10** | **6** |

Không gán số cho những bước **trước điểm vào**. Nếu người bắt đầu ở C, các ô A/B là **không thuộc chuỗi đã quan sát**, không phải “đã thất bại A/B”.

## 7. Ba chỉ số về mua hàng không được đánh tráo

Trên **cùng bộ dữ liệu 16 người**, có ba phép đếm hoàn toàn hợp lệ về số học:

| Chỉ số | Cách tính | Kết quả | Câu hỏi được trả lời |
|:--|:--|--:|:--|
| **Paid event presence** | Số tài khoản có ít nhất một event D, bất kể thứ tự/hạn | **10/16 = 62,50%** | Bao nhiêu tài khoản từng có D trong toàn bộ log được cung cấp? |
| **Open suffix reaches D** | Tới D trong 24 giờ từ bước đầu, đúng phần suffix theo điểm vào | **6/16 = 37,50%** | Bao nhiêu hành trình đầu tiên đi tới D theo quy tắc phễu mở này? |
| **Closed A→D** | Bắt đầu A rồi B→C→D trong 24 giờ | **2/7 = 28,57%** | Trong người bắt đầu A, bao nhiêu người hoàn tất chuỗi chuẩn? |

Vì sao `10` người có D thô mà chỉ `6` người có D trong phễu mở?

- `u06` có D nhưng thiếu B sau A.
- `u13` có D nhưng thiếu C sau B.
- `u14` có D sau **25 giờ 1 phút** tính từ A.
- `u15` có D sau **25 giờ 1 phút** tính từ B.

Bốn người này được đếm là **có D event**, nhưng không đạt D theo **chuỗi strict trong 24 giờ** của phễu mở.

**Nếu doanh nghiệp chỉ cần tỷ lệ người có giao dịch thanh toán hợp lệ bất kỳ**, có thể dùng metric paid incidence riêng, với mẫu số và cửa sổ thời gian được định nghĩa. **Không bắt metric đơn hàng phải bằng số hoàn tất phễu nghiêm ngặt**: hai chỉ số có mục đích khác nhau.

## 8. Các cách xử lý bước bị bỏ qua: không có một quy tắc mặc định duy nhất

### 8.1. Strict order — quy tắc của bài

`A→C→D` **không hoàn tất** A→B→C→D; `B→D` không hoàn tất B→C→D. Phương pháp này phù hợp khi muốn kiểm tra **đúng trình tự** hoặc các bước bắt buộc.

### 8.2. Any-step / unordered presence — một câu hỏi khác

Nếu chỉ đếm người từng có các bước A/B/C/D **bất kể thứ tự**, `u16: C→B→D` có đủ B,C,D trong log nhưng không hề đi B→C→D. Đây là phép **phân tích hiện diện sự kiện**, không phải phễu tuần tự. Dùng nó để mô tả mức độ sử dụng tính năng có thể được, nhưng không gắn nhãn “conversion từ B sang C” khi thứ tự không phù hợp.

### 8.3. Optional steps và branching funnel

Nếu luồng sản phẩm thật **cho phép** A→C→D mà không cần B, có thể mô hình:

```text
A → B → C → D
 \      ↗
  → C → D
```

Hoặc nhóm đường đi theo cơ chế:

- Người tìm kiếm: `A/B → C → D`;
- Người vào trực tiếp sản phẩm: `C → D`;
- Người mua lại: `D` trực tiếp, có điều kiện nghiệp vụ riêng.

Khi đó **bỏ bước B không nhất thiết là lỗi**. Thay vì ép event B giả, thiết kế **nhiều luồng hợp lệ** và đặt mẫu số đúng cho từng luồng. Có thể thêm chỉ số “tỷ lệ mua từ deep link” thay vì làm phễu chính bị pha trộn.

### 8.4. Quy tắc “đi bước kế tiếp” có cho phép event xen giữa

Trong ví dụ, `u16: C→B→D` vẫn đạt D theo suffix bắt đầu C, vì event B xen giữa **không làm mất giá trị** C trước D. Phễu strict trong bài yêu cầu các **bước cần thiết theo thứ tự**, nhưng **không yêu cầu chúng là các event liền kề**.

Nếu một hệ thống yêu cầu các event phải liền nhau không có event khác xen vào (*adjacent event sequence*), đây là một định nghĩa khác, dễ gây rơi rụng giả vì log thường có nhiều event phụ.

## 9. Khi nào nên dùng phễu đóng, khi nào dùng phễu mở?

| Mục tiêu phân tích | Nên bắt đầu bằng | Lý do và lưu ý |
|:--|:--|:--|
| Đo luồng bắt buộc từ đăng ký tới xác thực | **Phễu đóng** | Mốc vào xác định; mẫu số là người thật sự bước vào quy trình. |
| Đo trải nghiệm checkout chuẩn từ một landing cụ thể | **Phễu đóng** | Đánh giá chính xác người bắt đầu landing đã hoàn tất chuỗi nào. |
| Xem người từ SEO/deep link/ứng dụng vào ở bước nào | **Phễu mở** | Không bỏ các đường vào B/C/D; phải phân tách entry group. |
| Phát hiện đường đi nhanh của người mua lại | **Phễu mở + nhóm vào D** | Nhận diện direct-completion, không giả định đã đi qua bước đầu. |
| Muốn so sánh chuyển đổi A→D qua hai phiên bản UI | **Phễu đóng theo A**, nếu A là tập được chỉ định | Giữ mẫu số/cửa sổ/bước cố định để so sánh. |
| Muốn biết tổng số người có đơn hàng thanh toán | **Metric giao dịch riêng** | Không nhất thiết cần phễu; chỉ số D có thể không trùng funnel D. |
| Luồng có các bước hợp lệ có thể bỏ qua | **Branching funnel/path analysis** | Phễu strict đơn tuyến sẽ đánh dấu nhầm người đi đúng đường rẽ. |
| Kiểm tra event bị mất hoặc trùng | **Data quality audit trước phễu** | Phễu mở không chữa được tracking thiếu; có thể chỉ che lỗi. |

**Một dashboard trưởng thành có thể trình bày cả hai**: phễu đóng cho luồng chuẩn và phễu mở được phân tầng theo entry point để biết toàn bộ traffic đang vào từ đâu. Nhưng không đặt hai tỷ lệ cuối cạnh nhau như thể chúng có cùng mẫu số.

### 9.1. Cách chọn trong một cuộc họp với stakeholder

Thay vì hỏi “Phễu mở hay đóng cái nào đúng?”, hỏi cụ thể:

> “Chúng ta muốn tối ưu người đi qua **toàn bộ luồng chuẩn A→B→C→D**, hay muốn hiểu mọi đường tới **D**, kể cả người đến từ B/C hoặc mua lại trực tiếp? Chúng ta sẽ đo trên tài khoản, phiên hay hành trình; trong bao lâu; các bước có được bỏ qua không?”

Khi stakeholder xác nhận **câu hỏi kinh doanh**, nhóm phân tích mới chốt hợp đồng phễu và kiểm tra nó khớp hành vi sản phẩm.

## 10. Ranh giới phiên, định danh và thời gian

### 10.1. Đếm theo người khác đếm theo phiên

Giả sử cùng `u01`:

- Buổi sáng xem A rồi B, đóng ứng dụng;
- Chiều mở lại C rồi D.

Nếu cửa sổ 24 giờ **cho phép qua phiên** theo `user_id`, đây có thể là một chuỗi A→B→C→D hợp lệ. Nếu hợp đồng yêu cầu **cùng `session_id`**, người dùng có thể không hoàn tất phễu **theo phiên** dù đã hoàn tất **theo người**.

**Không đổi đơn vị sau khi xem số liệu.** Cần nêu:

- **Account funnel:** một hành trình theo account ID và cửa sổ xác định;
- **Session funnel:** một hành trình theo session ID;
- **Attempt funnel:** một lần cố gắng thực hiện tác vụ, có ID riêng nếu hệ thống hỗ trợ.

Khi chuyển từ session sang account, tỷ lệ có thể thay đổi đáng kể; không nên quy chênh cho “sản phẩm cải thiện” nếu chỉ do đổi mẫu số.

### 10.2. Nối hành vi trước và sau đăng nhập

Sự kiện A/B/C có thể xảy ra khi ẩn danh, D xảy ra khi đã xác thực. Nếu dùng cookie để nối mọi event ẩn danh vào account, một thiết bị dùng chung có thể làm **gộp hành vi hai người**.

Cần áp dụng chính sách identity resolution có bằng chứng, xử lý logout/đổi tài khoản và gắn nhãn event trực tiếp hay suy luận. Nếu không thể nối an toàn, hãy báo phễu ẩn danh và phễu account riêng hoặc đánh dấu unresolved, **không ép chuỗi cho đủ bốn bước**.

### 10.3. Event time và ingestion time

`event_at` thể hiện thời điểm người dùng hành động; `ingested_at` là lúc pipeline nhận event. Nếu mạng chậm, event B có thể tới kho dữ liệu **sau** C dù hành vi B xảy ra trước.

Phễu cần xếp theo **event time đáng tin** và chờ watermark hoặc grace period thích hợp trước khi đóng kết quả. Trong ví dụ chỉ có event time và mặc định log đã đầy đủ, nhưng pipeline sản xuất phải:

1. Giữ cả event time và ingestion time;
2. Kiểm tra trễ theo nền tảng/app version;
3. Loại/đánh dấu event sai clock hoặc không tin cậy;
4. Có cơ chế tính lại kết quả khi event hợp lệ đến muộn;
5. Không diễn giải thay đổi số D sau backfill như hành vi người dùng mới ngay tại ngày chạy.

### 10.4. Cửa sổ cố định hay gia hạn theo từng bước?

**Cố định từ điểm vào:** trong bài `t_0+24h` là hạn cuối cho toàn chuỗi. `u14` không được cho thêm 24 giờ kể từ khi tới C.

**Gia hạn theo mỗi bước:** quy tắc khác có thể cho phép tối đa 24 giờ **giữa các bước liên tiếp**. Khi đó cùng dữ liệu có thể cho kết quả khác. Đây là thước đo phù hợp cho một số sản phẩm nhiều ngày, nhưng phải ghi đúng: “mỗi chuyển bước trong 24h” khác “hoàn thành toàn chuỗi trong 24h”.

**Mốc đúng bằng deadline:** bài dùng `event_at<t_0+24h`. Với hệ thống đo ở giây hoặc mili-giây, cần test riêng event đúng tại biên.

## 11. Python/pandas: xây phễu đóng và mở từ cùng một hợp đồng

Đoạn Python dưới **tự tạo 16 tài khoản và đúng 40 event** của mục 4. Không dùng file ngoài; cần `pandas`. Nó:

- Kiểm tra `event_id` duy nhất, thứ tự thời gian, bước hợp lệ;
- Lấy **sự kiện đầu tiên** và duyệt trạng thái tuần tự trong **24 giờ từ điểm vào**;
- Với phễu đóng, chỉ nhận người có điểm vào A;
- Với phễu mở, cộng reach của từng bước theo suffix từ điểm vào;
- Kiểm tra kết quả bằng `assert` để tránh diễn giải sai.

**Mã được cung cấp để người học tự chạy; không được thực thi trong giai đoạn viết bài theo quy trình Worker.**

```python
import pandas as pd
from collections import Counter

STEPS = ("A", "B", "C", "D")
STEP_INDEX = {step: i for i, step in enumerate(STEPS)}
STEP_EVENTS = {
    "A": "home_view",
    "B": "search_results_view",
    "C": "product_detail_view",
    "D": "order_paid",
}
BASE = pd.Timestamp("2026-11-10 09:00:00", tz="UTC")
WINDOW = pd.Timedelta(hours=24)

# Bản mô tả đầy đủ của 16 hành trình trong bảng bài học.
# Mỗi tuple (step, phút kể từ lần quan sát phễu đầu tiên).
journeys = {
    "u01": [("A", 0), ("B", 3), ("C", 6), ("D", 12)],
    "u02": [("A", 0), ("B", 4), ("C", 6)],
    "u03": [("A", 0), ("B", 4)],
    "u04": [("A", 0)],
    "u05": [
        ("A", 0), ("B", 2), ("B", 4), ("C", 5), ("D", 8)
    ],
    "u06": [("A", 0), ("C", 6), ("D", 8)],
    "u07": [("B", 0), ("C", 4), ("D", 10)],
    "u08": [("B", 0), ("C", 3)],
    "u09": [("B", 0)],
    "u10": [("C", 0), ("D", 5)],
    "u11": [("C", 0)],
    "u12": [("D", 0)],
    "u13": [("B", 0), ("D", 3)],
    "u14": [("A", 0), ("B", 3), ("C", 6), ("D", 1501)],
    "u15": [("B", 0), ("C", 7), ("D", 1501)],
    "u16": [("C", 0), ("B", 2), ("D", 6)],
}

rows = []
for user_id, path in journeys.items():
    for serial, (step, minute) in enumerate(path, start=1):
        rows.append({
            "event_id": f"{user_id}-{serial:02d}",
            "user_id": user_id,
            "step": step,
            "event_name": STEP_EVENTS[step],
            "event_at": BASE + pd.Timedelta(minutes=minute),
        })
events = pd.DataFrame(rows)

# 1. Kiểm tra tính hợp lệ của dữ liệu nguồn.
assert len(events) == 40
assert events["event_id"].is_unique
assert events["user_id"].nunique() == 16
assert events["event_at"].notna().all()
assert set(events["step"]) == set(STEPS)
assert events["step"].value_counts().reindex(STEPS).tolist() == [
    7, 12, 11, 10
]
assert (
    events[events["step"].eq("D")]["user_id"].nunique() == 10
)

# 2. Một state machine cho một hành trình đầu tiên của mỗi tài khoản.
def resolve_journey(one_user):
    ordered = one_user.sort_values(
        ["event_at", "event_id"], kind="stable"
    ).reset_index(drop=True)
    start = ordered.iloc[0]
    entry_index = STEP_INDEX[start["step"]]
    limit = start["event_at"] + WINDOW
    last_reached_index = entry_index
    reached = [STEPS[entry_index]]

    # Bỏ qua bước lặp/lùi và bước xa hơn bước kế tiếp.
    # Không tự kéo deadline khi có B, C hoặc lặp B.
    for row in ordered.iloc[1:].itertuples(index=False):
        if row.event_at >= limit:
            break
        if STEP_INDEX[row.step] == last_reached_index + 1:
            last_reached_index += 1
            reached.append(STEPS[last_reached_index])

    return pd.Series({
        "user_id": start["user_id"],
        "entry": STEPS[entry_index],
        "entry_at": start["event_at"],
        "reached": tuple(reached),
        "reached_D": "D" in reached,
        "any_D_event": one_user["step"].eq("D").any(),
    })

per_user = pd.DataFrame([
    resolve_journey(group)
    for _, group in events.groupby("user_id", sort=True)
]).reset_index(drop=True)

assert len(per_user) == 16
assert per_user["user_id"].is_unique
assert per_user["entry"].value_counts().reindex(STEPS).tolist() == [
    7, 5, 3, 1
]
assert per_user["any_D_event"].sum() == 10

# 3. Phễu đóng: chỉ tài khoản có điểm vào đầu tiên = A.
closed = per_user.loc[per_user["entry"].eq("A")].copy()
closed_counts = [
    int(closed["reached"].map(lambda v: step in v).sum())
    for step in STEPS
]
assert closed_counts == [7, 5, 4, 2]
assert abs(closed_counts[-1]/closed_counts[0] - 2/7) < 1e-12

# 4. Phễu mở: cho phép vào tại A/B/C/D, nhưng KHÔNG
# tự tạo các bước nằm trước điểm vào.
open_counts = [
    int(per_user["reached"].map(lambda v: step in v).sum())
    for step in STEPS
]
assert open_counts == [7, 10, 10, 6]
assert per_user["reached_D"].sum() == 6

# 5. Báo số người và tỷ lệ tới D theo điểm vào.
by_entry = (
    per_user.groupby("entry", sort=True)
    .agg(
        n=("user_id", "nunique"),
        reached_D=("reached_D", "sum")
    )
    .reindex(STEPS)
)
by_entry["suffix_to_D_rate"] = (
    by_entry["reached_D"] / by_entry["n"]
)
assert by_entry["n"].tolist() == [7, 5, 3, 1]
assert by_entry["reached_D"].tolist() == [2, 1, 2, 1]
assert int(by_entry["reached_D"].sum()) == 6

# 6. Tỷ lệ chuyển bước có điều kiện theo tập REACHED trước đó.
def transition(from_step, to_step):
    reachable = per_user.loc[
        per_user["reached"].map(lambda v: from_step in v)
    ]
    num = int(reachable["reached"].map(
        lambda v: to_step in v
    ).sum())
    den = len(reachable)
    return (num, den, num/den if den else float("nan"))

assert transition("A", "B")[:2] == (5, 7)
assert transition("B", "C")[:2] == (7, 10)
assert transition("C", "D")[:2] == (5, 10)

# 7. Một số case ranh giới rất dễ làm sai.
lookup = per_user.set_index("user_id")
assert lookup.loc["u05", "reached"] == ("A", "B", "C", "D")
assert lookup.loc["u06", "reached"] == ("A",)
assert lookup.loc["u13", "reached"] == ("B",)
assert lookup.loc["u14", "reached"] == ("A", "B", "C")
assert lookup.loc["u15", "reached"] == ("B", "C")
assert lookup.loc["u16", "reached"] == ("C", "D")
assert lookup.loc["u12", "reached"] == ("D",)

print("Event counts by step:", Counter(events["step"]))
print("Closed stage reach:", dict(zip(STEPS, closed_counts)))
print("Open stage reach:", dict(zip(STEPS, open_counts)))
print("By entry:\n", by_entry)
print("Closed A→D:", 2/7)
print("Open first-entry→D:", 6/16)
print("Any D event users:", int(per_user["any_D_event"].sum()))
print("Transitions:", [
    transition("A", "B"),
    transition("B", "C"),
    transition("C", "D"),
])
```

### 11.1. Cách kiểm tra logic trước khi dùng dữ liệu sản xuất

Mã trên được giữ ngắn để tập trung vào **hợp đồng phễu**. Nó cố ý không:

- Tự tách nhiều journey của một user trong thời gian dài;
- Nối cookie và tài khoản chưa có bằng chứng;
- Tính xác suất thống kê hoặc CI cho chuyển đổi;
- Xử lý event đến muộn qua `ingested_at`;
- Xử lý nhiều event cùng thời điểm thiếu sequence đáng tin;
- Tự nhận một event D là giao dịch đã được đối soát tài chính.

Trong sản xuất cần đưa những điều này vào **pipeline dữ liệu và test**, không chỉ thay một dòng code để làm phễu cho ra tỷ lệ “hợp lý”.

**Lưu ý hiệu năng:** phương thức `groupby` + vòng lặp per-user ở đây dễ học nhưng có thể chậm khi có hàng chục triệu event. Có thể tối ưu bằng SQL window/state machine, batch processing hoặc hệ thống stream đã version hóa, nhưng phải xác minh thuật toán tối ưu cho **cùng kết quả trên bộ dữ liệu kiểm thử**, nhất là lặp bước và bỏ bước.

## 12. R cơ bản: tái tạo đúng 16 hành trình và hai bộ số đếm

Đoạn mã dùng **base R**, không cần gói ngoài. Thay vì đọc CSV, nó định nghĩa đường đi bằng cặp `bước@phút`, giống Python. Mỗi đường đi tạo `event_id` riêng; số phút `1501` thể hiện D quá hạn.

```r
paths <- list(
  u01=c("A@0","B@3","C@6","D@12"),
  u02=c("A@0","B@4","C@6"),
  u03=c("A@0","B@4"),
  u04=c("A@0"),
  u05=c("A@0","B@2","B@4","C@5","D@8"),
  u06=c("A@0","C@6","D@8"),
  u07=c("B@0","C@4","D@10"),
  u08=c("B@0","C@3"),
  u09=c("B@0"),
  u10=c("C@0","D@5"),
  u11=c("C@0"),
  u12=c("D@0"),
  u13=c("B@0","D@3"),
  u14=c("A@0","B@3","C@6","D@1501"),
  u15=c("B@0","C@7","D@1501"),
  u16=c("C@0","B@2","D@6")
)
steps <- c("A","B","C","D")

# Một dòng cho mỗi event, không có trùng event_id.
events <- do.call(rbind, lapply(names(paths), function(user) {
  pair <- strsplit(paths[[user]], "@", fixed=TRUE)
  data.frame(
    user_id=user,
    event_id=sprintf("%s-%02d", user, seq_along(pair)),
    step=vapply(pair, function(p) p[[1]], character(1)),
    minute=as.integer(vapply(
      pair, function(p) p[[2]], character(1)
    )),
    stringsAsFactors=FALSE
  )
}))

stopifnot(
  nrow(events)==40,
  !anyDuplicated(events$event_id),
  length(unique(events$user_id))==16,
  identical(as.integer(table(factor(
    events$step, levels=steps
  ))), c(7L,12L,11L,10L)),
  sum(events$step=="D")==10
)

# Một state machine strict ordered suffix trong < 24 giờ.
resolve_user <- function(z) {
  z <- z[order(z$minute, z$event_id), , drop=FALSE]
  start_min <- z$minute[1]
  entry_idx <- match(z$step[1], steps)
  last <- entry_idx
  reached <- steps[entry_idx]
  if (nrow(z) >= 2) {
    for (i in seq.int(2L, nrow(z))) {
      if (z$minute[i] >= start_min+1440L) break
      next_idx <- match(z$step[i], steps)
      if (!is.na(next_idx) && next_idx==last+1L) {
        last <- last+1L
        reached <- c(reached, steps[last])
      }
    }
  }
  data.frame(
    user_id=z$user_id[1],
    entry=steps[entry_idx],
    A=("A" %in% reached),
    B=("B" %in% reached),
    C=("C" %in% reached),
    D=("D" %in% reached),
    any_D=any(z$step=="D"),
    stringsAsFactors=FALSE
  )
}

per_user <- do.call(rbind, lapply(
  split(events, events$user_id), resolve_user
))
stopifnot(
  nrow(per_user)==16,
  !anyDuplicated(per_user$user_id),
  identical(as.integer(table(factor(
    per_user$entry, levels=steps
  ))), c(7L,5L,3L,1L))
)

# Closed: chỉ những journey có entry A.
closed <- per_user[per_user$entry=="A", ]
closed_counts <- colSums(closed[, steps, drop=FALSE])

# Open: tất cả journey, nhưng không tự thêm bước trước entry.
open_counts <- colSums(per_user[, steps, drop=FALSE])
stopifnot(
  identical(as.integer(closed_counts), c(7L,5L,4L,2L)),
  identical(as.integer(open_counts), c(7L,10L,10L,6L)),
  sum(per_user$any_D)==10
)

by_entry <- do.call(rbind, lapply(steps, function(s) {
  z <- per_user[per_user$entry==s, ]
  data.frame(
    entry=s,
    n=nrow(z),
    reaches_D=sum(z$D),
    rate=sum(z$D)/nrow(z)
  )
}))
stopifnot(
  identical(by_entry$n, c(7L,5L,3L,1L)),
  identical(as.integer(by_entry$reaches_D), c(2L,1L,2L,1L))
)

transition <- function(from, to) {
  eligible <- per_user[per_user[[from]], , drop=FALSE]
  c(converted=sum(eligible[[to]]),
    eligible=nrow(eligible),
    rate=mean(eligible[[to]]))
}
stopifnot(
  transition("A","B")[["converted"]]==5,
  transition("B","C")[["converted"]]==7,
  transition("C","D")[["converted"]]==5
)

print(closed_counts)
print(open_counts)
print(by_entry)
cat("Closed A-to-D:", sum(closed$D)/nrow(closed), "\n")
cat("Open reached D:", sum(per_user$D)/nrow(per_user), "\n")
cat("Any D event:", sum(per_user$any_D), "\n")
```

**Hai lưu ý khi đọc code R:**

1. `colSums(per_user[,steps])` đếm các cờ **đã đạt bước trong chuỗi**, không đếm số event thô.
2. `table(factor(...,levels=steps))` giữ thứ tự A/B/C/D cố định, tránh đổi vị trí cột vì thứ tự chữ hoặc thiếu bước.

R và Python cần cho cùng kết quả **closed [7,5,4,2]**, **open [7,10,10,6]**, entry **[7,5,3,1]** và **10 người có D event**. Tuy nhiên đây là **đối soát logic số học trên dữ liệu giả định**, không bảo đảm một cấu hình công cụ analytics bên ngoài dùng cùng định nghĩa.

## 13. SQL: chuẩn bị dữ liệu đúng grain trước khi áp thuật toán phễu

Với dữ liệu thật, không nên nhảy thẳng từ event log vào `COUNT(*)` theo tên sự kiện. Trước hết tạo **bảng sự kiện chuẩn**, khử duplicate, lọc tập eligible và xác định **điểm vào đầu tiên**. Sau đó áp state machine hoặc phương pháp cửa sổ phù hợp để kiểm tra thứ tự.

Ví dụ **PostgreSQL minh họa** (không phải toàn bộ truy vấn tính phễu hoàn chỉnh):

```sql
-- Hợp đồng nguồn: event_id duy nhất sau dedup; user_id đã xác minh.
-- :start_utc, :end_utc là ranh giới tuyển journey đầu tiên,
-- ví dụ ngày 2026-11-10 UTC. Dữ liệu theo dõi cần chứa ít nhất
-- 24 giờ sau điểm vào và đã đạt watermark hoàn tất.
WITH canonical_events AS (
    SELECT DISTINCT ON (event_id)
        event_id, user_id, event_name, event_at
    FROM valid_product_events
    WHERE event_name IN (
        'home_view',
        'search_results_view',
        'product_detail_view',
        'order_paid'
    )
      AND user_id IS NOT NULL
    ORDER BY event_id, ingested_at ASC
),
first_candidates AS (
    SELECT
        user_id,
        event_id,
        event_name,
        event_at,
        ROW_NUMBER() OVER (
            PARTITION BY user_id
            ORDER BY event_at, event_id
        ) AS rn
    FROM canonical_events
    WHERE event_at >= :start_utc AND event_at < :end_utc
),
journey_starts AS (
    SELECT
        user_id, event_id AS first_event_id,
        event_name AS entry_event,
        event_at AS first_event_at
    FROM first_candidates
    WHERE rn=1
)
SELECT
    entry_event,
    COUNT(*) AS journey_count
FROM journey_starts
GROUP BY entry_event
ORDER BY entry_event;
```

Kết quả kỳ vọng trên bộ 16 user: `home_view=7`, `search_results_view=5`, `product_detail_view=3`, `order_paid=1`.

**Đây chỉ là bước đếm điểm vào.** Không được lấy nó làm phễu hoàn chỉnh: phải theo dõi **thứ tự bước sau entry** và giới hạn **24 giờ tính từ điểm vào**, như hai chương trình Python/R trên.

### 13.1. Các điều kiện SQL dễ gây sai

- `DISTINCT ON (event_id)` chọn một dòng theo `ingested_at` nhưng phải **audit các event_id trùng có nội dung khác nhau**; nếu không có chính sách resolution, chọn sớm nhất chưa chắc đúng.
- Truy vấn điểm vào cần dùng đúng **kỳ tuyển journey** và phải đọc **event sau kỳ tuyển** để có đủ 24 giờ theo dõi. Nếu chỉ query event trong đúng ngày 10/11, `u14/u15` không có D ngày 11/11; trong bài chúng bị loại bởi deadline 24h, nhưng **phải loại vì quy tắc**, không phải vì thiếu dữ liệu một cách vô tình.
- Đừng join thêm bảng đơn hàng nhiều dòng làm **nhân số event**, rồi `COUNT(*)` để tính user.
- `MIN(event_at)` theo từng tên event có thể làm mất thứ tự thật. Ví dụ B sau C trong `u16` không phải B trước C; cần xét **chuỗi có thứ tự**.
- Nếu cần chọn một hành trình sau khi người dùng quay lại, phải xác định **quy tắc re-entry/reset** và việc dùng event nào để mở journey mới.

### 13.2. Những assert quan trọng ở mỗi giai đoạn

```text
RAW → CANONICAL:
  event_id không bị nhân; xung đột ID đã được xử lý/cảnh báo.

CANONICAL → FIRST JOURNEY:
  mỗi user đủ điều kiện có tối đa 1 journey đầu tiên.

JOURNEY → FUNNEL:
  entry thuộc A/B/C/D đúng thiết kế;
  mọi bước "reached" phải thuộc suffix của entry;
  bước sau chỉ được reach khi bước liền trước đã reach;
  không dùng event_at ≥ entry_at+24h.

FUNNEL → REPORT:
  SUM(số người theo entry)=số user đầu vào;
  closed stage counts không tăng: A ≥ B ≥ C ≥ D;
  open stage count có thể tăng do người vào giữa;
  reached_D ≤ số người có event D thô;
  tách D trực tiếp khỏi C→D;
  mọi tỷ lệ ghi rõ mẫu số.
```

## 14. Bẫy khi so sánh chuyển đổi theo kênh và theo thời gian

### 14.1. Thay đổi tỷ trọng điểm vào có thể đảo diễn giải

Giả sử ở tuần 1, đa số người bắt đầu A; ở tuần 2, chiến dịch deep link khiến nhiều người vào C hoặc mua lại trực tiếp ở D. Một tỷ lệ mở tổng thể có thể tăng dù **mỗi nhóm điểm vào riêng** không cải thiện.

Ví dụ minh họa **độc lập** với bộ 16 user:

| Tuần | Nhóm vào A | Nhóm vào C | Tỷ lệ đạt D từ điểm vào A | Tỷ lệ đạt D từ điểm vào C | Tỷ lệ mở gộp |
|:--|--:|--:|--:|--:|--:|
| **Tuần 1** | 80 hành trình | 20 hành trình | **20/80=25%** | **10/20=50%** | **30/100=30%** |
| **Tuần 2** | 20 hành trình | 80 hành trình | **5/20=25%** | **40/80=50%** | **45/100=45%** |

Tỷ lệ của **từng nhóm A và C không đổi** (25%, 50%), nhưng tỷ lệ mở gộp tăng **30%→45%** chỉ vì tăng tỷ trọng traffic đi vào C. Nếu báo “phễu cải thiện +15 pp” mà không nêu cơ cấu điểm vào, người đọc có thể nhầm một thay đổi **mix người dùng** thành cải thiện **chất lượng bước chuyển**.

Đây là một biểu hiện của **thiên lệch cơ cấu/aggregation effect**, liên quan đến trực giác của nghịch lý Simpson trong các trường hợp phù hợp. Muốn đánh giá chất lượng:

1. Báo **phân bố entry points** theo tuần/kênh;
2. Báo **tỷ lệ hoàn tất theo từng entry group**;
3. Nếu cần một chỉ số tổng so sánh qua thời gian, cân nhắc **chuẩn hóa cơ cấu điểm vào** bằng trọng số tham chiếu cố định đã chốt và giải thích estimand;
4. Không chọn trọng số sau khi thấy mức tăng nào làm dashboard đẹp hơn.

### 14.2. Đếm người mới, người cũ và người mua lại

Người đã từng mua có thể vào thẳng D hoặc C dễ hơn người mới. Nếu phễu mở trộn họ với người đăng ký lần đầu, tỷ lệ hoàn tất có thể không phản ánh khó khăn onboarding.

Phân tích có thể tách theo thuộc tính **có trước hành trình**:

- Người dùng mới/chưa từng mua so với người mua lại;
- Nguồn traffic Organic/Paid/Referral;
- Web/App;
- Nhóm có/không có deep link hợp lệ.

**Cẩn trọng:** các biến phân đoạn hình thành **sau treatment** trong một A/B test (ví dụ “đã vào C” do chính biến thể B khuyến khích) có thể gây selection bias nếu dùng để so hai arm. Dùng entry group cho **chẩn đoán** thì hữu ích, nhưng nó không tự là quần thể ngẫu nhiên được gán độc lập.

### 14.3. Khi đang phân tích A/B test

Nếu muốn ước lượng tác động nhân quả của thay đổi giao diện:

- **Primary KPI** nên được xác định trên **đơn vị randomization được gán** (ví dụ người dùng), với mẫu số ITT và cửa sổ outcome đã chốt;
- Phễu đóng/mở là **chỉ số trung gian chẩn đoán** nếu entry hoặc reach bị treatment ảnh hưởng;
- Chọn nhóm chỉ gồm “người đã vào C” sau treatment có thể làm mất tính so sánh A/B ban đầu;
- Phải kiểm tra **sample ratio mismatch**, tracking/exposure, mẫu số và mức độ missing trước khi đọc uplift;
- Cần báo CI/p-value theo thiết kế và ý nghĩa kinh doanh, không suy nhân quả từ đồ thị phễu mô tả.

**Quan hệ quan sát “người vào C mua nhiều hơn” không có nghĩa bắt mọi người vào C sẽ làm họ mua nhiều hơn.** Nhóm vào C có thể vốn đã có ý định mua cao hơn.

## 15. Kiểm tra tracking trước khi quyết định bỏ bước là lỗi hành vi

### 15.1. Sự kiện D mà không có C: hai nhóm nguyên nhân

**Đường đi hợp lệ:** mua lại một chạm, API/order backend hỗ trợ thanh toán không cần trang chi tiết, hoặc trải nghiệm offline/lưu giỏ hàng. Lúc này **sự vắng mặt C là đặc tính sản phẩm**.

**Lỗi thu thập:** client mất mạng, SDK không bắn event C, webview bị chặn tracking, consent khác nhau, event tới kho dữ liệu muộn, hoặc cấu hình nguồn đã đổi. Lúc này **sự vắng mặt C là thiếu bằng chứng**, không thể kết luận người dùng thật sự không thấy C.

Trước khi chọn strict funnel để ra quyết định, cần làm rõ:

- Sự kiện nào được phát **server-side** và sự kiện nào **client-side**;
- Các bước có thật sự **bắt buộc** về UI/logic không;
- Độ bao phủ tracking theo platform, version, country và login state;
- Sự kiện nào có thể là **multiple-to-one** hoặc duplicated;
- Có đường đi vòng hợp lệ không;
- Event D có trạng thái thanh toán **thật sự thành công** không.

### 15.2. Một bảng QA nên có

| Kiểm tra | Cách thực hiện | Hệ quả nếu bỏ qua |
|:--|:--|:--|
| **Uniqueness `event_id`** | Số dòng sau dedupe, số event ID xung đột | Lặp bước làm phình số lượt/đếm người. |
| **User mapping** | Auth/session/cookie và máy dùng chung | Ghép sai hai người thành một hành trình. |
| **Step coverage** | Tỷ lệ event tại từng nguồn/platform | Phễu ghi “skip” giả do mất log. |
| **Thứ tự** | `event_at`, sequence, clock skew | B/C đảo thứ tự hoặc event D xảy ra trước bước nguồn. |
| **Window maturity** | Cửa sổ 24h + ingestion watermark | Người chưa đủ hạn bị coi là drop-off. |
| **D hợp lệ** | `order_id`, trạng thái paid, refund/duplicate | Tính click hoặc order chưa thanh toán thành D. |
| **Direct entry** | Link/referrer, deep link, reorder API | Nhầm vào B/C/D là tracking lỗi. |
| **Cross-session** | Session boundary và account identity | Hành trình bị chia đôi hoặc nối nhầm. |
| **Tính ổn định schema** | Event name, phiên bản app/SDK | Xu hướng gãy do đổi tên event. |
| **Re-entry** | Chỉ một hành trình hay nhiều attempt | Người hoạt động nhiều bị đếm trùng. |

### 15.3. Các mẫu số không nên thay đổi âm thầm

Một cách làm dễ tạo “phễu ảo” là chỉ lấy những người có đủ cả bốn event, rồi **mẫu số A cũng chính là số hoàn tất D**. Kết quả sẽ là 100% theo định nghĩa và không giúp phát hiện rơi rụng.

Ngược lại, đưa tất cả người đăng ký chưa từng có event A/B/C/D vào mẫu số **phễu bắt đầu ở A** cũng sai: họ **không thuộc tập hành trình bắt đầu ở A**. Nếu muốn đo activation trong toàn bộ user đăng ký, đó là metric **khác** với mẫu số signup.

## 16. Thiết kế dashboard phễu có thể kiểm toán

Một dashboard tốt cần các vùng số liệu:

| Vùng | Dữ liệu nên hiển thị | Ý nghĩa |
|:--|:--|:--|
| **Hợp đồng** | Loại phễu, định nghĩa bước, cấp đếm, kỳ và cửa sổ | Biết đang đo gì. |
| **Phân bố điểm vào** | `A=7, B=5, C=3, D=1` | Mức độ có nhiều đường vào. |
| **Closed stage reach** | `7→5→4→2` | Chất lượng chuỗi chuẩn từ A. |
| **Open by-entry** | Bảng reach A/B/C/D theo nhóm bắt đầu | Không trộn mẫu số khác điểm vào. |
| **Open stage reach** | `7→10→10→6` | Tổng tiếp xúc bước theo suffix, không ngụ ý giảm đơn điệu. |
| **Conditional transitions** | `A→B:5/7`, `B→C:7/10`, `C→D:5/10` | Tỷ lệ có điều kiện của người đạt bước nguồn. |
| **D reconciliation** | D thô **10**, D phễu mở **6**, D phễu đóng **2** | Thấy tác động của skip, entry và thời hạn. |
| **QA và độ chín** | Duplicate, late event, unresolved identity, tỷ lệ chờ | Đọc được mức tin cậy. |

**Không nên dùng biểu đồ cột có bước tăng 7→10 như một phễu giảm dần truyền thống mà không giải thích.** Với phễu mở, bố cục thường dễ hiểu hơn là:

- **Bảng heatmap theo nhóm điểm vào × bước đạt**, như mục 6.4;
- Biểu đồ **Sankey/path** nếu có dữ liệu tuyến đường và cần xem các nhánh hợp lệ;
- Một **phễu đóng riêng** cho nhóm bắt đầu A;
- Một cột **phân bố entry** kèm tỷ lệ đích theo từng entry group.

Nếu dùng Sankey, cũng phải phân biệt **luồng event** với **luồng người/hành trình**; lặp click sẽ làm bề rộng đường bị phóng đại nếu không chuẩn hóa theo đơn vị đếm.

### 16.1. Cách viết một đoạn tóm tắt cho người quyết định

> Trên **16 hành trình đầu tiên giả định**, chỉ **7** bắt đầu từ trang chủ A. Phễu **đóng** A→B→C→D trong 24 giờ ghi nhận **2/7=28,57%** hoàn tất chuỗi chuẩn. Phễu **mở** cho phép điểm vào ở A/B/C/D có phân bố **7/5/3/1**; **6/16=37,50%** hành trình đạt D từ điểm vào của chính mình, trong đó **một** hành trình bắt đầu trực tiếp tại D. Trong log có **10 người** từng phát sinh D, nhưng bốn trường hợp không đạt D theo chuỗi strict trong 24 giờ do thiếu bước bắt buộc hoặc quá hạn. Các tỷ lệ khác nhau vì **mẫu số và điều kiện hành trình khác nhau**, không phải vì một phương pháp đúng và một phương pháp sai. Cần xác minh các đường bỏ bước có thật sự hợp lệ và tracking có đầy đủ trước khi đưa ra thay đổi sản phẩm.

Không nên thay lời tóm tắt bằng “conversion là 37,5%” vì người đọc sẽ không biết tỷ lệ này **bao gồm cả hành trình bắt đầu tại D**.

## 17. Bài tập tự kiểm tra

**Tình huống mới, độc lập với bộ 16 người:** một ứng dụng đặt dịch vụ có **10 hành trình đầu tiên** từ tài khoản xác thực, mỗi người một hành trình. Các nhãn A/B/C/D ở đây lần lượt là `landing_view`, `service_search`, `service_detail`, `payment_success`. Mọi hành trình bắt đầu tại **09:00 UTC ngày 10/11/2026**. Số trong ngoặc là **phút kể từ điểm vào đầu tiên**. Quy tắc phân tích giữ nguyên:

- **Closed:** chỉ journey có bước đầu A, rồi B→C→D đúng thứ tự.
- **Open:** cho phép bước đầu A/B/C/D, chỉ đi qua phần suffix còn lại **đúng thứ tự**, không tự thêm bước bỏ qua.
- **Cửa sổ:** trong `[t_0,t_0+24h)`, không reset theo từng bước.
- **Mỗi tài khoản một journey đầu tiên**; event lặp không tạo hành trình mới.

| Người | Chuỗi event | Ghi chú |
|:--|:--|:--|
| **v01** | A(0) → B(2) → C(5) → D(8) | Chuỗi đầy đủ. |
| **v02** | A(0) → B(2) → C(6) | Không có D. |
| **v03** | A(0) → C(5) → D(8) | Bỏ B. |
| **v04** | B(0) → C(4) → D(9) | Bắt đầu B. |
| **v05** | B(0) → D(7) | Bỏ C. |
| **v06** | C(0) → D(4) | Bắt đầu C. |
| **v07** | C(0) | Chỉ có C. |
| **v08** | D(0) | Bắt đầu D. |
| **v09** | A(0) → B(2) → C(5) → D(1501) | D quá 24h. |
| **v10** | B(0) → C(3) → D(1501) | D quá 24h. |

**Yêu cầu:**

1. Đếm số hành trình bắt đầu ở A, B, C, D. Tổng có bằng 10 không?
2. Tính phễu đóng **A, B, C, D** và tỷ lệ A→D so với mẫu số A.
3. Tính **ma trận open** theo nhóm điểm vào, số reached A/B/C/D và số đạt D.
4. Tính số người đạt từng bước trong **phễu mở**. Vì sao bước B có thể lớn hơn bước A?
5. Tính tỷ lệ chuyển có điều kiện A→B, B→C, C→D trong phễu mở với **mẫu số đúng**.
6. Có bao nhiêu người có **D event thô**? Vì sao số này khác số reached D của open và closed?
7. Nếu analyst lấy số open reached D chia số closed reached A, tỷ lệ được tạo ra có trả lời một câu hỏi funnel hợp lệ không?
8. Nếu từ tháng sau sản phẩm hỗ trợ đường hợp lệ `A→C→D` không cần B, ta nên sửa metric cũ, tạo metric/luồng mới, hay tự thêm B vào log?

### 17.1. Đáp án tự đối chiếu

**1. Entry distribution:**

```text
A: v01,v02,v03,v09 = 4.
B: v04,v05,v10 = 3.
C: v06,v07 = 2.
D: v08 = 1.
Tổng = 4+3+2+1 = 10.
```

**2. Closed funnel:**

```text
A = 4 (v01,v02,v03,v09).
B sau A = 3 (v01,v02,v09).
C sau B = 3 (v01,v02,v09).
D sau C trong 24h = 1 (v01).

Tỷ lệ A→D = 1/4 = 25,00%.
```

`v03` dừng ở A vì thiếu B; `v09` dừng ở C vì D phút 1501 vượt quá cửa sổ 1440 phút.

**3–4. Phễu mở theo điểm vào:**

| Nhóm vào | Số người | Reached A | Reached B | Reached C | Reached D |
|:--|--:|--:|--:|--:|--:|
| **A** | **4** | 4 | 3 | 3 | 1 |
| **B** | **3** | 0 | 3 | 2 | 1 |
| **C** | **2** | 0 | 0 | 2 | 1 |
| **D** | **1** | 0 | 0 | 0 | 1 |
| **Tổng** | **10** | **4** | **6** | **7** | **4** |

`B=6` lớn hơn `A=4` vì **ba** người bắt đầu thẳng B; không được coi `6/4=150\%` là tỷ lệ chuyển A→B.

Tỷ lệ open tới D từ điểm vào là `4/10=40\%`, trong đó **v08** là một hành trình bắt đầu tại D.

**5. Tỷ lệ chuyển có điều kiện:**

```text
A→B: 3/4 = 75,00%.

B→C:
  mẫu số = 3 từ A đã đạt B + 3 vào B = 6;
  tử số = 3 từ A đã đạt C + 2 từ B đã đạt C = 5.
  tỷ lệ = 5/6 ≈ 83,33%.

C→D:
  mẫu số = 3 từ A + 2 từ B + 2 vào C = 7;
  tử số = 1 từ A + 1 từ B + 1 từ C = 3.
  tỷ lệ = 3/7 ≈ 42,86%.

D trực tiếp: v08, không thuộc tử số C→D.
```

**6. Paid event thô:** `v01,v03,v04,v05,v06,v08,v09,v10` = **8 người** có D. Open reached D chỉ **4** (`v01,v04,v06,v08`); closed reached D chỉ **1** (`v01`). Những hành trình khác có D **thiếu bước cần thiết hoặc quá hạn**.

**7. Mẫu số trộn:** `4/4=100\%` nếu lấy D của phễu mở chia A của phễu đóng trong bài tập. Kết quả này **không đo A→D** (đúng là `1/4=25\%`) và cũng không đo open reach rate (đúng `4/10=40\%`). Mẫu số và tử số từ **hai quần thể khác nhau**; phép chia không có diễn giải funnel phù hợp.

**8. Đường đi hợp lệ mới:** nếu sản phẩm cho phép `A→C→D`, nên **định nghĩa thêm nhánh hợp lệ hoặc metric version mới**, rồi tái tính nhất quán các kỳ nếu cần so sánh. Không tự tạo B trong log thô và không âm thầm đổi phễu strict cũ khi đang so xu hướng lịch sử.

### 17.2. Mã Python ngắn để tự kiểm tra đáp án

```python
from collections import Counter

steps = "ABCD"
sample = {
    "v01": [("A",0),("B",2),("C",5),("D",8)],
    "v02": [("A",0),("B",2),("C",6)],
    "v03": [("A",0),("C",5),("D",8)],
    "v04": [("B",0),("C",4),("D",9)],
    "v05": [("B",0),("D",7)],
    "v06": [("C",0),("D",4)],
    "v07": [("C",0)],
    "v08": [("D",0)],
    "v09": [("A",0),("B",2),("C",5),("D",1501)],
    "v10": [("B",0),("C",3),("D",1501)],
}
assert len(sample) == 10

result = []
for user, flow in sample.items():
    ordered = sorted(flow, key=lambda x: x[1])
    entry = ordered[0][0]
    last = steps.index(entry)
    reached = [entry]
    start_min = ordered[0][1]
    for step, minute in ordered[1:]:
        if minute >= start_min + 1440:
            break
        if steps.index(step) == last + 1:
            last += 1
            reached.append(step)
    result.append({
        "user": user, "entry": entry,
        "reached": tuple(reached),
        "has_D_event": any(step == "D" for step, _ in flow),
    })

entry = Counter(r["entry"] for r in result)
closed = [r for r in result if r["entry"] == "A"]
closed_counts = [
    sum(s in r["reached"] for r in closed) for s in steps
]
open_counts = [
    sum(s in r["reached"] for r in result) for s in steps
]
open_d_by_entry = [
    sum(
        r["entry"] == s and "D" in r["reached"]
        for r in result
    ) for s in steps
]
assert [entry[s] for s in steps] == [4, 3, 2, 1]
assert closed_counts == [4, 3, 3, 1]
assert open_counts == [4, 6, 7, 4]
assert open_d_by_entry == [1, 1, 1, 1]
assert sum(r["has_D_event"] for r in result) == 8

def trans(a, b):
    eligible = [r for r in result if a in r["reached"]]
    return (
        sum(b in r["reached"] for r in eligible),
        len(eligible)
    )
assert trans("A","B") == (3, 4)
assert trans("B","C") == (5, 6)
assert trans("C","D") == (3, 7)

print("Entry:", entry)
print("Closed:", closed_counts, "rate:", 1/4)
print("Open:", open_counts, "rate:", 4/10)
print("Transitions:", trans("A","B"),
      trans("B","C"), trans("C","D"))
```

## 18. Checklist trước khi công bố một funnel

- [ ] **Câu hỏi kinh doanh** được chốt: đánh giá luồng từ A hay mọi đường vào A/B/C/D?
- [ ] **Loại phễu** được định nghĩa bằng quy tắc thật, không chỉ nhãn “open/closed” của vendor.
- [ ] Đã xác định **đơn vị phân tích**: account, session, anonymous journey hay attempt.
- [ ] Đã chốt **điểm vào đầu tiên** và liệu có cho phép mở hành trình mới/re-entry không.
- [ ] Bước A/B/C/D có **tên event, nguồn, trạng thái nghiệp vụ và schema version** rõ ràng.
- [ ] Đã kiểm tra **event_id trùng, user_id hợp lệ, thứ tự theo event_at** và ranh giới phiên.
- [ ] Đã xác định **strict order, unordered, adjacent hoặc branching**, không tự suy diễn event bị bỏ qua.
- [ ] Đã ghi rõ **cửa sổ 24 giờ từ bước đầu** hay cửa sổ giữa các bước và cách xử lý event đúng deadline.
- [ ] Đã chờ **watermark/grace** đủ cho hành trình cuối kỳ; không biến chưa đủ theo dõi thành drop-off.
- [ ] Với phễu đóng, mẫu số chỉ gồm **hành trình đủ điều kiện bắt đầu A** theo quy tắc đã chốt.
- [ ] Với phễu mở, đã báo **phân bố điểm vào**, bảng by-entry và **không bịa các bước trước điểm vào**.
- [ ] **Tỷ lệ chuyển bước** dùng mẫu số **những hành trình thật sự đạt bước nguồn**, không chia counts từ các quần thể khác nhau.
- [ ] **Direct D** được báo riêng, không dùng làm chuyển đổi C→D hoặc A→D khi không có bước trước.
- [ ] Đã đối soát **số D event thô, số người có D, D trong open, D trong closed** và giải thích chênh.
- [ ] Đã kiểm tra **đường skip hợp lệ** so với **lỗi tracking** trước khi quy một “drop” thành vấn đề UX.
- [ ] So sánh các tuần/kênh có cùng **định nghĩa phễu, identity, thời hạn và cơ cấu entry point** hoặc có phân tích độ nhạy.
- [ ] Kết luận về **A/B test** không điều kiện hóa tùy tiện theo bước phát sinh sau treatment.
- [ ] Đã lưu **snapshot dữ liệu, truy vấn/mã, phiên bản định nghĩa, quy tắc join, QA và giải thích mẫu số** để tái chạy.

**Ghi nhớ:** Phễu **đóng** trả lời hành trình từ **điểm đầu bắt buộc** và giữ một mẫu số chung cho chuỗi chuẩn. Phễu **mở** cho phép người dùng **bắt đầu ở nhiều bước**, nhưng **không được tự coi họ đã đi qua các bước phía trước**; vì thế số người tại bước sau có thể cao hơn bước trước. Khi báo chuyển đổi, phải nêu **đơn vị, entry point, thứ tự, cửa sổ thời gian và mẫu số phù hợp**. Với DATA_ANALYTICS, chọn phễu đúng từ câu hỏi kinh doanh và kiểm toán dữ liệu trước sẽ giúp phân biệt **đường đi hợp lệ, lỗi tracking và thay đổi trải nghiệm thực sự**, tránh những tỷ lệ hấp dẫn nhưng vô nghĩa.
