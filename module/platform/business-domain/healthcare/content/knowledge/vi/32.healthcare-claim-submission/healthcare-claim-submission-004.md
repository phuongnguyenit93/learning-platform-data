# Kiểm tra dịch vụ đã thực hiện và không đề nghị trùng phần đã hủy

> **Trọng tâm bài học:** Chọn đúng đơn vị dịch vụ cho bản nháp bằng căn tính lần thực hiện, phạm vi hủy và dấu giữ ở các bản nháp nội bộ còn hiệu lực. **Nguyên tắc cốt lõi:** Đếm khóa duy nhất trên cùng ảnh chụp nguồn đã chốt, không suy từ chỉ định, số bản sao hay phiên bản kết quả; thiếu căn tính hoặc phạm vi thì dừng ở chờ làm rõ.

> **Phạm vi bài học:** Phân tích việc chọn dòng cho **bản nháp đề nghị đối soát nội bộ giả lập** tại cơ sở y tế. Các xác nhận thực hiện, xác nhận hủy và ánh xạ định danh đều là bản sao hành chính giả lập, đã được khâu nguồn kiểm tra trước và được xem như đầu vào bất biến. Bài không kiểm tra chuyên môn, không xác định quyền lợi bảo hiểm, không lập hoặc gửi hồ sơ yêu cầu thanh toán thật, không xử lý tiền và không hướng dẫn pháp lý hay tài chính.

Một dịch vụ xuất hiện trên chỉ định chưa đủ để xuất hiện trong bản nháp đối soát. Hai bản sao của cùng một dòng cũng không tạo thành hai dịch vụ. Điểm khó nằm ở việc nhận diện đúng **lần thực hiện**, tách đúng **phần bị hủy**, rồi so sánh với phần đã có trong bản nháp nội bộ khác.

Bài học dùng dữ liệu hoàn toàn hư cấu để mô tả quyết định này. “Đưa vào bản nháp” chỉ là kết quả của quy tắc mô phỏng, không phải kết luận một bên thực tế có nghĩa vụ thanh toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, lần thực hiện dịch vụ và kết quả trong bài toán chống trùng.
- Chỉ ra đơn vị nào được giữ lại, đơn vị nào bị hủy, đơn vị nào đã nằm trong bản nháp nội bộ trước đó.
- Thiết kế đầu ra giải thích được bằng khóa truy vết và phiên bản nguồn, không chỉ có tổng số lượng.
- Xử lý được bản sao lặp, hủy một phần, thiếu bằng chứng hành chính và thay đổi nguồn sau khi chốt bản nháp.
- Đối chiếu phần phân bổ mô phỏng cho từng bên mà không tự suy ra quyền lợi, nghĩa vụ hay dòng tiền thực tế.

## 1. Đặt đúng ranh giới giữa các đối tượng

| Đối tượng | Vai trò trong tình huống | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh giả lập | Xác định hồ sơ nào liên quan tới bản sao hành chính | Hai mã hồ sơ khác nhau luôn là hai người khác nhau |
| Lịch hẹn | Cho biết một sắp xếp tiếp nhận dự kiến | Có lịch hẹn nghĩa là đã thực hiện dịch vụ |
| Lượt khám | Bối cảnh vận hành gắn các chỉ định và dịch vụ | Mọi dòng trong lượt khám đều phải được chọn |
| Chỉ định | Ghi nhận yêu cầu dịch vụ trong mô hình học tập | Có chỉ định hoặc mã dịch vụ nghĩa là đã hoàn thành |
| Lần thực hiện dịch vụ | Phân biệt các lần thực hiện riêng biệt của cùng loại dịch vụ | Cùng mã danh mục nghĩa là cùng một lần thực hiện |
| Kết quả | Đối tượng có thể có phiên bản và liên kết tới lần thực hiện | Mỗi phiên bản kết quả là một dịch vụ mới |
| Xác nhận thực hiện giả lập | Nhãn đầu vào đã được nguồn kiểm tra trước, chỉ ra đơn vị thực hiện được ghi nhận | Người lập bản nháp phải đọc kết quả để tự xác nhận chuyên môn |
| Xác nhận hủy giả lập | Nhãn đầu vào đã được nguồn kiểm tra trước, chỉ rõ phạm vi đơn vị bị loại khỏi đối soát | Một dòng ghi chú “hủy” đủ thay thế bản ghi hủy có định danh |
| Bản nháp nội bộ | Tập đơn vị được chọn để người được phân quyền xem xét | Đây là hồ sơ đã gửi cho bên ngoài hoặc một khoản tiền phải thu |

Trong bài, bộ chọn chỉ đọc định danh, nhãn trạng thái hành chính, phạm vi đơn vị và phiên bản đã cung cấp. Bộ chọn không đọc nội dung kết quả, thông tin chẩn đoán, chỉ định điều trị hay dữ liệu nhận dạng thật.

### Hai chiều trạng thái phải được giữ riêng

“Đã có xác nhận thực hiện” và “còn được giữ trong bản nháp” là hai chiều khác nhau. Có thể tồn tại một đơn vị đã có nhãn thực hiện nhưng sau đó có nhãn hủy khỏi đối soát. Cũng có thể có đơn vị đã hủy từ trước khi có bất kỳ nhãn thực hiện nào.

Vì vậy, không dùng một cột `hoan_tat = true` để quyết định toàn bộ. Đầu vào phải giữ được cả tập đơn vị đã thực hiện và tập đơn vị bị hủy theo cùng một mốc dữ liệu.

## 2. Xác định đơn vị chống trùng trước khi kiểm tra số lượng

Giả sử mã danh mục `DV-MAU-A` được dùng cho nhiều lần thực hiện. Chỉ dùng mã danh mục làm khóa sẽ khiến hai lần thực hiện hợp lệ bị gộp sai. Ngược lại, dùng mã dòng nhập liệu sẽ khiến bản sao của cùng một lần thực hiện bị chọn hai lần.

Mô hình học tập dùng khóa:

```text
service_instance_id + unit_token
```

