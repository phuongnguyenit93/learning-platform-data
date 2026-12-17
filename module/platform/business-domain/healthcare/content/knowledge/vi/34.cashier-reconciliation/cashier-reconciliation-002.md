# Đối chiếu tiền mặt thực có với phiếu thu và phiếu chi hoàn

> **Trọng tâm bài học:** Đối chiếu ảnh chụp điểm độc lập với tập sự kiện giả lập đã được chọn đúng phạm vi, trạng thái và phiên bản. **Nguyên tắc cốt lõi:** Chỉ tính mỗi sự kiện có hiệu lực một lần; tổng khớp không thay thế việc kiểm tra liên kết và nhãn trách nhiệm trong bộ đề.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ, lịch hẹn, lượt khám, yêu cầu dịch vụ, kết quả và sự kiện điểm bằng các mã giả riêng.
- Kiểm chứng sự thống nhất của bộ đề, phạm vi, đơn vị và khoảng mốc logic giữa hai ảnh chụp với danh sách sự kiện.
- Chọn đúng một phiên bản hiệu lực cho mỗi sự kiện, phân biệt dòng xuất lặp với bản thể xung đột.
- Tính `I`, `R`, `E`, `D` bằng điểm nguyên không quy đổi và diễn giải giới hạn của từng kết quả.
- Kiểm tra riêng nhãn trách nhiệm, liên kết đối tượng và lịch sử thay thế ngay cả khi chênh lệch bằng 0.
- Lập sản phẩm phân tích tái tạo được, gồm bản thể được chọn, lý do loại và trạng thái chưa đủ dữ kiện khi cần.

## 1. Phạm vi của bài học

Trong chương **Đối soát thu ngân**, tên bài chỉ một bài toán đối chiếu giữa trạng thái quan sát và các sự kiện làm thay đổi trạng thái. Bài này chỉ học bài toán đó trên **bộ dữ liệu lớp học**, không mô tả cách kiểm kê, thu, chi hoặc xử lý tiền thật.

Toàn bộ ví dụ dùng mã bắt đầu bằng `SIM-` và **điểm mô phỏng không quy đổi**. Điểm không phải tiền, không tương ứng mệnh giá, không biểu diễn khoản thanh toán và không dùng để quyết định giao dịch thật. “Phiếu thu” và “phiếu chi hoàn” dưới đây đều là tên của **bản ghi giả lập**. “Thực có” được thay bằng một ảnh chụp trạng thái điểm do đề bài cung cấp độc lập với danh sách sự kiện.

Mục tiêu chuyên môn là phân tích được:

- Hai nguồn dữ liệu có cùng phạm vi và cùng mốc chốt logic hay không.
- Bản ghi nào có hiệu lực, bị thay thế, bị vô hiệu hoặc còn chờ trong mô hình.
- Vì sao số tổng khớp chưa đủ chứng minh từng bản ghi khớp.
- Cách biểu diễn chênh lệch và truy vết về mã sự kiện, phiên bản và đối tượng nghiệp vụ.

Bài không đưa ra hướng dẫn kế toán, pháp lý, tài chính, chẩn đoán hoặc điều trị. Không suy diễn mô hình học tập thành quy trình áp dụng tại một cơ sở y tế.

## 2. Phân biệt các đối tượng trước khi đối chiếu

Một hồ sơ người bệnh không đồng nghĩa với một lịch hẹn hay một lượt khám. Nếu lấy nhầm đối tượng làm khóa, kết quả đối chiếu có thể đúng tổng nhưng sai liên kết.

| Đối tượng giả lập | Ý nghĩa trong mô hình | Không được đồng nhất với |
|---|---|---|
| `SIM-PAT-*` | Hồ sơ định danh người bệnh giả | Lịch hẹn hoặc một phiếu |
| `SIM-APT-*` | Lịch hẹn giả | Lượt khám đã hình thành |
| `SIM-VIS-*` | Lượt khám giả gắn với một lần phục vụ | Toàn bộ lịch sử của một người bệnh |
| `SIM-ORD-*` | Yêu cầu dịch vụ giả trong lượt | Kết quả hoặc sự kiện điểm |
| `SIM-RES-*` | Kết quả giả có phiên bản | Phiếu thu hoặc phiếu hoàn |
| `SIM-DOC-*` | Phiếu giả làm nguồn tham chiếu | Sự kiện được tính tự động chỉ vì phiếu tồn tại |
| `SIM-EVT-*` | Sự kiện điểm giả có định danh và phiên bản | Mỗi dòng xuất dữ liệu |

Một phiếu có thể được xuất lại nhiều lần. Một sự kiện có thể có nhiều phiên bản. Vì vậy, **số dòng, số phiếu và số sự kiện có hiệu lực là ba đại lượng khác nhau**.

Ví dụ: `SIM-PAT-01` có lịch hẹn `SIM-APT-01`, lượt `SIM-VIS-01` và yêu cầu `SIM-ORD-01`. Bản ghi `SIM-EVT-001` tham chiếu đúng yêu cầu đó. Một dòng xuất lại của `SIM-EVT-001/v1` không tạo thêm lượt, thêm dịch vụ hay thêm điểm.

## 3. Ba tập chứng cứ độc lập trong bài toán

### 3.1. Ảnh chụp đầu kỳ mô phỏng

Ảnh chụp `SIM-SNAP-OPEN` cung cấp `opening_points`: trạng thái điểm tại mốc logic mở đầu. Nó là dữ kiện của đề, không phải kết quả cộng lại từ các sự kiện đang kiểm tra.

### 3.2. Danh sách sự kiện mô phỏng

Danh sách chứa sự kiện tăng điểm, giảm điểm, lịch sử phiên bản và trạng thái. Chỉ các sự kiện thuộc đúng phạm vi, nằm sau mốc mở đầu đến hết mốc chốt và có hiệu lực tại mốc chốt mới tham gia phép đối chiếu.

Khoảng được viết rõ là `(opening_checkpoint, closing_checkpoint]`: không tính lại sự kiện đã nằm trong ảnh chụp mở đầu, có tính sự kiện hợp lệ tại mốc chốt. Đây là **mốc logic của bộ đề**, không phải hướng dẫn về thời điểm xử lý ngoài thực tế.

### 3.3. Ảnh chụp cuối kỳ mô phỏng

Ảnh chụp `SIM-SNAP-CLOSE` cung cấp `observed_points`. Ảnh chụp này phải đến từ dữ kiện quan sát độc lập trong bộ đề. Nếu tạo nó bằng chính công thức tổng sự kiện rồi so ngược lại, phép kiểm tra sẽ luôn khớp mà không phát hiện được lỗi.