- `service_instance_id`: mã lần thực hiện dịch vụ giả lập đã được nguồn định danh.
- `unit_token`: mã đơn vị đối soát nằm trong lần thực hiện đó.
- Một dòng có số lượng ba được biểu diễn bằng ba token riêng, chẳng hạn `U1`, `U2`, `U3`.
- Dòng xuất hiện lại ở một tệp khác vẫn mang cùng khóa đơn vị; vị trí tệp không làm thay đổi căn tính.

Khóa trên là duy nhất **bên trong một bộ dữ liệu**. Khi đối chiếu nhiều bộ, phải mang thêm `dataset_scope`; không lấy cùng chuỗi `MOCK-S01/U1` ở hai bộ độc lập làm một đơn vị. Đây là quy ước mô hình của bài, không phải chuẩn mã hóa cho hệ thống thanh toán thực tế. Nếu nguồn chỉ có tổng số lượng mà không cung cấp cách xác định phần hủy trùng với phần nào, người lập bản nháp không được tự chia token để đoán.

### Đầu vào tối thiểu của một đơn vị

| Nhóm dữ liệu | Ví dụ giả lập | Mục đích |
|---|---|---|
| Phạm vi nguồn | `dataset=MOCK-01` | Ngăn đối chiếu nhầm giữa hai bộ dữ liệu độc lập |
| Hồ sơ và ánh xạ | `MOCK-P7`, `MAP-03` | Dùng ánh xạ hành chính đã được cung cấp, không tự gộp hồ sơ |
| Lượt khám | `MOCK-V21` | Giữ đúng bối cảnh vận hành |
| Chỉ định | `MOCK-O11` | Truy ngược yêu cầu gốc |
| Lần thực hiện, đơn vị | `MOCK-S02/U2` | Chống trùng ở cấp nhỏ nhất đã xác định |
| Nhãn thực hiện | `DONE-02`, phiên bản `3` | Tham chiếu nguồn đã xác nhận trước; không chứa nội dung chuyên môn |
| Nhãn hủy | `CANCEL-01`, phạm vi `U3` | Loại đúng phần bị hủy, không loại toàn dòng khi chỉ hủy một phần |
| Ảnh chụp nguồn | `SNAP-17` | Bảo đảm các quyết định cùng dựa trên một tập phiên bản |
| Phân bổ mô phỏng | `ALLOC-08` | Đối chiếu số điểm do đầu vào cung cấp cho từng bên |
| Dấu giữ chỗ nội bộ | `DRAFT-OLD-02/U1` | Ngăn hai bản nháp cùng giữ một đơn vị |

Một nhãn thực hiện có thể ở dạng mã tham chiếu không đọc được nội dung. Điều quan trọng trong phạm vi bài là nhãn đó có mặt, thuộc đúng đơn vị và nằm trong ảnh chụp đã chốt. Bài không hướng dẫn cách thẩm định tính xác thực hay nội dung chuyên môn của nhãn này.

## 3. Quy tắc chọn dòng cho bản nháp nội bộ

### 3.1. Quy tắc bằng tập hợp

Tại cùng một ảnh chụp nguồn, đặt:

- `C`: tập khóa đơn vị có xác nhận thực hiện hành chính đã được cung cấp.
- `H`: tập khóa đơn vị nằm trong phạm vi xác nhận hủy đã được cung cấp.
- `P`: tập khóa đơn vị đang được giữ trong bản nháp nội bộ còn hiệu lực trước đó.
- `K`: tập đơn vị còn được giữ sau khi loại hủy.
- `N`: tập đơn vị có thể đưa mới vào bản nháp hiện tại theo quy tắc mô phỏng.

```text
K = C \ H
N = K \ P
```

Công thức chỉ áp dụng sau khi phạm vi đơn vị đã rõ và đầu vào không có xung đột. Nó không thay thế bước chặn các dòng thiếu khóa, thiếu phiên bản, không xác định được phạm vi hủy hoặc có dữ liệu không nhất quán.

Số lượng đầu ra bằng số khóa duy nhất trong tập, không phải tổng số dòng đọc từ các bản sao. Nếu một khóa xuất hiện năm lần nhưng có nội dung nguồn giống nhau, nó vẫn chỉ là một đơn vị. Nếu cùng khóa mang hai nội dung mâu thuẫn, phải chuyển sang chờ làm rõ, không tùy ý chọn một nội dung.

### 3.2. Bảng quyết định

| Tình huống tại ảnh chụp đã chốt | Kết quả nội bộ | Lý do cần lưu |
|---|---|---|
| Khóa rõ, có nhãn thực hiện, không thuộc tập hủy, chưa được giữ trước đó | `CHON_MOI` | Đơn vị còn lại và chưa bị chiếm dụng bởi bản nháp khác |
| Có nhãn thực hiện nhưng đơn vị thuộc phạm vi hủy | `LOAI_DA_HUY` | Tham chiếu nhãn hủy và đơn vị bị ảnh hưởng |
| Không có nhãn thực hiện | `KHONG_CO_NHAN_THUC_HIEN` | Không suy từ lịch hẹn, chỉ định hoặc hóa đơn giả lập |
| Đơn vị còn lại nhưng đã có trong bản nháp trước còn hiệu lực | `LOAI_TRUNG_NOI_BO` | Bản nháp và dòng đang giữ đơn vị |
| Hai bản sao giống hệt nhau của cùng khóa | Một quyết định cho một khóa | Lưu danh sách nguồn bản sao nếu cần truy vết |
| Thiếu khóa, thiếu mốc nguồn hoặc phạm vi hủy không rõ | `CHO_LAM_RO` | Ghi trường thiếu, không tự điền |
| Hai bản sao cùng khóa nhưng trạng thái/phiên bản không nhất quán | `CHO_LAM_RO` | Ghi cặp nguồn xung đột, không suy đoán bản đúng |
| Nguồn thay đổi sau khi bản nháp đã được chốt | `CAN_RASOAT_LAI` | Giữ nguyên bản cũ, tạo lần rà soát có phiên bản mới |

Nếu một đơn vị vừa thiếu nhãn thực hiện vừa thuộc phạm vi hủy, có thể giữ hai lý do loại. Số lượng vẫn được đếm một lần theo khóa. Báo cáo cần nêu rõ quy tắc chọn lý do chính để người xem không cộng các nhóm lý do chồng lấn thành tổng dịch vụ.

### 3.3. Quy tắc an toàn dữ liệu