Các ảnh chụp và danh sách sự kiện phải có cùng:

- `dataset_id`: bộ dữ liệu giả lập.
- `scope_id`: phạm vi so sánh trong bộ dữ liệu.
- Đơn vị `POINT_SIM_NONCONVERTIBLE`.
- Mốc mở đầu, mốc chốt và quy ước chọn phiên bản.

Thiếu một thành phần thì kết quả là **chưa đủ dữ kiện**, không phải mặc định khớp hoặc lệch.

## 4. Hợp đồng dữ liệu tối thiểu

| Trường | Ví dụ giả lập | Vai trò phân tích |
|---|---|---|
| `dataset_id` | `SIM-CLASS-01` | Ngăn trộn các bộ đề độc lập |
| `scope_id` | `SIM-ALPHA` | Chọn đúng tập sự kiện cần so |
| `event_id` | `SIM-EVT-004` | Định danh sự kiện logic |
| `version_id` | `v2` | Định danh phiên bản của sự kiện |
| `supersedes` | `SIM-EVT-004/v1` | Nối quan hệ thay thế |
| `kind` | `INCREASE` hoặc `DECREASE` | Quyết định chiều tác động điểm |
| `points` | `160` | Số điểm nguyên không âm, không quy đổi |
| `state` | `EFFECTIVE`, `VOID`, `PENDING` | Khả năng tham gia phép tính tại mốc chốt |
| `effective_checkpoint` | `SIM-K09` | Mốc phiên bản có hiệu lực trong bộ đề |
| `source_doc_id` | `SIM-DOC-R04` | Truy vết về phiếu giả |
| `visit_id`, `order_id` | `SIM-VIS-03`, `SIM-ORD-03` | Liên hệ với ngữ cảnh phục vụ giả |
| `related_event_id` | `SIM-EVT-003` | Liên hệ sự kiện giảm với sự kiện gốc |
| `responsibility_tag` | `SIM-PARTY-P` | Nhãn phân bổ trách nhiệm giả, không phải quyền lợi thật |

`points` luôn không âm; chiều tăng hoặc giảm chỉ lấy từ `kind`. Nếu vừa dùng số âm vừa đảo dấu theo loại sự kiện, một bản ghi giảm có thể bị cộng nhầm thành tăng.

Trong bộ đề này, một sự kiện có đúng một nhãn trách nhiệm. Mô hình có nhiều phần phân bổ phải biểu diễn thành các dòng con có tổng bằng điểm của sự kiện, không nhân toàn bộ điểm cho từng bên.

### Hai loại trùng phải xử lý khác nhau

**Dòng lặp hoàn toàn:** cùng `event_id`, `version_id` và toàn bộ nội dung. Đây là một lần xuất lặp; phép tính chỉ giữ một bản thể.

**Xung đột dữ liệu:** cùng `event_id`, `version_id` nhưng khác số điểm hoặc khác tham chiếu. Không được tùy chọn một dòng, lấy dòng cuối hay cộng cả hai. Kết quả phải là **chưa xác định**, kèm cặp bản ghi xung đột để người học truy nguyên trong bộ dữ liệu.

Khóa ghép `(dataset_id, scope_id, event_id, version_id)` dùng để nhận diện bản thể phiên bản. Chỉ dùng `source_doc_id` hoặc `visit_id` không đủ để phân biệt sự kiện.

## 5. Chọn sự kiện có hiệu lực trước khi cộng tổng

### 5.1. Phiên bản thay thế không phải sự kiện bổ sung

`SIM-EVT-004/v2` thay thế `SIM-EVT-004/v1`. Tại mốc mà `v2` có hiệu lực, sự kiện `SIM-EVT-004` chỉ đóng góp giá trị của `v2`. Không cộng cả lịch sử phiên bản.

Không chọn phiên bản bằng cách lấy tên phiên bản lớn nhất một cách máy móc. Cần có quan hệ thay thế, mốc hiệu lực và trạng thái phù hợp. Một phiên bản mới còn `PENDING` chưa tự thay thế phiên bản đang có hiệu lực. Nếu chuỗi thay thế phân nhánh hoặc thiếu mắt xích, phải báo dữ kiện chưa đủ.

### 5.2. Sự kiện giảm độc lập không xóa sự kiện tăng gốc

`SIM-EVT-005` là sự kiện giảm tham chiếu `SIM-EVT-001`. Hai mã sự kiện khác nhau, nên cả hai tác động đều được giữ: tăng theo sự kiện gốc và giảm theo sự kiện liên quan có hiệu lực.

Không vừa xóa sự kiện gốc vừa trừ sự kiện giảm. Đó là tính giảm hai lần.

### 5.3. Trạng thái dịch vụ không thay thế trạng thái sự kiện

Một yêu cầu dịch vụ giả được hủy không đủ để tự sinh điểm giảm. Nó chỉ tạo một tình huống cần kiểm tra quan hệ giữa trạng thái yêu cầu và các sự kiện giả đã được cung cấp.

Tương tự, một kết quả giả có bản điều chỉnh không tự tạo sự kiện tăng hoặc giảm. Nếu đề có thay đổi điểm, phải chỉ ra mã sự kiện và phiên bản riêng làm căn cứ.

### 5.4. Bản ghi vô hiệu và bản ghi chờ

Trong bộ đề này:

- `VOID`: bản ghi chưa từng có tác động điểm hiệu lực trong khoảng đang xét, nên đóng góp bằng 0.
- `PENDING`: chưa phải tác động có hiệu lực tại mốc chốt, nên đóng góp bằng 0 và được nêu riêng trong danh sách chờ.
- `SUPERSEDED`: chỉ giữ trong lịch sử truy vết, không cộng cùng phiên bản thay thế.

Định nghĩa `VOID` ở trên là hợp đồng riêng của bài tập. Không dùng nó để suy ra cách biểu diễn hủy của hệ thống khác. Nếu một bộ đề dùng cặp sự kiện gốc và sự kiện đảo, cần nêu rõ hợp đồng đó trước; không trộn hai cách biểu diễn trong cùng phép tính.

## 6. Công thức và ý nghĩa của chênh lệch

Gọi:

- `O`: điểm của ảnh chụp mở đầu.
- `I`: tổng điểm của sự kiện tăng có hiệu lực.
- `R`: tổng điểm của sự kiện giảm có hiệu lực.
- `E`: điểm cuối kỳ kỳ vọng từ danh sách sự kiện.
- `A`: điểm cuối kỳ từ ảnh chụp quan sát độc lập.
- `D`: chênh lệch quan sát trừ kỳ vọng.