1. Không trộn nhãn thực hiện của ảnh chụp mới với nhãn hủy của ảnh chụp cũ.
2. Không dùng ngày lập bản nháp để tự đoán phiên bản nguồn có hiệu lực.
3. Không tự giải phóng đơn vị khỏi bản nháp trước chỉ vì không nhìn thấy nó trong màn hình hiện tại.
4. Không coi trạng thái “đã ghi nhận thu tiền giả lập” là bằng chứng thực hiện.
5. Không coi việc hoàn tất xử lý tiền là điều kiện để nhận biết phần bị hủy. Đây là hai luồng riêng trong mô hình.
6. Không tự sửa nhãn thực hiện, nhãn hủy hoặc ánh xạ hồ sơ từ màn hình lập bản nháp.

## 4. Luồng xử lý ở cấp nghiệp vụ

```mermaid
flowchart TD
    A[Nhận bản sao hành chính giả lập theo ảnh chụp] --> B{Khóa và phạm vi đơn vị đầy đủ?}
    B -- Không --> X[Chờ làm rõ dữ liệu nguồn]
    B -- Có --> C[Gom bản sao giống nhau theo khóa đơn vị]
    C --> D{Nguồn có mâu thuẫn?}
    D -- Có --> X
    D -- Không --> E{Có nhãn thực hiện đã cung cấp?}
    E -- Không --> F[Không chọn và lưu lý do]
    E -- Có --> G{Đơn vị thuộc phạm vi hủy?}
    G -- Có --> H[Loại phần hủy và lưu tham chiếu]
    G -- Không --> I{Đã được bản nháp khác giữ?}
    I -- Có --> J[Loại trùng nội bộ]
    I -- Không --> K[Chọn mới vào bản nháp]
    K --> L[Đối chiếu số lượng và phân bổ mô phỏng]
    L --> M[Người được phân quyền rà soát bản nháp]
```

Sơ đồ dừng ở rà soát nội bộ. Không có bước gửi ra bên ngoài, quyết định quyền lợi, thu tiền hay hoàn tiền. Khi gặp thiếu dữ liệu, đầu ra là yêu cầu làm rõ trong hệ thống học tập, không phải tự tìm hồ sơ thật để bù vào.

## 5. Sản phẩm mẫu: loại hủy một phần và bản sao lặp

### 5.1. Bối cảnh và giả định

Bộ dữ liệu `MOCK-01` có lượt khám giả lập `MOCK-V21`. Hai lịch hẹn được nhập trùng đã được khâu nguồn cung cấp cùng ánh xạ tới lượt này. Hai mã hồ sơ cũ cũng đã có ánh xạ được phê duyệt sẵn trong bản sao `MAP-03` tới `MOCK-P7`.

Người học chỉ sử dụng ánh xạ đã cho. Không so sánh thông tin cá nhân, không tự gộp hồ sơ và không tạo thêm lượt khám vì nhìn thấy hai lịch hẹn.

Tại `SNAP-17`, bốn lần thực hiện có dữ liệu như sau. Mọi mã dịch vụ đều là ký hiệu trừu tượng, không mô tả hoạt động chuyên môn.

| Lần thực hiện | Token được khai báo | Token có nhãn thực hiện | Token có nhãn hủy | Token đã nằm trong bản nháp cũ còn hiệu lực |
|---|---|---|---|---|
| `MOCK-S01` | `U1` | `U1` | Không có | Không có |
| `MOCK-S02` | `U1, U2, U3` | `U1, U2, U3` | `U3` | `U1` |
| `MOCK-S03` | `U1` | Không có | `U1` | Không có |
| `MOCK-S04` | `U1` | `U1` | Không có | `U1` |

Bản sao của `MOCK-S01/U1` xuất hiện hai lần trong đầu vào, với cùng khóa và cùng phiên bản. Đây là một đơn vị có hai bản sao, không phải hai đơn vị thực hiện.

`MOCK-S03/U1` có một dấu “đã ghi nhận thu tiền giả lập” ở luồng thu ngân mô phỏng. Dấu này không đổi kết quả chọn dòng: không có nhãn thực hiện và đơn vị đã bị hủy. Bài không xử lý giao dịch hay đưa ra chỉ dẫn hoàn tiền.

### 5.2. Diễn giải từng quyết định

| Khóa đơn vị | Kết quả | Giải thích |
|---|---|---|
| `MOCK-S01/U1` | Chọn mới một lần | Có nhãn thực hiện, không hủy, chưa được giữ trước đó; bản sao lặp không cộng thêm |
| `MOCK-S02/U1` | Không chọn mới | Đã thuộc bản nháp nội bộ cũ còn hiệu lực |
| `MOCK-S02/U2` | Chọn mới một lần | Có nhãn thực hiện, không hủy, chưa được giữ trước đó |
| `MOCK-S02/U3` | Loại phần hủy | Phạm vi nhãn hủy chỉ rõ `U3`; không loại nhầm `U1` và `U2` |
| `MOCK-S03/U1` | Không chọn | Vừa thiếu nhãn thực hiện vừa có nhãn hủy; chỉ đếm một đơn vị bị loại |
| `MOCK-S04/U1` | Không chọn mới | Đã thuộc bản nháp nội bộ cũ còn hiệu lực |

Kết quả theo tập hợp:

```text
C có 5 khóa đơn vị duy nhất.
H có 2 khóa đơn vị; trong đó chỉ 1 khóa giao với C.
K = C \ H có 4 khóa đơn vị.
P giao với K có 2 khóa đơn vị.
N = K \ P có 2 khóa đơn vị:
  MOCK-S01/U1
  MOCK-S02/U2
```

Không tính `5 - 2 = 3` cho tập còn lại. Một trong hai đơn vị hủy chưa từng nằm trong tập có nhãn thực hiện. Phép trừ số lượng tổng không xét giao nhau sẽ làm sai kết quả.

### 5.3. Đối chiếu phần phân bổ cho các bên giả lập

Các giá trị sau do dữ liệu đầu vào cung cấp sẵn, tính bằng **điểm mô phỏng**, không phải tiền, mức giá hay quyền lợi bảo hiểm. “Người bệnh” và “bên chi trả” chỉ là hai vai trò hư cấu trong bài. Không dùng bảng để tính nghĩa vụ thật.