```text
E = O + I - R
D = A - E
```

| Kết quả | Có thể kết luận trong bài tập | Chưa thể kết luận |
|---|---|---|
| `D = 0` | Tổng điểm của hai nguồn bằng nhau theo phạm vi đã chọn | Mọi phiếu và mọi liên kết đều đúng |
| `D > 0` | Ảnh chụp có nhiều điểm hơn mô hình kỳ vọng | Nguyên nhân hoặc trách nhiệm của một người |
| `D < 0` | Ảnh chụp có ít điểm hơn mô hình kỳ vọng | Có hành vi sai phạm hoặc có một giao dịch thật cần sửa |
| Không tính được `D` | Có dữ kiện thiếu hoặc xung đột | Mặc định bằng 0 |

Với điểm nguyên, phép so sánh là chính xác; bài này không áp dụng làm tròn hoặc ngưỡng dung sai. Một chênh lệch nhỏ không được tự bỏ qua. Chênh lệch chỉ là dấu hiệu để kiểm tra dữ liệu, không phải kết luận về hành vi con người.

## 7. Sản phẩm mẫu — Tình huống xuyên suốt: `SIM-CLASS-01`

### 7.1. Dữ kiện

Phạm vi `SIM-ALPHA`, từ sau `SIM-K00` đến hết `SIM-K10`, đơn vị duy nhất `POINT_SIM_NONCONVERTIBLE`.

- `SIM-SNAP-OPEN`: `O = 1000` điểm tại `SIM-K00`.
- `SIM-SNAP-CLOSE`: `A = 1490` điểm tại `SIM-K10`.
- Hai ảnh chụp được đề cung cấp độc lập với bảng sự kiện.
- Mọi phiên bản có hiệu lực được dùng dưới đây đều nằm trong khoảng đã nêu. Phiên bản `v2` của sự kiện 004 có hiệu lực tại `SIM-K09`; `v1` đã có hiệu lực trước đó trong khoảng này.

| Mã sự kiện / phiên bản | Loại | Điểm | Trạng thái tại `SIM-K10` | Tham chiếu và nhãn |
|---|---|---:|---|---|
| `SIM-EVT-001/v1` | Tăng | 300 | `EFFECTIVE` | `SIM-DOC-I01`, `SIM-ORD-01`, `SIM-PARTY-P` |
| `SIM-EVT-002/v1` | Tăng | 250 | `EFFECTIVE` | `SIM-DOC-I02`, `SIM-ORD-02`, `SIM-PARTY-I` |
| `SIM-EVT-003/v1` | Tăng | 200 | `EFFECTIVE` | `SIM-DOC-I03`, `SIM-ORD-03`, `SIM-PARTY-P` |
| `SIM-EVT-004/v1` | Giảm | 140 | `SUPERSEDED` | `SIM-DOC-R04`, liên quan `SIM-EVT-003`, `SIM-PARTY-P` |
| `SIM-EVT-004/v2` | Giảm | 160 | `EFFECTIVE` | Thay `004/v1`, cùng tham chiếu và nhãn |
| `SIM-EVT-005/v1` | Giảm | 100 | `EFFECTIVE` | `SIM-DOC-R05`, liên quan `SIM-EVT-001`, `SIM-PARTY-P` |
| `SIM-EVT-006/v1` | Tăng | 70 | `VOID` | `SIM-DOC-I06`, không có tác động hiệu lực |
| `SIM-EVT-007/v1` | Giảm | 50 | `PENDING` | `SIM-DOC-R07`, chưa có tác động hiệu lực |
| `SIM-EVT-002/v1` xuất lặp | Tăng | 250 | Dòng trùng hoàn toàn | Giống bản thể 002/v1 ở trên |
| `SIM-EVT-008/v1` | Tăng | 80 | `EFFECTIVE`, thuộc `SIM-BETA` | Ngoài phạm vi `SIM-ALPHA` |

`SIM-PARTY-P` và `SIM-PARTY-I` chỉ là nhãn tượng trưng lần lượt cho phần gắn với người bệnh giả và bên bảo đảm giả. Không có quyền lợi bảo hiểm, khoản nợ hay nghĩa vụ tài chính thật nào được xác nhận từ các nhãn này.

Các mối liên hệ bổ sung:

- `SIM-ORD-01` thuộc `SIM-VIS-01`; sự kiện 005 là phần giảm giả liên quan sự kiện 001, không thay thế sự kiện 001.
- `SIM-ORD-03` thuộc `SIM-VIS-03`; sự kiện 004 có lịch sử điều chỉnh từ 140 lên 160 điểm. Lý do trong bộ đề là sửa dữ liệu điểm của sự kiện, không phải sửa kết quả chuyên môn.
- Các lịch hẹn, hồ sơ và kết quả liên quan chỉ cung cấp ngữ cảnh, không tự đóng góp điểm.

### 7.2. Tập được chọn

Sau khi lọc phạm vi, gộp dòng lặp và giải quyết phiên bản, tập có hiệu lực gồm đúng năm bản thể:

```text
SIM-EVT-001/v1   +300
SIM-EVT-002/v1   +250
SIM-EVT-003/v1   +200
SIM-EVT-004/v2   -160
SIM-EVT-005/v1   -100
```

Các dòng không chọn vẫn có lý do rõ ràng: 004/v1 đã bị thay thế; 006 vô hiệu; 007 đang chờ; dòng 002 xuất lại là trùng; 008 ngoài phạm vi. “Không tính” không đồng nghĩa với xóa khỏi lịch sử.

### 7.3. Kết quả tính

```text
I = 300 + 250 + 200 = 750 điểm
R = 160 + 100       = 260 điểm
E = 1000 + 750 - 260 = 1490 điểm
D = 1490 - 1490      = 0 điểm
```

Kết luận chính xác: **hai tổng khớp cho bộ dữ liệu `SIM-CLASS-01`, phạm vi `SIM-ALPHA`, tại mốc `SIM-K10`, theo quy tắc phiên bản đã nêu**.

Không kết luận rằng hệ thống thật đã đối soát xong. Ngay trong bài tập, vẫn cần kiểm tra tham chiếu và nhãn: hai lỗi ngược chiều có thể triệt tiêu khiến tổng bằng nhau.

### 7.4. Đối chiếu nhãn trách nhiệm riêng với tổng điểm