| Lần thực hiện | Tổng điểm mỗi token | Người bệnh giả lập | Bên chi trả giả lập |
|---|---:|---:|---:|
| `MOCK-S01` | 120 | 40 | 80 |
| `MOCK-S02` | 100 | 30 | 70 |
| `MOCK-S03` | 180 | 60 | 120 |
| `MOCK-S04` | 200 | 50 | 150 |

Hai token chọn mới cho bản nháp có tổng phân bổ:

```text
Tổng mô phỏng       = 120 + 100 = 220 điểm
Người bệnh giả lập  =  40 +  30 =  70 điểm
Bên chi trả giả lập =  80 +  70 = 150 điểm
Kiểm tra           = 70 + 150 = 220 điểm
```

Hai token đã được giữ trước đó có `300 = 80 + 220` điểm. Hai token bị hủy có `280 = 90 + 190` điểm. Ba nhóm tách biệt trong tình huống này phủ đủ sáu token khai báo:

| Nhóm duy nhất | Số token | Tổng điểm | Người bệnh giả lập | Bên chi trả giả lập |
|---|---:|---:|---:|---:|
| Chọn mới | 2 | 220 | 70 | 150 |
| Đã được giữ trước | 2 | 300 | 80 | 220 |
| Bị hủy | 2 | 280 | 90 | 190 |
| Toàn bộ token khai báo | 6 | 800 | 240 | 560 |

Bảng này chỉ giúp phát hiện chọn sai phạm vi hoặc cộng lặp trong bản sao học tập. Giá trị nhóm “bị hủy” không tự trở thành khoản hoàn tiền; giá trị nhóm “đã được giữ trước” không có nghĩa đã được bên ngoài chấp thuận hay đã thu được.

Nếu một dòng đầu vào ghi tổng `100` nhưng hai phần phân bổ là `30` và `80`, đầu ra phải chờ làm rõ phân bổ của dòng đó. Không tự đổi phần một bên để làm cho tổng khớp.

### 5.4. Đầu ra cần giải thích được

Mỗi đơn vị chọn hoặc loại cần có tối thiểu:

```text
draft_id: MOCK-DRAFT-NEW-01
dataset_scope: MOCK-01
snapshot_id: SNAP-17
unit_key: MOCK-S02/U2
decision: CHON_MOI
decision_reason: CON_LAI_CHUA_DUOC_GIU
completion_marker_ref: DONE-02@3
cancellation_scope_ref: CANCEL-01@1 [chi tac dong U3]
prior_reservation_ref: none
allocation_ref: ALLOC-08@1
rule_version: MOCK-SELECT-01
```

Đây là ví dụ ghi vết mô phỏng, không phải cấu trúc hồ sơ thanh toán thật. Tham chiếu hủy ở đây giúp giải thích tại sao `U2` không bị hủy khi `U3` cùng dòng đã bị hủy. Không cần sao chép nội dung kết quả hoặc thông tin cá nhân vào bản nháp.

### 5.5. Gói đầu ra, điểm thiết kế và nghiệm thu đầu-cuối

Gói bản nháp học tập hoàn chỉnh gồm: tiêu đề `MOCK-DRAFT-NEW-01`, phạm vi `MOCK-01`, ảnh chụp `SNAP-17`, phiên bản quy tắc `MOCK-SELECT-01`; sổ quyết định **sáu khóa** ở mục 5.2; hai dòng chọn mới và bảng đối chiếu `220 = 70 + 150` ở mục 5.3; tham chiếu nguồn và người rà soát giả lập. Bản sao lặp được ghi trong dấu vết nhập nhưng không tạo dòng quyết định thứ bảy. Gói chỉ được đánh dấu đã rà soát nội bộ sau khi người có quyền xác nhận các điều kiện dưới đây, không có trạng thái đã nộp ra ngoài.

Quy ước lý do chính trong sản phẩm này ưu tiên: **hủy → thiếu nhãn thực hiện → đã được giữ → chọn mới**, sau khi đã qua cổng đủ khóa/không xung đột. Vì vậy `MOCK-S03/U1` mang lý do chính `LOAI_DA_HUY` và lý do phụ `KHONG_CO_NHAN_THUC_HIEN`; chỉ đóng góp một đơn vị trong tổng loại.

| Điều kiện đã cho (Given) | Thao tác nội bộ (When) | Kết quả nghiệm thu (Then) |
|---|---|---|
| Bộ `MOCK-01` ở `SNAP-17` đủ khóa và nguồn nhất quán | Lập gói lần đầu | Hai khóa chọn mới là `MOCK-S01/U1`, `MOCK-S02/U2`; tổng `220 = 70 + 150` điểm |
| `MOCK-S01/U1` có hai bản sao y hệt | Đọc hết đầu vào | Sổ quyết định vẫn có sáu khóa, không tăng số lượng hoặc phân bổ |
| `MOCK-S02` chỉ hủy `U3`, bản nháp cũ giữ `U1` | Phân loại ba token | Chỉ `U2` được chọn mới; `U3` không làm mất `U2` |
| `MOCK-S03/U1` vừa hủy vừa thiếu nhãn thực hiện | Tổng hợp lý do | Một đơn vị bị loại với hai lý do có thứ tự, không cộng thành hai dịch vụ |
| Nguồn đổi sau khi gói đã chốt hoặc xuất hiện xung đột giữ đơn vị | Rà soát/giữ đơn vị | Không ghi đè gói đã chốt; tạo lần rà soát mới hoặc báo xung đột kèm chủ giữ hiện tại |
| Người lập bản nháp thử sửa nhãn nguồn | Kiểm tra quyền | Từ chối thao tác, không đổi nguồn; lưu dấu vết yêu cầu và kết quả từ chối |

Bốn điểm phân tích thiết kế:

1. **Chọn ở cấp token thay vì cấp chỉ định:** giữ được `MOCK-S02/U2` trong khi loại đúng `U3`; tổng theo dòng không thể giải thích hủy một phần này.
2. **Đóng băng ảnh chụp và phiên bản:** người rà soát có thể tái lập quyết định cũ, thay vì nhận một phép ghép trạng thái từ nhiều thời điểm. Thay đổi nguồn mở lần rà soát riêng.
3. **Tách nhãn nguồn khỏi quyền giữ bản nháp:** có nhãn thực hiện không đồng nghĩa còn chỗ trong bản nháp mới; quyền giữ phải được xác nhận lại khi lưu, không chỉ khi mở màn hình.
4. **Tách phân bổ khỏi chọn dòng và luồng tiền:** `70 + 150` chỉ giải thích phần điểm của hai token chọn mới; không biến phần hủy thành khoản hoàn hay quyết định nghĩa vụ của bên nào.

Nhánh biên: nếu thay `CANCEL-01@1` bằng nhãn chỉ nói “hủy một token” mà không có phạm vi, gói không còn đủ căn cứ để chốt phần `MOCK-S02`. Ghi `CHO_LAM_RO` cùng trường thiếu; không tự giữ kết quả `U2` chỉ vì tổng số nhìn vẫn khớp.

## 6. Các nhánh ngoại lệ dễ làm sai bản nháp

### 6.1. Hủy một phần nhưng nguồn chỉ cho số lượng

Đầu vào nói “thực hiện ba, hủy một”, trong khi một đơn vị đã có trong bản nháp trước. Nếu không biết đơn vị hủy là đơn vị nào, không thể xác định chính xác phần còn lại so với phần đã được giữ.

Kết quả đúng là `CHO_LAM_RO`. Yêu cầu nguồn cung cấp phạm vi hủy theo đơn vị hoặc một ánh xạ được xác nhận trước. Không chọn tùy tiện hai đơn vị và không mặc định hủy đơn vị cuối.

### 6.2. Nhãn hủy tới sau khi chốt bản nháp

Bản nháp `D1` đã được chốt tại `SNAP-17`, nhưng ảnh chụp `SNAP-18` có thêm hủy đối với một đơn vị trong `D1`.

- Giữ `D1` làm bằng chứng của lần chọn trước.
- Gắn bản nháp với trạng thái cần rà soát lại theo quy trình nội bộ mô phỏng.
- Tạo phiên bản rà soát mới, chỉ rõ đơn vị và nguồn làm thay đổi quyết định.
- Không xóa dấu vết cũ; không tạo thêm một dòng dương để “bù” cho phần bị hủy.
- Không coi hủy là tự động giải phóng quyền giữ đơn vị ở bản nháp cũ. Việc thay thế hoặc giải phóng cần có bản ghi trạng thái nội bộ rõ ràng.

Nhánh này không hướng dẫn điều chỉnh hồ sơ đã nộp thật hay thực hiện bút toán. Mọi kết quả đều dừng ở phiên bản bản nháp học tập.

### 6.3. Hai người cùng lập bản nháp từ một ảnh chụp

Nếu cả hai đều thấy `MOCK-S01/U1` chưa được giữ, hai bản nháp có thể cùng chọn nó. Chỉ kiểm tra trên màn hình trước khi lưu sẽ bỏ lọt tình huống này.

Yêu cầu nghiệp vụ cần diễn đạt được: **tại thời điểm giữ đơn vị cho bản nháp còn hiệu lực, mỗi khóa chỉ có tối đa một chủ sở hữu nội bộ**. Nếu có xung đột, bản nháp sau không được tự cộng phần đó; phải nhận kết quả xung đột kèm mã bản nháp đang giữ. Người học không cần thiết kế giao dịch tiền để xử lý vấn đề này.

### 6.4. Kết quả được điều chỉnh phiên bản

`MOCK-RESULT-01@1` được thay bằng `MOCK-RESULT-01@2`, nhưng nguồn vẫn liên kết cả hai với `MOCK-S01/U1`. Việc tăng phiên bản kết quả không tạo thêm token dịch vụ.

Bộ chọn chỉ ghi nhận tham chiếu phiên bản nếu đầu vào hành chính có yêu cầu. Nó không đọc kết quả để quyết định có cần thực hiện lại hay không. Nếu nguồn thực sự tạo một lần thực hiện mới, đầu vào phải cung cấp định danh và nhãn thực hiện riêng; người lập bản nháp không tự suy ra từ nội dung kết quả.

### 6.5. Hồ sơ trùng và lịch hẹn trùng

Ánh xạ hồ sơ đã được phê duyệt trước có thể giúp hai bản sao cùng trỏ về một bối cảnh. Tuy nhiên:

- Hai lịch hẹn trùng không tự tạo hai lần thực hiện.
- Hai hồ sơ được ánh xạ về cùng một người không làm mọi dịch vụ của họ trở thành trùng nhau.
- Hai mã lần thực hiện khác nhau không được tự gộp chỉ vì trùng mã danh mục hoặc cùng thời điểm hiển thị.
- Nếu ánh xạ chưa rõ, giữ ở nhóm chờ làm rõ. Người lập bản nháp không tự gộp hồ sơ để làm cho số lượng khớp.

## 7. Quyền truy cập và trách nhiệm đối với bản nháp

| Vai trò mô phỏng | Được làm trong bài | Giới hạn |
|---|---|---|
| Người quản lý bản sao nguồn | Cung cấp ảnh chụp và tham chiếu phiên bản đã được kiểm tra trước | Không dùng bài để kiểm tra chuyên môn hoặc xử lý dữ liệu thật |
| Người lập bản nháp | Xem khóa giả lập, nhãn trạng thái và phân bổ cần thiết; lập danh sách chọn/loại | Không sửa nguồn, không tự xác nhận thực hiện/hủy |
| Người rà soát nội bộ | Xem giải thích từng dòng, chấp nhận hoặc trả lại bản nháp học tập | Không quyết định quyền lợi hay phê duyệt thanh toán thật |
| Người đối chiếu phân bổ | So khớp số điểm từng bên với phiên bản phân bổ đã cho | Không tự chuyển phần chênh sang người bệnh hoặc bên chi trả |
| Người xem nhật ký | Đọc phiên bản, người thao tác và lý do thay đổi | Không thay đổi lịch sử đã chốt |