| Nhãn giả | Tăng | Giảm | Biến động ròng |
|---|---:|---:|---:|
| `SIM-PARTY-P` | 500 | 260 | 240 |
| `SIM-PARTY-I` | 250 | 0 | 250 |
| Tổng biến động | 750 | 260 | 490 |

`240 + 250 = 490`, đúng bằng `I - R`. Điểm mở đầu 1000 là dữ kiện nền chưa phân bổ nhãn trong bài này, nên không được tự gán vào một bên để tạo tổng cuối kỳ theo bên.

Một phiếu bị đổi nhãn từ P sang I vẫn có thể giữ `D = 0`, nhưng làm sai bảng phân bổ. Do đó, kiểm tra tổng điểm và kiểm tra trách nhiệm giả là hai lớp kiểm tra độc lập. Bài đối chiếu này không phải căn cứ xác định phần viện phí hay quyền lợi thật của từng bên.

### 7.5. Bộ đầu ra và các quyết định thiết kế

Sản phẩm hoàn chỉnh của tình huống gồm tập được chọn ở mục 7.2, phép tính ở mục 7.3, bảng nhãn ở mục 7.4, bản ghi kết quả ở mục 9 và bảng giải thích dưới đây. Người đọc phải tái tạo được cùng kết quả từ dữ kiện đầu vào, không cần tự bổ sung một sự kiện nào.

| Dòng không được cộng | Lý do trong bộ đề | Cách giữ dấu vết trong sản phẩm |
|---|---|---|
| `SIM-EVT-004/v1` | Đã được `004/v2` thay thế tại mốc chốt | Ghi cả mã cũ và mã thay thế |
| `SIM-EVT-006/v1` | `VOID` theo hợp đồng bài tập | Giữ dòng với tác động 0 |
| `SIM-EVT-007/v1` | `PENDING` tại `SIM-K10` | Liệt kê riêng là chưa hiệu lực |
| Bản xuất lặp `SIM-EVT-002/v1` | Cùng khóa và toàn bộ nội dung | Ghi là bản lặp của bản thể đã chọn |
| `SIM-EVT-008/v1` | Thuộc `SIM-BETA` | Ghi phạm vi khác, không chuyển vào `SIM-ALPHA` |

Bốn điểm phân tích thiết kế:

1. **Chốt phạm vi trước phép tính:** hai ảnh chụp và tập sự kiện cùng định nghĩa khoảng `(SIM-K00, SIM-K10]`; nhờ vậy không đếm lại điểm đã nằm trong ảnh chụp mở đầu.
2. **Tách định danh sự kiện khỏi định danh phiên bản:** `004/v2` sửa một sự kiện, còn 005 là sự kiện giảm độc lập. Cách tách này tránh cộng lịch sử hai lần hoặc xóa nhầm tác động tăng gốc.
3. **Tách kiểm tra tổng khỏi kiểm tra nhãn:** `total_check`, `reference_check` và `responsibility_check` là ba kết quả riêng. Một tổng khớp không che được việc gắn sai yêu cầu dịch vụ hoặc sai nhãn giả.
4. **Giữ ảnh chụp quan sát độc lập và lý do loại:** không suy `A` từ `E`, không xóa bản thể bị loại. Nhờ đó, sản phẩm phân tích có thể được kiểm tra lại trên đúng phiên bản bộ đề.

### 7.6. Tiêu chí nghiệm thu và nhánh ngoại lệ

Mỗi hàng là một phép thử độc lập, không cộng dồn thay đổi giữa các hàng.

| Mã | Given — Dữ kiện | When — Thao tác phân tích trong lớp | Then — Đầu ra bắt buộc |
|---|---|---|---|
| `SIM-AC-01` | Toàn bộ bộ đề gốc ở mục 7.1 | Chọn bản thể và tính tổng | Đúng năm bản thể ở mục 7.2; `E = 1490`, `D = 0`; có đủ năm lý do không cộng ở mục 7.5 |
| `SIM-AC-02` | Bộ đề gốc có thêm một bản xuất giống hệt `002/v1` | Kiểm tra khóa và nội dung | Vẫn chỉ tính `002/v1` một lần; `E = 1490`; ghi nhận số bản xuất lặp thay vì tạo sự kiện mới |
| `SIM-AC-03` | Có thêm dòng cùng khóa `004/v2` nhưng điểm là 165 thay vì 160 | Kiểm tra tính nhất quán bản thể | Chuyển sang chưa đánh giá được, liệt kê hai dòng xung đột; không phát hành `E`, `D` cuối cùng hoặc kết luận khớp |
| `SIM-AC-04` | Có thêm `004/v3`, giảm 180, `PENDING`, mốc hiệu lực dự kiến `SIM-K11` | Giữ mốc chốt `SIM-K10` | Không thay `004/v2` bằng `v3`; kết quả gốc không đổi, `v3` được nêu riêng là ngoài hiệu lực hiện xét |
| `SIM-AC-05` | Chỉ thay ảnh chụp cuối bằng `A = 1510`, các sự kiện giữ nguyên | Tính chênh lệch | `E = 1490`, `D = +20`; nêu ảnh chụp nhiều hơn kỳ vọng 20 điểm, không suy ra nguyên nhân hay người chịu trách nhiệm |

Ở nhánh xung đột, nếu giảng viên cung cấp phiên bản bộ đề đã làm rõ dữ kiện, người học lập kết quả mới tham chiếu kết quả chưa đánh giá được trước đó. Không tự chọn dòng thuận với ảnh chụp để tạo ra đáp án khớp.

## 8. Các biến thể lỗi để nhận diện, không suy đoán nguyên nhân

Mỗi dòng dưới đây là một biến thể độc lập của bộ dữ liệu ở mục 7. Giữ `A = 1490`; không cộng dồn các lỗi.

| Biến thể | Kỳ vọng tính sai | Chênh lệch `A - E` | Dấu vết nên kiểm tra trong dữ liệu lớp học |
|---|---:|---:|---|
| Dùng 004/v1 thay vì 004/v2 | 1510 | -20 | Chuỗi thay thế và mốc hiệu lực của 004 |
| Cộng cả hai phiên bản giảm của 004 | 1350 | +140 | Một sự kiện có bị đếm lịch sử hai lần không |
| Đếm thêm dòng xuất lặp 002/v1 | 1740 | -250 | Khóa bản thể và nội dung dòng lặp |
| Bỏ sự kiện giảm 005 | 1590 | -100 | Liên kết sự kiện giảm với sự kiện gốc |
| Đảo 004/v2 thành tăng 160 | 1810 | -320 | Quy ước dấu theo `kind` |
| Tự tính sự kiện chờ 007 | 1440 | +50 | Trạng thái tại đúng mốc chốt |

Một số chênh lệch trùng nhau có thể do nhiều tổ hợp lỗi khác nhau. Giá trị -20 trong biến thể đầu là dữ kiện hỗ trợ giả thuyết phiên bản cũ; nó không tự chứng minh giả thuyết đó nếu chưa xem mã 004.

Không sửa ảnh chụp cho bằng tổng, không thêm một sự kiện “bù chênh lệch” vô căn cứ và không sửa lịch sử để che mất sai khác. Trong lớp học, kết quả cần giữ cả dữ kiện gốc và lời giải thích dựa trên mã, phiên bản.

## 9. Luồng phân tích kết quả trong mô hình

```mermaid
flowchart TD
    A[Ảnh chụp và sự kiện giả lập] --> B{Cùng bộ đề, phạm vi, đơn vị và mốc?}
    B -- Không hoặc thiếu --> X[Chưa đủ dữ kiện]
    B -- Có --> C{Khóa bản thể và chuỗi phiên bản nhất quán?}
    C -- Không --> Y[Xung đột cần truy nguyên trong bộ đề]
    C -- Có --> D[Chọn một trạng thái hiệu lực cho mỗi sự kiện]
    D --> E[Tính tổng điểm kỳ vọng và chênh lệch]
    E --> F{Chênh lệch bằng 0?}
    F -- Không --> G[Liệt kê mã và giả thuyết dữ liệu cần kiểm tra]
    F -- Có --> H[Kiểm tra tham chiếu và nhãn phân bổ]
    H --> I[Kết luận có giới hạn theo bộ đề]
```

Đầu ra phân tích nên tách ba trạng thái:

1. **Chưa đánh giá được:** thiếu ảnh chụp, sai phạm vi, thiếu chuỗi phiên bản hoặc bản thể xung đột.
2. **Có chênh lệch tổng:** dữ kiện đủ nhưng `D` khác 0.
3. **Khớp tổng:** `D = 0`; ghi riêng kết quả kiểm tra tham chiếu và nhãn, không gộp chúng thành “mọi thứ đều đúng”.

Một bản ghi kết quả học tập tối thiểu có thể là:

```text
reconciliation_id: SIM-REC-RESULT-01
source_dataset: SIM-CLASS-01
scope: SIM-ALPHA
opening_checkpoint: SIM-K00
closing_checkpoint: SIM-K10
unit: POINT_SIM_NONCONVERTIBLE
opening_points: 1000
increase_points: 750
decrease_points: 260
expected_points: 1490
observed_points: 1490
difference_points: 0
total_check: MATCH
reference_check: CONSISTENT_WITH_GIVEN_DATA
responsibility_check: CONSISTENT_WITH_GIVEN_DATA
selected_versions:
  - SIM-EVT-001/v1
  - SIM-EVT-002/v1
  - SIM-EVT-003/v1
  - SIM-EVT-004/v2
  - SIM-EVT-005/v1
```

Danh sách bị loại và lý do cần đi kèm để tái tạo phép tính. Kết quả thuộc phiên bản dữ liệu đã dùng; khi bộ đề có phiên bản mới, tạo kết quả phân tích mới liên kết với kết quả cũ, không thay lời giải cũ mà mất dấu.

## 10. Các tình huống đặc thù nghiệp vụ y tế trong bộ dữ liệu giả

### Lịch hẹn bị trùng

Hai lịch hẹn giả của cùng hồ sơ không tạo hai sự kiện điểm chỉ vì cùng xuất hiện trong danh sách. Kiểm tra `event_id` và liên kết đến yêu cầu dịch vụ giả. Một vấn đề trùng lịch có thể tồn tại trong khi tổng điểm vẫn khớp.

### Gộp hồ sơ trùng

Khi bộ đề mô tả hai hồ sơ giả được gộp theo quyết định có lưu vết, ánh xạ định danh có thể đổi nhưng mã sự kiện lịch sử vẫn phải truy nguyên được. Không đếm lại sự kiện của hồ sơ cũ thành một sự kiện mới của hồ sơ hợp nhất. Phép đối chiếu điểm không thay thế điều kiện duyệt gộp hồ sơ.

### Hủy yêu cầu đã có sự kiện tăng

Giữ sự kiện tăng gốc và chỉ tính sự kiện giảm riêng nếu nó thực sự hiện diện, có hiệu lực trong bộ đề. Nếu chỉ có trạng thái hủy và bản ghi giảm còn chờ, ghi rõ tình trạng đó; không tự suy ra số điểm đã giảm.

### Điều chỉnh kết quả có lưu vết

`SIM-RES-01/v2` thay `SIM-RES-01/v1` là lịch sử của kết quả giả, không phải lịch sử của `SIM-EVT-*`. Không thay đổi điểm vì nội dung kết quả đổi, trừ khi đề cung cấp một sự kiện điểm có quan hệ và hiệu lực rõ ràng. Bài này không phân tích nội dung chuyên môn của kết quả.

### Quyền dữ liệu và trách nhiệm

Trong lớp học, người học chỉ sử dụng các trường giả đã được cấp trong bộ đề. Quyền xem dữ liệu, quyền sửa dữ kiện nguồn và quyền xác nhận kết quả là các khái niệm tách biệt; nhìn thấy kết quả đối chiếu không đồng nghĩa được thay đổi nguồn. Bài không cung cấp chi tiết truy cập hệ thống thật.