Nhật ký cần ghi được ai chọn, ai rà soát, dựa trên ảnh chụp nào và vì sao phiên bản sau khác phiên bản trước. Chỉ giữ các trường cần thiết cho mục tiêu này. Màn hình học tập không cần tên, số điện thoại, địa chỉ hay nội dung kết quả của người thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy toàn bộ dòng chỉ định làm đầu vào đã hoàn thành | Chọn cả phần chưa có nhãn thực hiện | Chỉ xét đơn vị có nhãn thực hiện được nguồn cung cấp trước |
| Trừ số lượng hủy khỏi tổng số lượng mà không xác định giao nhau | Loại thừa hoặc giữ sai phần | Dùng phạm vi đơn vị; thiếu phạm vi thì chờ làm rõ |
| Xóa toàn dòng khi có một token bị hủy | Mất phần còn lại | Ghi rõ tập token hủy và tập token còn lại |
| Chống trùng bằng mã danh mục | Gộp nhầm các lần thực hiện riêng biệt | Chống trùng theo căn tính lần thực hiện và đơn vị |
| Chống trùng bằng mã dòng tệp | Cộng hai lần cùng đơn vị | Dùng khóa nghiệp vụ đã cho, giữ mã tệp như dấu vết nguồn |
| Chỉ đối chiếu trong bản nháp hiện tại | Lặp với bản nháp khác đang giữ cùng đơn vị | Kiểm tra quyền giữ đơn vị trên phạm vi bản nháp nội bộ còn hiệu lực |
| Tăng số lượng theo số phiên bản kết quả | Tạo thêm dịch vụ không có căn cứ hành chính | Giữ quan hệ nhiều phiên bản kết quả về cùng một lần thực hiện |
| Cho rằng đã ghi nhận thu tiền thì không được loại hủy | Giữ lại phần không còn trong phạm vi đối soát | Tách luồng chọn dịch vụ khỏi luồng tiền mô phỏng |
| Tự điều chỉnh phân bổ để tổng đúng | Che mất dữ liệu nguồn sai | Chờ làm rõ, giữ nguyên phiên bản phân bổ và lý do chặn |

## Bài thực hành

Bốn bài dùng **bốn bộ dữ liệu độc lập**; không cộng chéo khóa, số lượng hoặc điểm. Các nhãn thực hiện/hủy và ánh xạ đã được cung cấp sẵn, không yêu cầu đọc kết quả chuyên môn hay xác minh hồ sơ thật.

### Bài 1 — Chọn đúng phạm vi và phân bổ

Một bộ dữ liệu giả lập khác có `MOCK-T01` gồm ba token `A`, `B`, `C`. Cả ba đều có nhãn thực hiện đã được cung cấp. Nhãn hủy chỉ rõ token `B`. Bản nháp nội bộ trước còn hiệu lực đang giữ token `A`. Đầu vào chứa hai bản sao giống nhau của token `C`.

Mỗi token có 90 điểm phân bổ mô phỏng, trong đó người bệnh giả lập 20 điểm và bên chi trả giả lập 70 điểm. Không có token hoặc thông tin nào khác.

Đầu ra cần nộp:

1. Liệt kê tập còn lại sau hủy và tập chọn mới.
2. Tính số token và phần phân bổ của bản nháp mới.
3. Nêu lý do không chọn từng token còn lại.
4. Nếu nhãn hủy bị thay bằng “hủy một token” nhưng không chỉ rõ token nào, người lập bản nháp có còn được giữ nguyên kết quả không?
5. Nếu ảnh chụp tiếp theo điều chỉnh phiên bản kết quả liên quan đến token `C` nhưng không tạo định danh lần thực hiện mới, có được cộng thêm một token không?

### Bài 2 — Chặn hủy không rõ phạm vi

Bộ `MOCK-B`, ảnh chụp `SNAP-B1`, có lần thực hiện `MOCK-B01` gồm `X, Y, Z`; cả ba có nhãn thực hiện. Bản nháp `D-B0` còn hiệu lực giữ `X`. Nhãn hủy `CANCEL-B@1` chỉ ghi “hủy một token trong ba token”, không cung cấp token hoặc ánh xạ phạm vi. Mỗi token có 100 điểm: 25 điểm người bệnh giả lập, 75 điểm bên chi trả giả lập. Không có dữ kiện khác.

Đầu ra: lập ghi nhận chờ làm rõ cho phạm vi bị ảnh hưởng, nêu tối thiểu ba trường/tham chiếu cần nguồn bổ sung và giải thích vì sao không thể kết luận có một hay hai token chọn mới. Không tự chỉ định token hủy hoặc công bố tổng điểm bản nháp đã chốt.

### Bài 3 — Xung đột giữ đơn vị và thay đổi sau chốt

Bộ `MOCK-C`, `SNAP-C1`, có duy nhất `MOCK-C01/Q`: có nhãn thực hiện, không hủy, 160 điểm = 60 điểm người bệnh giả lập + 100 điểm bên chi trả giả lập. Hai người mở bản nháp `D-CA` và `D-CB` khi đơn vị chưa có chủ giữ. Tại thời điểm lưu, hệ thống học tập xác nhận `D-CA` giữ thành công trước và đã chốt; `D-CB` nhận xung đột. Sau đó nguồn cung cấp `SNAP-C2`: phiên bản kết quả tăng từ `R-C@1` lên `R-C@2` nhưng vẫn cùng đơn vị, đồng thời nhãn hủy `CANCEL-C@1` chỉ rõ `Q`. Không có bản ghi giải phóng quyền giữ.

Đầu ra: mô tả quyết định cho `D-CB`, tổng điểm được chọn mới của nó, và một bản ghi rà soát `D-CA` chứa ảnh chụp cũ/mới, thay đổi, trạng thái và giới hạn hành động. Giải thích có được tạo token mới hoặc tự giải phóng `Q` hay không.

### Bài 4 — Thiết kế gói đầu ra và kiểm tra quyền

Bộ `MOCK-D` tại `SNAP-D1` có các token hành chính sau, không có xung đột hay thiếu phiên bản:

| Khóa trong bộ | Nhãn thực hiện | Nhãn hủy | Chủ giữ cũ còn hiệu lực | Tổng điểm | Người bệnh giả lập | Bên chi trả giả lập |
|---|---|---|---|---:|---:|---:|
| `MOCK-D01/A` | Có | Không | Không | 60 | 10 | 50 |
| `MOCK-D02/A` | Có | Chính token này | Không | 80 | 30 | 50 |
| `MOCK-D03/A` | Không | Không | Không | 100 | 40 | 60 |
| `MOCK-D04/A` | Có | Không | `D-DOLD` | 120 | 50 | 70 |