Nhãn trách nhiệm cho biết cách phân loại phần điểm giả theo bên trong ví dụ, không tiết lộ danh tính thật và không tạo quyền truy cập. Tổng điểm khớp cũng không xác nhận quyền lợi bảo hiểm, nghĩa vụ thanh toán hoặc trách nhiệm của bất kỳ cá nhân nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong bài tập |
|---|---|---|
| Lấy tổng mọi dòng xuất làm `I`, `R` | Nhầm dòng dữ liệu với sự kiện; dòng 002 lặp và lịch sử 004 bị đếm lại | Lập khóa ghép, so toàn bộ nội dung, rồi chọn một phiên bản hiệu lực cho từng sự kiện trước khi cộng |
| Cùng khóa `004/v2` có hai giá trị nhưng lấy dòng cuối | Nhầm xung đột với xuất lặp; kết luận thay đổi theo thứ tự dòng | Dừng phát hành tổng, đưa cả hai bản thể vào danh sách xung đột; chỉ tính lại khi bộ đề mới đã làm rõ nguồn |
| Thấy `v3` là tự bỏ `v2` | Dùng tên phiên bản thay cho trạng thái và quan hệ thay thế; bản chờ có thể lấn bản đang hiệu lực | So mốc chốt, trạng thái và chuỗi `supersedes`; bản mới còn chờ không thay bản cũ đang hiệu lực |
| Hủy yêu cầu là xóa luôn sự kiện tăng và trừ thêm sự kiện giảm | Đồng nhất vòng đời yêu cầu với tác động điểm; tính giảm hai lần | Giữ sự kiện tăng, chỉ trừ sự kiện giảm độc lập có hiệu lực; trạng thái hủy đơn lẻ không tạo điểm |
| Tạo `observed_points` bằng `O + I - R` | Hai vế không còn độc lập; mọi lần đối chiếu đều khớp giả tạo | Dùng đúng ảnh chụp cuối do đề cung cấp; nếu thiếu thì ghi chưa đánh giá được, không suy ngược `A` |
| Dùng `D = 0` để xác nhận mọi nhãn và liên kết | Hai lỗi ngược chiều hoặc đổi nhãn có thể không đổi tổng | So từng tham chiếu với dữ kiện gốc và lập bảng biến động theo nhãn riêng; không phân bổ điểm mở đầu khi đề chưa cho |
| Diễn giải `D < 0` thành kết luận về một người hoặc giao dịch thật | Vượt khỏi thông tin mà phép trừ cung cấp | Chỉ nêu ảnh chụp ít hơn kỳ vọng bao nhiêu điểm, kèm mã cần kiểm tra; không suy diễn hành vi hay sửa dữ liệu thật |

## Bài thực hành

Bốn bài dưới đây là **bốn bộ đề độc lập**, chỉ dùng điểm nguyên `POINT_SIM_NONCONVERTIBLE`. Mọi mã đều là mã giả. Trong từng bài, ảnh chụp mở đầu và cuối được cho độc lập; trừ khi đề nêu khác, bản thể là duy nhất, chuỗi phiên bản đủ, tham chiếu nhất quán và các mốc đã sắp theo thứ tự logic. Không mang số liệu từ `SIM-CLASS-01` sang các bài này.

### Bài 1 — Hai sự kiện và một kết luận có giới hạn

Đầu vào: `dataset_id = SIM-EX-01`, phạm vi `SIM-ONE`, khoảng `(SIM-K00, SIM-K04]`; `O = 400`, `A = 510`. Có đúng hai sự kiện, cùng nhãn `SIM-PARTY-P`:

| Bản thể | Loại / điểm | Trạng thái / mốc hiệu lực | Liên hệ |
|---|---|---|---|
| `SIM-EVT-A01/v1` | Tăng 170 | `EFFECTIVE`, `SIM-K01` | `SIM-DOC-A01`, `SIM-ORD-A01` |
| `SIM-EVT-A02/v1` | Giảm 60 | `EFFECTIVE`, `SIM-K03` | `SIM-DOC-A02`, cùng yêu cầu, liên quan A01 |

Đầu ra: liệt kê tập được chọn; tính `I`, `R`, `E`, `D`; ghi một câu kết luận chỉ đúng trong phạm vi bộ đề và một điều chưa thể suy ra từ `D`.

### Bài 2 — Dòng lặp, phiên bản thay thế và trạng thái chờ

Đầu vào: `SIM-EX-02`, phạm vi `SIM-TWO`, khoảng `(SIM-K00, SIM-K05]`; `O = 700`, `A = 900`. Tất cả dòng thuộc cùng phạm vi, đơn vị; nhãn là `SIM-PARTY-P`.

| Bản thể | Loại / điểm | Trạng thái tại `SIM-K05` / dữ kiện |
|---|---|---|
| `SIM-EVT-B01/v1` | Tăng 260 | `EFFECTIVE`, mốc `SIM-K01` |
| `SIM-EVT-B01/v1` xuất lặp | Tăng 260 | Toàn bộ nội dung giống hệt dòng trên |
| `SIM-EVT-B02/v1` | Giảm 40 | `SUPERSEDED`, đã hiệu lực tại `SIM-K02` |
| `SIM-EVT-B02/v2` | Giảm 60 | `EFFECTIVE`, mốc `SIM-K04`, thay B02/v1, liên quan B01 |
| `SIM-EVT-B03/v1` | Tăng 20 | `VOID` theo hợp đồng bài này |
| `SIM-EVT-B04/v1` | Giảm 30 | `PENDING`, chưa có hiệu lực tại mốc chốt |

Đầu ra: bảng chọn/không chọn kèm lý do cho cả sáu dòng, phép tính đầy đủ và biến động ròng theo nhãn. Không tự gán 700 điểm mở đầu cho nhãn P.

### Bài 3 — Cùng khóa nhưng khác nội dung

Đầu vào: `SIM-EX-03`, bản bộ đề `SIM-DATA-V1`, phạm vi `SIM-THREE`, khoảng `(SIM-K00, SIM-K06]`; `O = 250`, `A = 410`. Có hai dòng cùng khóa `SIM-EVT-C01/v1`, cùng trạng thái `EFFECTIVE` tại `SIM-K02`, nhưng một dòng tăng 200 và dòng kia tăng 220. Có thêm `SIM-EVT-C02/v1`, giảm 40, hiệu lực `SIM-K04`, liên quan C01. Các dòng cùng đơn vị, phạm vi và nhãn `SIM-PARTY-P`.

Sau đó giảng viên cung cấp `SIM-DATA-V2`, thay bộ đề trước và lưu liên kết đến hai dòng xung đột: C01/v1 được xác nhận là tăng 200; các dữ kiện còn lại giữ nguyên. Đây là dữ kiện sửa của bộ đề, không phải người học tự chọn theo `A`.

Đầu ra: hai bản kết quả theo hai phiên bản bộ đề. Bản đầu phải nêu trạng thái, dữ kiện xung đột và trường nào chưa có giá trị cuối cùng; bản sau phải tính lại, liên kết bản đầu và giải thích vì sao được tiếp tục.

### Bài 4 — Tổng khớp nhưng bảng nhãn sai

Đầu vào: `SIM-EX-04`, phạm vi `SIM-FOUR`, khoảng `(SIM-K00, SIM-K08]`; `O = 900`, `A = 1070`. Ba sự kiện dưới đây đều `EFFECTIVE`, trong khoảng, bản thể duy nhất; nhãn trong bảng là dữ kiện nguồn chuẩn của bài.