Đầu vào lặp thêm một bản sao giống hệt `MOCK-D01/A`. Người dùng `ACT-D1` chỉ có vai trò lập bản nháp như mục 7, nhưng thử sửa nhãn hủy của `MOCK-D02/A`.

Đầu ra: (a) sổ bốn quyết định có lý do và tổng phân bổ phần chọn mới; (b) bộ trường ghi vết tối thiểu cho gói `D-DNEW`; (c) ba tiêu chí Given–When–Then kiểm tra bản sao lặp, từ chối sửa nguồn và tái lập quyết định từ ảnh chụp. Không thiết kế hồ sơ nộp ra ngoài.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

- Sau hủy còn `A`, `C`. Sau khi loại phần đã được giữ trước, chọn mới `C` đúng một lần.
- Bản nháp mới có một token, 90 điểm, gồm 20 điểm người bệnh giả lập và 70 điểm bên chi trả giả lập, vì chỉ token `C` thuộc tập chọn mới.
- `A` không chọn mới vì đã được giữ trước; `B` bị loại do hủy. Hai bản sao của `C` không nhân đôi số lượng do cùng khóa/phiên bản.
- Khi phạm vi hủy không rõ, phải chuyển sang chờ làm rõ; không được mặc định kết quả cũ vẫn đúng vì có thể hủy vào phần đã được giữ hoặc phần chưa được giữ.
- Phiên bản kết quả không tạo thêm đơn vị. Không đọc nội dung kết quả để tự quyết định có thêm dịch vụ; căn tính lần thực hiện và token vẫn như cũ.

**Bài 2.** Ghi nhận `dataset_scope=MOCK-B`, `snapshot_id=SNAP-B1`, `service_instance_id=MOCK-B01`, `decision=CHO_LAM_RO`, `reason=PHAM_VI_HUY_KHONG_RO`, tham chiếu `CANCEL-B@1` và `D-B0`. Cần nguồn bổ sung ít nhất: tập token hủy cụ thể, định danh/phiên bản bản ghi phạm vi hủy, ảnh chụp chốt gắn bản ghi ấy với ba token; giữ cả tham chiếu chủ giữ `X` để đối chiếu. Nếu hủy `X`, tập chọn mới sẽ là `Y,Z`; nếu hủy `Y` hoặc `Z`, chỉ còn một token chọn mới. Hai khả năng khác nhau chứng minh không thể suy ra kết quả từ tổng “hủy một”; không chốt số lượng/điểm trước khi rõ phạm vi.

**Bài 3.** `D-CB` không được chọn mới `Q`, tổng chọn mới bằng 0 điểm (0 + 0), vì `D-CA` đã được xác nhận giữ trước tại thời điểm lưu. Phản hồi phải kèm `MOCK-C01/Q`, chủ giữ `D-CA` và kết quả xung đột, không chỉ báo “lưu lỗi”. Bản ghi rà soát `D-CA` có thể ghi: `from=SNAP-C1`, `to=SNAP-C2`, `unit=MOCK-C01/Q`, `new_cancel=CANCEL-C@1`, `result_ref_change=R-C@1->R-C@2`, `status=CAN_RASOAT_LAI`, `previous_draft=D-CA`. Giữ bản chốt cũ cùng 160 điểm làm lịch sử, đánh dấu cần rà soát chứ không tiếp tục coi là kết quả hiện hành đã được xác nhận. Không có token mới vì kết quả chỉ tăng phiên bản; không tự giải phóng quyền giữ khi chưa có bản ghi trạng thái. Mọi bước dừng ở rà soát nội bộ, không tạo khoản thu/hoàn.

**Bài 4.** Sổ quyết định:

| Khóa | Quyết định | Lý do |
|---|---|---|
| `MOCK-D01/A` | `CHON_MOI` một lần | Đủ nhãn, không hủy, chưa được giữ; bản sao lặp cùng khóa |
| `MOCK-D02/A` | `LOAI_DA_HUY` | Phạm vi hủy chỉ đúng token này |
| `MOCK-D03/A` | `KHONG_CO_NHAN_THUC_HIEN` | Không suy nhãn thực hiện từ dữ liệu khác |
| `MOCK-D04/A` | `LOAI_TRUNG_NOI_BO` | `D-DOLD` còn giữ token |

Chọn mới 1 token, `60 = 10 + 50` điểm; không cộng phân bổ ba token còn lại. Bộ trường tối thiểu: `draft_id=D-DNEW`, `dataset_scope=MOCK-D`, `snapshot_id=SNAP-D1`, khóa từng đơn vị, quyết định/lý do, tham chiếu nhãn thực hiện/hủy hoặc trạng thái không có, chủ giữ cũ, phiên bản phân bổ và quy tắc, người lập `ACT-D1`, người rà soát được phân quyền, dấu vết thao tác. Chỉ điền tham chiếu có trong nguồn, không bịa mã còn thiếu.