| Bản thể | Loại / điểm | Yêu cầu, lượt và nhãn nguồn |
|---|---|---|
| `SIM-EVT-D01/v1` | Tăng 200 | `SIM-ORD-D01`, `SIM-VIS-D01`, `SIM-PARTY-P` |
| `SIM-EVT-D02/v1` | Tăng 120 | `SIM-ORD-D02`, `SIM-VIS-D02`, `SIM-PARTY-I` |
| `SIM-EVT-D03/v1` | Giảm 150 | `SIM-ORD-D01`, `SIM-VIS-D01`, `SIM-PARTY-P`, liên quan D01 |

Bộ đề có hai lịch hẹn `SIM-APT-D01` và `SIM-APT-D02` đang bị đánh dấu trùng, cùng liên hệ `SIM-ORD-D01`; không có sự kiện điểm nào khác. Hồ sơ `SIM-PAT-D-OLD` đã được ánh xạ sang `SIM-PAT-D-NEW` theo quyết định giả `SIM-MERGE-D01` có lưu vết; các mã sự kiện không đổi. `SIM-ORD-D01` đã hủy, còn kết quả giả `SIM-RES-D01/v2` thay `v1`; đề không cho sự kiện điểm phát sinh từ việc điều chỉnh kết quả.

Bảng nhãn trong một bản xuất kết quả ghi sai: P có tăng 320, giảm 150, ròng 170; I có tăng 0, giảm 0, ròng 0. Bảng này vẫn ghi tổng biến động 170.

Đầu ra: tập bản thể được chọn, `E`, `D`, bảng nhãn đúng, ba kết luận riêng cho tổng/tham chiếu/nhãn của bản xuất đang kiểm tra. Thêm hai tiêu chí Given–When–Then cho việc lịch hẹn trùng không nhân sự kiện và việc đổi phiên bản kết quả không tự đổi điểm. Không tạo thêm sự kiện, không diễn giải nhãn thành quyền lợi thật.

## Câu hỏi tự kiểm tra

1. Vì sao ảnh chụp cuối không được tạo từ chính tổng sự kiện đang đối chiếu?
2. `event_id` và `version_id` khác nhau thế nào? Khi nào hai dòng cùng khóa là dòng lặp, khi nào là xung đột?
3. Một sự kiện có `v2` đang hiệu lực, `v3` còn chờ. Tại sao không chọn bản thể chỉ theo tên phiên bản lớn nhất?
4. `D = -12` cho biết điều gì trong bộ đề và không đủ để kết luận điều gì về con người?
5. Vì sao đổi trạng thái yêu cầu dịch vụ hoặc đổi phiên bản kết quả không tự làm thay đổi tổng điểm?
6. Nếu `D = 0` và tổng biến động theo các nhãn cũng khớp, còn cần kiểm tra nhãn ở từng sự kiện không? Vì sao?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

Tập được chọn là `SIM-EVT-A01/v1`, `SIM-EVT-A02/v1`, vì cả hai đều có hiệu lực trong khoảng. `I = 170`, `R = 60`, `E = 400 + 170 - 60 = 510`, `D = 510 - 510 = 0` điểm. Kết luận: tổng điểm khớp cho `SIM-EX-01`, `SIM-ONE`, tại `SIM-K04` theo dữ kiện đã cho. Không thể từ đó xác nhận mọi tham chiếu trong một hệ thống khác hoặc một nghĩa vụ thật nào.

### Bài 2

| Dòng | Kết quả chọn | Vì sao |
|---|---|---|
| B01/v1 bản thể đầu | Chọn, tăng 260 | Có hiệu lực trong khoảng |
| B01/v1 bản xuất lặp | Không cộng lần nữa | Cùng khóa và toàn bộ nội dung |
| B02/v1 | Không chọn | B02/v2 đã thay thế tại mốc chốt |
| B02/v2 | Chọn, giảm 60 | Phiên bản thay thế có hiệu lực |
| B03/v1 | Không chọn | `VOID`, tác động 0 theo hợp đồng đề |
| B04/v1 | Không chọn | Còn chờ tại `SIM-K05` |

`I = 260`, `R = 60`, `E = 700 + 260 - 60 = 900`, `D = 900 - 900 = 0`. Biến động ròng của nhãn P là `260 - 60 = 200` điểm, bằng `I - R`. Không gọi 900 là tổng điểm cuối của P, vì 700 điểm mở đầu chưa được đề phân nhãn.

### Bài 3

- Kết quả `SIM-EX-03-RESULT-V1`, nguồn `SIM-DATA-V1`: **chưa đánh giá được**, do cùng khóa C01/v1 có 200 và 220 điểm. `expected_points` và `difference_points` chưa có giá trị cuối cùng; không ghi 0 hoặc `MATCH`. Bản kết quả giữ định danh của cả hai dòng xung đột, ảnh chụp và phạm vi gốc, vì thứ tự dòng hoặc sự gần với `A` không giải quyết được xung đột.
- Kết quả `SIM-EX-03-RESULT-V2`, nguồn `SIM-DATA-V2`, tham chiếu kết quả V1: chọn C01/v1 tăng 200 và C02/v1 giảm 40. `I = 200`, `R = 40`, `E = 250 + 200 - 40 = 410`, `D = 410 - 410 = 0`. Được tiếp tục vì phiên bản bộ đề do giảng viên cung cấp đã làm rõ bản thể, không phải vì người học tùy sửa số cho khớp. Bản chưa đánh giá được trước đó vẫn được giữ cùng liên kết đến bản mới.

### Bài 4

Chọn đúng D01/v1, D02/v1, D03/v1; không có bản thể nào bị loại trong ba dòng đầu vào. `I = 320`, `R = 150`, `E = 900 + 320 - 150 = 1070`, `D = 1070 - 1070 = 0` điểm.

| Nhãn nguồn | Tăng | Giảm | Ròng |
|---|---:|---:|---:|
| P | 200 | 150 | 50 |
| I | 120 | 0 | 120 |
| Tổng | 320 | 150 | 170 |

Ba kết luận của bản xuất đang kiểm tra: **tổng khớp**, **tham chiếu nhất quán với dữ kiện đã cho**, **nhãn không khớp**. Cụ thể, 120 điểm tăng của D02 bị gán từ I sang P trong bản xuất; tổng vẫn không đổi. Điểm mở đầu chưa phân nhãn nên không tự chia 900 cho P hoặc I. Gộp hồ sơ chỉ đổi ánh xạ định danh có lưu vết; không tạo một bản sao tác động điểm.