Ba tiêu chí kiểm tra: **Given** hai bản sao y hệt `MOCK-D01/A`, **When** lập sổ, **Then** có đúng một quyết định cho khóa này; **Given** `ACT-D1` không có quyền sửa nguồn, **When** thử đổi nhãn hủy, **Then** bị từ chối, nguồn không đổi và nhật ký ghi người/đối tượng/thao tác/kết quả; **Given** gói giữ `SNAP-D1` và phiên bản quy tắc, **When** người rà soát có quyền tái lập, **Then** thu đúng bốn quyết định và `60=10+50`, không đọc dữ liệu thật. Ba điều kiện này kiểm chứng riêng tính không nhân bản, phân quyền và khả năng giải thích.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lịch hẹn trùng hoặc hai mã hồ sơ đã có ánh xạ không đủ để kết luận hai dịch vụ là trùng nhau?
2. Trong công thức `K = C \ H`, khi nào phép tính số lượng `|C| - |H|` cho kết quả sai?
3. Tại sao tăng phiên bản kết quả không tự tạo thêm đơn vị cho bản nháp?
4. “Đọc lại cùng đầu vào cho cùng kết quả” có bảo đảm hai người không giữ trùng một token hay không?
5. Vì sao nhãn đã ghi nhận thu tiền giả lập và tổng điểm nhóm bị hủy không được dùng để suy ra khoản phải thu hoặc phải hoàn?
6. Nhật ký ai đã xem/sửa bản nháp và thông tin bản nháp được tạo từ nguồn nào khác nhau ở điểm gì? Cần sao chép nội dung kết quả hay dữ liệu nhận dạng thật để ghi hai loại thông tin này không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Lịch hẹn và hồ sơ chỉ tạo bối cảnh; căn tính dịch vụ là lần thực hiện và token trong đúng bộ dữ liệu. Hai lịch hẹn có thể trỏ cùng lượt, còn hai lần thực hiện khác nhau vẫn có thể liên quan cùng hồ sơ; chỉ dùng ánh xạ được cung cấp trước.
2. Sai khi `H` không phải tập con của `C`, vì chỉ phần giao `C ∩ H` mới bị trừ khỏi `C`. Số đúng là `|C| - |C ∩ H|`; ví dụ 5 khóa có nhãn và 2 khóa hủy nhưng chỉ giao 1 thì còn 4, không phải 3.
3. Phiên bản ghi lịch sử của kết quả chứ không thay căn tính đơn vị. Chỉ đầu vào có định danh lần thực hiện/token riêng và nhãn hành chính phù hợp mới được xét như đơn vị khác; người lập bản nháp không đánh giá nội dung chuyên môn.
4. Không. Tái lập đầu vào chỉ bảo đảm tính nhất quán của phép chọn; hai màn hình có thể cùng dựa vào tình trạng chưa được giữ. Cần xác nhận một chủ giữ duy nhất tại thời điểm lưu và trả xung đột có tham chiếu cho bản nháp sau.
5. Chọn dòng, phân bổ điểm và luồng tiền là các đối tượng riêng. Điểm là dữ kiện mô phỏng; nhãn hủy không tạo giao dịch hoàn, nhãn thu cũng không chứng minh thực hiện, quyền lợi hay nghĩa vụ thật.
6. Nhật ký thao tác cho biết tác nhân, đối tượng, thao tác và kết quả truy cập/thay đổi; nguồn gốc phiên bản giải thích ảnh chụp, nhãn và quy tắc sinh ra quyết định. Cả hai có thể dùng mã hư cấu cùng tham chiếu phiên bản tối thiểu, không cần sao chép nội dung kết quả hoặc định danh thật.

</details>

## Checklist nghiệm thu

Một bản nháp đạt yêu cầu của bài khi chứng minh được các điểm sau:

- [ ] Đóng băng ảnh chụp và tham chiếu phiên bản cho mọi nhãn, phân bổ và ánh xạ; không chốt phần có khóa hoặc phạm vi hủy chưa rõ.
- [ ] Kiểm tra hai bản nháp cùng giữ một token: chỉ một bản nháp thành công, bản sau nhận xung đột và chủ giữ hiện tại.
- [ ] Mỗi token chọn mới có khóa duy nhất, nhãn thực hiện được cung cấp trước và không nằm trong phạm vi hủy tại cùng ảnh chụp.
- [ ] Không token chọn mới nào đang được giữ trong bản nháp nội bộ trước còn hiệu lực.
- [ ] Mọi token bị loại hoặc chờ làm rõ đều có lý do và tham chiếu nguồn.
- [ ] Bản sao lặp không làm tăng số lượng; bản sao mâu thuẫn không bị âm thầm bỏ qua.
- [ ] Hủy một phần chỉ tác động đúng phạm vi đã được nguồn chỉ rõ.
- [ ] Tổng phân bổ điểm theo từng bên khớp với các token thực sự được chọn, không trộn số điểm của phần hủy hay phần đã được giữ trước.
- [ ] Thay đổi sau chốt tạo phiên bản rà soát có lưu vết, không viết đè lịch sử.
- [ ] Quyền xem và sửa giới hạn ở dữ liệu hành chính giả lập cần thiết.
- [ ] Không đầu ra nào bị mô tả như hồ sơ đã nộp, quyết định quyền lợi, nghĩa vụ thanh toán, khoản thu hoặc khoản hoàn tiền thực tế.

Trọng tâm cần nhớ là **giữ đúng căn tính từng đơn vị, trừ đúng phạm vi hủy và chống trùng trên toàn bộ bản nháp nội bộ còn hiệu lực**. Khi căn tính hoặc phạm vi chưa rõ, đầu ra hữu ích nhất là một lý do chờ làm rõ có truy vết, không phải một tổng số nhìn có vẻ hợp lý.

## Tài liệu tham khảo

Các nguồn HL7 dưới đây được dùng để tra cứu ranh giới đối tượng, tham chiếu và lưu vết. Quy tắc token, công thức chọn và các mã quyết định trong bài là **mô hình học tập riêng**, không phải quy tắc bắt buộc của FHIR hoặc hướng dẫn lập/nộp hồ sơ thực tế. Bài cố định tham chiếu FHIR R4 để tránh trộn phiên bản.

1. [HL7 FHIR R4 — Claim: Scope and Usage, Boundaries and Relationships](https://hl7.org/fhir/R4/claim.html): Tra cứu ranh giới yêu cầu và phản hồi xét duyệt; giúp phân biệt bản nháp nội bộ của bài với yêu cầu chính thức hoặc kết quả đã chấp thuận.
2. [HL7 FHIR R4 — Claim: Detailed Descriptions](https://hl7.org/fhir/R4/claim-definitions.html): Tra cứu căn tính nghiệp vụ, trạng thái và cấu trúc dòng; không đồng nhất trạng thái tài nguyên với nhãn thực hiện/hủy của từng token trong mô hình.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu cách liên kết nguồn, tác nhân và hoạt động tạo/sửa một phiên bản; dùng để phân tích khả năng tái lập quyết định từ ảnh chụp nguồn.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu ghi nhận sự kiện truy cập/thao tác và kết quả; đối chiếu với yêu cầu lưu vết, giới hạn quyền sửa nguồn và bảo toàn nhật ký của bản nháp.