- Given hai lịch hẹn giả cùng liên hệ D01 và chỉ có một D01/v1; When chọn sự kiện trong phạm vi; Then tính D01/v1 đúng một lần, không nhân đôi theo số lịch hẹn.
- Given kết quả `SIM-RES-D01/v2` thay `v1` và không có sự kiện điểm mới; When phân tích lại cùng bộ đề; Then tập D01/D02/D03, `E = 1070` và `D = 0` giữ nguyên, đồng thời lịch sử kết quả vẫn được nêu riêng.

D03 được trừ vì có mặt và hiệu lực, không phải vì người học tự suy từ trạng thái hủy. Các kết luận chỉ nói về dữ liệu và điểm giả của bài tập.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Nếu `A` được tạo bằng công thức của `E`, hai vế phụ thuộc cùng nguồn và luôn khớp theo cách tạo. Ảnh chụp độc lập mới cho phép phát hiện sự không nhất quán giữa trạng thái quan sát và tập sự kiện.
2. `event_id` nhận diện sự kiện logic, `version_id` nhận diện một trạng thái dữ liệu của sự kiện đó. Cùng khóa và nội dung giống hoàn toàn là xuất lặp; cùng khóa nhưng khác nội dung là xung đột, không được tự gộp hoặc chọn một dòng.
3. Tên phiên bản không chứng minh hiệu lực. Khi v3 còn chờ và v2 vẫn hiệu lực tại mốc chốt, v2 là bản thể được xét; cần kiểm tra cả mốc, trạng thái và chuỗi thay thế trước khi đổi lựa chọn.
4. Theo `D = A - E`, ảnh chụp ít hơn kỳ vọng 12 điểm. Phép trừ không xác nhận nguyên nhân, hành vi sai phạm hay trách nhiệm của một người; các giả thuyết cần được kiểm tra bằng dữ kiện mã và phiên bản.
5. Yêu cầu, kết quả và sự kiện điểm có vòng đời riêng. Chỉ sự kiện điểm được đề cung cấp, đúng phạm vi và có hiệu lực mới tác động tổng; đồng nhất các vòng đời sẽ tạo tác động không có căn cứ hoặc tính giảm hai lần.
6. Có. Tổng chung chỉ kiểm tra tính cộng, không kiểm tra việc gán từng sự kiện đúng bên; ngay cả tổng theo nhãn có thể vẫn khớp nếu các lỗi gán nhãn ngược chiều triệt tiêu. Cần so từng nhãn với dữ kiện nguồn của bài.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi ví dụ chỉ dùng mã giả và điểm `POINT_SIM_NONCONVERTIBLE`, không quy đổi sang giao dịch thật.
- [ ] Đối chiếu `dataset_id`, `scope_id`, đơn vị và hai mốc logic của cả hai ảnh chụp với danh sách sự kiện.
- [ ] Xác nhận ảnh chụp cuối là dữ kiện độc lập; nếu thiếu thì để kết quả chưa đánh giá được.
- [ ] So cả khóa ghép lẫn nội dung để tách xuất lặp khỏi xung đột; không phát hành tổng cuối khi xung đột chưa được làm rõ.
- [ ] Chọn đúng một phiên bản hiệu lực cho mỗi sự kiện, kiểm tra chuỗi thay thế và không chọn bản chờ theo tên lớn nhất.
- [ ] Ghi rõ lý do không cộng từng dòng ngoài phạm vi, vô hiệu, chờ, bị thay thế hoặc xuất lặp.
- [ ] Kiểm tra chiều tác động từ `kind`, số điểm không âm và phép tính `E = O + I - R`, `D = A - E` bằng số nguyên chính xác.
- [ ] Tách kết luận tổng, tham chiếu và nhãn; không phân bổ điểm mở đầu khi chưa có dữ kiện phân nhãn.
- [ ] Kiểm tra tình huống lịch hẹn trùng, gộp hồ sơ có lưu vết, hủy yêu cầu và sửa kết quả không tự sinh hoặc nhân sự kiện điểm.
- [ ] Gắn kết quả với đúng phiên bản bộ đề, giữ liên kết đến kết quả trước và không ghi đè lịch sử khi dữ kiện được làm rõ.
- [ ] Kiểm tra đủ đáp án 4 bài thực hành, 6 câu hỏi và các khối đáp án thu gọn đóng/mở đúng.
- [ ] Giới hạn kết luận trong lớp học; không chuyển mô hình thành hướng dẫn tài chính, pháp lý, chuyên môn y tế hoặc truy cập hệ thống thật.

## 11. Tóm tắt

Bài toán không bắt đầu bằng việc cộng mọi dòng phiếu. Nó bắt đầu bằng **phạm vi thống nhất, ảnh chụp độc lập, khóa sự kiện và lịch sử phiên bản nhất quán**.

Với bộ đề đã cho, năm bản thể có hiệu lực tạo biến động ròng 490 điểm, từ 1000 lên 1490 điểm; ảnh chụp cuối cũng là 1490 nên chênh lệch bằng 0. Kết luận vẫn giới hạn trong mô hình giả lập: tổng khớp, liên kết được kiểm tra riêng, nhãn trách nhiệm được kiểm tra riêng và lịch sử không bị ghi đè.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu **định danh phiên bản và nguồn gốc dữ liệu** khi xây dựng bộ đề đối chiếu giả lập. Chúng không quy định công thức điểm, trạng thái riêng của `SIM-EVT-*` hay cách xử lý khoản thu/hoàn thật; bài này không trình bày cách gọi hệ thống hoặc thao tác trên dữ liệu thật.

1. [HL7 FHIR R4 — RESTful API, các mục vread và history](https://hl7.org/fhir/R4/http.html): tra cứu sự khác nhau giữa trạng thái hiện tại, một phiên bản cụ thể và lịch sử thay đổi của tài nguyên, để phân biệt sự kiện với bản thể phiên bản trong sản phẩm mẫu.
2. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tra cứu mô hình lưu nguồn gốc tạo/sửa dữ liệu và tham chiếu đến tài nguyên hoặc phiên bản, phục vụ việc giải thích nguồn và quan hệ thay thế của bản thể giả.
3. [W3C — PROV-DM: The PROV Data Model, mục Derivation và Revision](https://www.w3.org/TR/prov-dm/): tra cứu quan hệ dẫn xuất và bản sửa đổi để mô tả kết quả phân tích mới liên kết với dữ kiện và kết quả cũ mà không mất dấu lịch sử.
