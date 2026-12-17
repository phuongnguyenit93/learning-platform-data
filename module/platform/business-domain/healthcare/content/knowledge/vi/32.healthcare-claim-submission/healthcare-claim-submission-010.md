# Điều chỉnh đề nghị khi có trả thuốc hoặc sửa viện phí sau ngày gửi

> **Trọng tâm bài học:** Đặc tả bản điều chỉnh sau mốc chụp trong hàng đợi nội bộ của lớp học, theo mô hình thay thế cộng dồn và đối chiếu từng nhóm điểm. **Nguyên tắc cốt lõi:** Giữ bản gốc bất biến, chỉ một phiên bản điều chỉnh có hiệu lực và không biến thay đổi ở hồ sơ, lịch hẹn hay kết quả thành hiệu ứng điểm khi chưa có sự kiện quản trị giả lập được xác nhận.

## Mục tiêu học tập

1. Tách bản gốc, sự kiện quản trị và bản điều chỉnh thành ba đối tượng có định danh riêng.
2. Tính đúng tổng và ba phần phân bổ sau hai sự kiện đến sau mốc chụp.
3. Chỉ ra bản điều chỉnh bị thay thế và tái hiện tập sự kiện của từng phiên bản.
4. Đặc tả chống xử lý lặp, kiểm tra phiên bản nền và quyền truy cập cho hàng đợi lớp học.
5. Viết tiêu chí chấp nhận cho nhánh thành công và nhánh bị chặn mà không cần dữ liệu thật hoặc nội dung chuyên môn y tế.

> **Phạm vi học tập:** Bài học thiết kế quy tắc điều chỉnh một bản đề nghị trong **bộ mô phỏng quản trị nội bộ**. Toàn bộ mã, ngày, điểm và vai trò đều giả lập. Vế thứ nhất của tiêu đề chỉ được biểu diễn bằng **mã điều chỉnh lịch sử đã được phê duyệt, coi như một định danh opaque**: tiếp nhận mã mà không mở, giải mã hay đọc nội dung bên trong. Bài không mô tả nghiệp vụ vật lý tương ứng. Không dùng nội dung này để lập hoặc nộp hồ sơ thật, xử lý tiền thật, quyết định quyền lợi thật, hay đưa ra hướng dẫn chuyên môn y tế hoặc pháp lý.

## 1. Vấn đề cần phân tích

Một bản đề nghị đã được ghi nhận ở mốc `D_MOCK_0` là ảnh chụp của dữ liệu tại lúc đó. Sang `D_MOCK_1`, bộ mô phỏng có thể nhận một sự kiện quản trị đã được phê duyệt làm thay đổi tổng điểm hoặc cách phân bổ điểm. Nếu sửa thẳng bản cũ, người kiểm tra không còn tái hiện được nội dung đã tồn tại ở `D_MOCK_0`. Nếu tạo thêm một bản điều chỉnh mà không chỉ rõ nó thay thế bản nào, bộ mô phỏng có thể áp dụng cùng một thay đổi nhiều lần.

Bài toán không phải là sửa một con số cho khớp. BA cần xác định:

- Bản chụp nào là gốc và bất biến?
- Một thay đổi được nhận diện duy nhất bằng cách nào?
- Bản điều chỉnh là chênh lệch cộng dồn so với gốc, hay chênh lệch nối tiếp so với lần gần nhất?
- Khi hai thay đổi đến không cùng thứ tự với lúc chúng được tạo, phiên bản nào được phép có hiệu lực?
- Vai trò nào được xem, chuẩn bị, duyệt và xem lại dấu vết?
- Tổng điểm và phần mỗi nhóm chịu trách nhiệm có còn cân bằng không?

## 2. Ranh giới đối tượng trong luồng y tế giả lập

Không dùng một mã duy nhất để đại diện cho toàn bộ quá trình. Các đối tượng dưới đây có ý nghĩa riêng, ngay cả khi một bản đề nghị tham chiếu nhiều đối tượng cùng lúc.

| Đối tượng giả lập | Vai trò trong bài | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `P-M-01` | Định danh chủ thể giả lập của ngữ cảnh | Không phải lịch hẹn, lượt khám hay bản đề nghị |
| Lịch hẹn `A-M-01` | Ghi nhận một lịch hẹn trong bộ dữ liệu | Hai lịch trùng không tự tạo ra hai phần điểm được tính |
| Lượt khám `V-M-01` | Gom ngữ cảnh vận hành của một lượt | Không thay thế hồ sơ chủ thể hoặc từng chỉ định |
| Chỉ định dịch vụ `O-M-01` | Tham chiếu một đối tượng nghiệp vụ trong mô hình | Không đồng nghĩa với kết quả hay một dòng điểm |
| Kết quả `R-M-01`, phiên bản `r1`, `r2` | Cho phép theo dõi quan hệ phiên bản kết quả | Không đọc nội dung; đổi phiên bản không tự sinh thay đổi điểm |
| Bản đề nghị `S-M-01` | Ảnh chụp tập hợp điểm quản trị tại một mốc | Không phải bản ghi sống luôn phản ánh dữ liệu mới nhất |
| Mã lịch sử `HADJ-M-71` | Tham chiếu opaque tới điều chỉnh lịch sử đã được phê duyệt | Không mở nội dung, không suy ra cấu phần nghiệp vụ từ mã |
| Sự kiện quản trị `E-M-01` | Mang hiệu ứng điểm giả lập do bộ dữ liệu bài học cấp sẵn | Không phải chứng từ, bằng chứng hoặc chỉ dẫn xử lý thực tế |
| Bản điều chỉnh `J-M-01/v1` | Đề xuất một ảnh chụp hiệu chỉnh gắn với bản gốc | Không được ghi đè bản gốc |

Các mã không có thông tin cá nhân. Quan hệ phiên bản chỉ mô tả nguồn gốc dữ liệu quản trị, không chứa nội dung kết quả.

### 2.1. Hợp đồng cho mã lịch sử opaque

Nguồn cung cấp cho bài học đã xác nhận `HADJ-M-71` là mã lịch sử được phê duyệt. Bộ mô phỏng chỉ được:

- Nhận đúng chuỗi định danh và chuyển tiếp nó như một tham chiếu.
- Dùng so khớp nguyên chuỗi để liên kết hoặc chống lặp.
- Ghi nhận mã trong dấu vết được kiểm soát quyền xem.

Không có thao tác tra cứu hay mở nội dung nguồn trong bài này. Không tách các đoạn của mã để suy ra ý nghĩa. Không yêu cầu đính kèm nội dung nguồn. Nếu bộ dữ liệu không xác nhận một mã được phép dùng, trạng thái là `SOURCE_NOT_CONFIRMED_MOCK` và bài kiểm chứng dừng ở đó.

**Hiệu ứng điểm là dữ kiện giả lập độc lập được cấp sẵn**, không tính từ nội dung của mã opaque. Ví dụ `E-M-01` có vectơ điểm `(-40, -60, -20)` vì đề bài quy định như vậy, không phải vì người học được phép mở hoặc diễn giải `HADJ-M-71`.

## 3. Thời điểm chụp và ngày có thay đổi không phải một thứ

Để tái hiện được một lần điều chỉnh, mỗi đối tượng cần đủ mốc quản trị:

| Trường mô phỏng | Ý nghĩa |
|---|---|
| `snapshotRef` | Bản chụp gốc cần bảo toàn |
| `snapshotVersion` | Phiên bản bất biến của bản chụp |
| `captureBoundary` | Ranh giới dữ liệu đã nằm trong bản chụp |
| `eventRef` | Định danh ổn định của sự kiện quản trị |
| `eventVersion` | Phiên bản sự kiện đã được bộ dữ liệu xác nhận |
| `observedSequence` | Thứ tự bộ mô phỏng ghi nhận sự kiện |
| `adjustmentVersion` | Phiên bản bản điều chỉnh đang được xét |
| `expectedActiveVersion` | Phiên bản đang có hiệu lực mà người thao tác dựa vào |
| `decisionRef` | Tham chiếu quyết định của vai trò duyệt trong mô phỏng |

Một sự kiện nhận sau `D_MOCK_0` không có nghĩa là nó chắc chắn chưa nằm trong bản gốc. Nó có thể là thông báo lặp về một sự kiện đã được chụp. Ngược lại, một thay đổi cùng nhãn ngày `D_MOCK_0` vẫn có thể nằm sau ranh giới chụp.

Vì vậy, không chỉ so ngày. Cần so tập sự kiện đã bao gồm, phiên bản và ranh giới chụp. `D_MOCK_0`, `D_MOCK_1` là nhãn thời gian của bài tập, không phải lịch, hạn nộp hoặc quy tắc của bất kỳ tổ chức bên ngoài nào.

## 4. Chọn một ngữ nghĩa điều chỉnh và giữ nhất quán

Có hai mô hình thường có thể được định nghĩa trong một hệ thống giả lập:

- **Nối tiếp:** Mỗi bản mới chứa chênh lệch so với bản đang có hiệu lực ngay trước nó.
- **Thay thế cộng dồn:** Mỗi phiên bản điều chỉnh chứa toàn bộ chênh lệch được chấp nhận so với cùng một bản gốc; phiên bản mới thay thế phiên bản điều chỉnh cũ.

**Bài này chỉ sử dụng mô hình thay thế cộng dồn.** Không được lấy một con số từ mô hình này áp dụng theo mô hình kia.

### 4.1. Các bất biến

1. Bản gốc `S-M-01/v1` không bị sửa hoặc xóa sau khi đã chụp.
2. Mọi phiên bản của `J-M-01` đều tham chiếu cùng `S-M-01/v1`.
3. Tại một thời điểm, tối đa một phiên bản `J-M-01` có hiệu lực trong khung mô phỏng này.
4. Tổng hiệu dụng bằng tổng gốc cộng chênh lệch của **một phiên bản điều chỉnh đang hiệu lực**, không cộng tất cả các phiên bản lịch sử.
5. Mỗi sự kiện được chấp nhận xuất hiện tối đa một lần trong tập sự kiện của phiên bản mới nhất.
6. Một bản nháp hoặc bản bị từ chối không làm thay đổi tổng hiệu dụng.
7. Không dùng `max(0, giá_trị)` hay thao tác làm tròn ngầm để che lỗi cân bằng. Nếu dữ liệu phá vỡ điều kiện đã định nghĩa, chuyển sang trạng thái bị chặn để xem lại bộ dữ liệu.

Với tổng gốc `T0`, tập sự kiện hợp lệ `E` và chênh lệch `Δe`:

```text
T_candidate = T0 + tổng(Δe với e thuộc E)
T_effective = T0 + Δ_active
```

Nếu chưa có bản điều chỉnh nào hiệu lực, `Δ_active = 0`. Khi bản mới còn chờ duyệt, `T_candidate` có thể khác `T_effective`. Giao diện phải gọi tên rõ hai giá trị này.

### 4.2. Cân bằng theo nhóm trách nhiệm giả lập

Bài dùng **điểm quản trị**, ký hiệu `điểm M`, không phải tiền, đơn giá, tỷ lệ được hưởng, khoản phải thu hoặc khoản phải trả. Ba nhóm chỉ là nhãn học tập:

- `NB_M`: nhóm đại diện phần trách nhiệm của chủ thể giả lập.
- `BH_M`: nhóm đại diện bên bảo đảm giả lập.
- `CS_M`: nhóm đại diện cơ sở giả lập.

Không dùng các nhãn này để suy ra nghĩa vụ thực tế. Điều bài kiểm tra là tính nhất quán của phép phân bổ:

```text
T = NB_M + BH_M + CS_M
ΔT = ΔNB_M + ΔBH_M + ΔCS_M
```

Một thay đổi có thể giữ nguyên `T` nhưng chuyển điểm giữa các nhóm. Ví dụ vectơ `(0, +20, -20)` có `ΔT = 0`; nó vẫn là một thay đổi cần được quản lý phiên bản và quyền duyệt. Không được coi tổng không đổi là không có gì thay đổi.

## 5. Vòng đời cục bộ của bản điều chỉnh

Các trạng thái sau chỉ tồn tại trong bộ mô phỏng. `RECORDED_MOCK` không biểu thị một bên ngoài đã nhận, chấp thuận hay thanh toán bất cứ thứ gì.

```mermaid
flowchart TD
    A["Nhận sự kiện quản trị giả lập"] --> B{"Nguồn và định danh hợp lệ?"}
    B -- Không --> X["Bị chặn; không đổi tổng hiệu dụng"]
    B -- Có --> C{"Đã bao gồm sự kiện này?"}
    C -- "Cùng phiên bản, cùng fixture" --> N["Trả kết quả cũ; không cộng lại"]
    C -- "Cùng phiên bản, khác fixture" --> X
    C -- "Phiên bản mới" --> V{"Quan hệ thay thế được fixture xác nhận?"}
    V -- Không --> X
    V -- Có --> D["Tạo DRAFT_MOCK từ bản gốc và tập sự kiện"]
    C -- Chưa --> D
    D --> E{"Cân bằng và phiên bản nền còn đúng?"}
    E -- Không --> X
    E -- Có --> F["READY_FOR_REVIEW_MOCK"]
    F --> G{"Vai trò độc lập duyệt?"}
    G -- "Từ chối" --> H["REJECTED_MOCK; giữ bản hiệu lực cũ"]
    G -- "Chấp nhận" --> I["ACCEPTED_MOCK"]
    I --> J{"Nền còn đúng tại điểm chuyển?"}
    J -- Không --> X
    J -- Có --> L["Ghi nhận chuyển phiên bản nguyên tử"]
    L --> K["RECORDED_MOCK; bản cũ thành SUPERSEDED_MOCK"]
```

### 5.1. Điều kiện chuyển có hiệu lực

Bộ mô phỏng chỉ chuyển con trỏ bản hiệu lực khi cùng lúc thỏa mãn:

- Bản mới có danh sách sự kiện xác định, không trùng khóa nghiệp vụ.
- Tất cả hiệu ứng điểm đến từ fixture quản trị đã được chấp nhận cho ca học tập.
- Kiểm tra tổng và ba nhóm đều đạt.
- `expectedActiveVersion` vẫn bằng bản hiện tại.
- Vai trò duyệt có quyền ở đúng phạm vi giả lập và khác vai trò lập bản trong ca này.
- Việc ghi bản mới, đổi con trỏ hiệu lực, đánh dấu bản cũ bị thay thế và lưu quyết định được thực hiện như một lần chuyển trạng thái không chia cắt.

Nếu lần ghi bị gián đoạn, không được để hai bản cùng hiệu lực. Bài kiểm chứng phải cho ra một trong hai kết quả: toàn bộ lần chuyển thành công, hoặc giữ nguyên trạng thái trước lần chuyển.

### 5.2. Sửa bản nháp khác với sửa bản đã hiệu lực

- Bản nháp chưa được ghi nhận có thể được thay bằng một phiên bản nháp mới, nhưng vẫn cần nhận diện rõ bản người duyệt đã xem.
- Khi nội dung thay đổi sau khi đã duyệt, quyết định duyệt cũ không được tự động áp cho nội dung mới.
- Bản đã hiệu lực được giữ nguyên; thay đổi tiếp theo tạo phiên bản điều chỉnh mới.
- Không đặt lại trạng thái một bản đã bị thay thế thành hiệu lực bằng cách sửa cờ thủ công. Nếu ca học tập yêu cầu khôi phục một giá trị trước đó, tạo phiên bản mới với tập sự kiện được xác nhận và dấu vết quyết định mới.

## 6. Sản phẩm mẫu: hai thay đổi đến sau bản gốc

### 6.1. Dữ kiện độc lập của ca M

Không cần mở hồ sơ hoặc nội dung mã lịch sử để giải ca này.

- Hồ sơ giả lập: `P-M-01`; lịch hẹn: `A-M-01`; lượt: `V-M-01`.
- Đối tượng chỉ định được tham chiếu: `O-M-01`.
- Bản gốc: `S-M-01/v1`, được chụp tại ranh giới `CUT-M-05`, nhãn ngày `D_MOCK_0`.
- Bản gốc chưa bao gồm `E-M-01` hoặc `E-M-02`.
- Tất cả điểm là số nguyên; không có phép quy đổi hoặc làm tròn.
- Phạm vi ca chỉ có một chuỗi điều chỉnh `J-M-01`.

| Thành phần | Tổng điểm M | `NB_M` | `BH_M` | `CS_M` |
|---|---:|---:|---:|---:|
| Bản gốc `S-M-01/v1` | 1.000 | 400 | 500 | 100 |
| Hiệu ứng giả lập `E-M-01/v1` | -120 | -40 | -60 | -20 |
| Hiệu ứng giả lập `E-M-02/v1` | +30 | +10 | +20 | 0 |

`E-M-01/v1` mang tham chiếu opaque đã được phê duyệt `HADJ-M-71`. Chỉ tiếp nhận mã. Vectơ `(-40, -60, -20)` là dữ kiện giả lập của bảng, độc lập với nội dung của nguồn lịch sử và không được giải thích bằng nội dung đó.

`E-M-02/v1` là một sự kiện sửa phân bổ quản trị giả lập, mang mã `ADM-M-22`. Nó không phải quyết định về giá, chi phí hoặc quyền lợi thực tế.

### 6.2. Lần điều chỉnh đầu

Tại `D_MOCK_1`, bộ mô phỏng nhận `E-M-01/v1` và tạo `J-M-01/v1` với tập sự kiện `{E-M-01/v1}`.

```text
Chênh lệch cộng dồn của J-M-01/v1:
  ΔT    = -120
  ΔNB_M =  -40
  ΔBH_M =  -60
  ΔCS_M =  -20

Ảnh chụp hiệu chỉnh ứng viên:
  T    = 1.000 - 120 = 880
  NB_M =   400 -  40 = 360
  BH_M =   500 -  60 = 440
  CS_M =   100 -  20 =  80

Đối chiếu: 360 + 440 + 80 = 880
```

Trong lúc `J-M-01/v1` đang chờ duyệt, tổng hiệu dụng vẫn là `1.000`. Sau khi lần chuyển trạng thái được ghi nhận thành công trong bộ mô phỏng, tổng hiệu dụng mới là `880`.

### 6.3. Lần điều chỉnh tiếp theo

Tại `D_MOCK_2`, bộ mô phỏng nhận `E-M-02/v1`. Bản mới `J-M-01/v2` có tập sự kiện `{E-M-01/v1, E-M-02/v1}`, vẫn lấy `S-M-01/v1` làm gốc.

```text
Chênh lệch cộng dồn của J-M-01/v2:
  ΔT    = -120 + 30 = -90
  ΔNB_M =  -40 + 10 = -30
  ΔBH_M =  -60 + 20 = -40
  ΔCS_M =  -20 +  0 = -20

Ảnh chụp hiệu chỉnh ứng viên:
  T    = 1.000 - 90 = 910
  NB_M =   400 - 30 = 370
  BH_M =   500 - 40 = 460
  CS_M =   100 - 20 =  80

Đối chiếu: 370 + 460 + 80 = 910
```

| Mốc quan sát | Bản đang hiệu lực | Tổng hiệu dụng | Tổng ứng viên |
|---|---|---:|---:|
| Trước điều chỉnh | Chưa có; chỉ bản gốc | 1.000 | Chưa có |
| `v1` đang chờ duyệt | Chưa có; chỉ bản gốc | 1.000 | 880 |
| `v1` đã ghi nhận | `J-M-01/v1` | 880 | Không có bản chờ |
| `v2` đang chờ duyệt | `J-M-01/v1` | 880 | 910 |
| `v2` đã ghi nhận | `J-M-01/v2` | 910 | Không có bản chờ |

`J-M-01/v1` vẫn có thể được tái hiện, nhưng mang trạng thái `SUPERSEDED_MOCK` sau khi `v2` hiệu lực. Không cộng `-120` của `v1` với `-90` của `v2`: phép tính sai đó tạo ra `790`. Hai số này là hai ảnh chụp chênh lệch cộng dồn, không phải hai tác động độc lập.

### 6.4. Thiết kế chấp nhận và nhánh ngoại lệ

| Điểm quyết định | Tiêu chí chấp nhận trong ca M | Nếu không đạt |
|---|---|---|
| Tái hiện bản gốc | `S-M-01/v1` vẫn có tổng 1.000 và ba nhóm 400/500/100 | Chặn lần điều chỉnh, không dựng lại gốc từ dữ liệu đang thay đổi |
| Tập sự kiện | `v2` chứa chính xác hai sự kiện đã nêu, mỗi sự kiện một lần | Chặn nếu thiếu, trùng hoặc có phiên bản mâu thuẫn |
| Bảo toàn mô hình | `v2` có chênh lệch cộng dồn -90 so với cùng gốc | Không áp dụng nếu bản được gắn nhãn nối tiếp |
| Phân bổ | 370 + 460 + 80 = 910 | Không tự dồn phần lệch sang một nhóm |
| Kiểm tra nền | Khi chuyển `v2`, bản hiệu lực đang là `v1` như dự kiến | Trả `STALE_BASE_MOCK`, dựng ứng viên mới từ trạng thái hiện hành |
| Duyệt nội dung | Quyết định duyệt gắn đúng mã và dấu nhận diện nội dung của `v2` | Nội dung đổi thì phải duyệt phiên bản mới |
| Ghi nhận nguyên tử | Hoặc `v1` hiệu lực, hoặc `v2` hiệu lực, không đồng thời cả hai | Giữ trạng thái trước và ghi lỗi mô phỏng |

### 6.5. Vì sao chọn các điểm thiết kế này?

1. **Neo vào cùng bản gốc:** Tập sự kiện của từng phiên bản giải thích đầy đủ chênh lệch so với mốc chụp. Nhờ vậy, người kiểm tra tái hiện được cả 880 lẫn 910 mà không lấy dữ liệu hiện tại để đoán lịch sử. Đây là ứng dụng quan hệ nguồn gốc dữ liệu trong [W3C PROV-DM](https://www.w3.org/TR/prov-dm/), không phải một quy tắc hồ sơ gửi ngoài.
2. **Tách ứng viên khỏi hiệu lực:** Người lập có thể thấy ứng viên 910 trong lúc bản hiệu lực vẫn 880. Quyết định duyệt gắn đúng phiên bản và dấu nhận diện nội dung, nên bản nháp thay đổi không thừa hưởng quyết định cũ.
3. **So phiên bản ngay khi chuyển:** Hai người cùng đọc một nền không có nghĩa cả hai được ghi nhận. Kiểm tra nền ở điểm chuyển ngăn ứng viên cũ ghi đè trạng thái mới; [RFC 9110, mục 13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html) là nguồn tham khảo về tiền điều kiện chống ghi đè, không phải yêu cầu dùng giao thức mạng trong bài học.
4. **Duyệt độc lập và xem tối thiểu:** Người lập không tự duyệt; người xem một nhóm không được nhận dữ liệu cho phép tính ngược nhóm khác. Các nhóm kiểm soát truy cập và dấu vết của [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) là tài liệu đối chiếu cho cách phân quyền quản trị này.

### 6.6. Phiếu đầu ra và tiêu chí nghiệm thu ca M

Sau hai lần chuyển thành công, phiếu quản trị nội bộ được hoàn tất như sau. Phiếu chỉ là sản phẩm bài học, không phải biểu mẫu, cấu trúc nộp hoặc thông báo cho tổ chức bên ngoài.

| Nội dung phiếu | Giá trị sau cùng trong hàng đợi lớp học |
|---|---|
| Bản gốc được giữ nguyên | `S-M-01/v1`, ranh giới `CUT-M-05`, tổng 1.000; nhóm 400/500/100 |
| Bản điều chỉnh hiệu lực | `J-M-01/v2`, `RECORDED_MOCK`, mô hình thay thế cộng dồn |
| Tập sự kiện đã dùng | Chính xác `E-M-01/v1` và `E-M-02/v1`; không lặp |
| Tham chiếu lịch sử được phép giữ | `HADJ-M-71`, chỉ là mã opaque đã được phê duyệt |
| Chênh lệch cộng dồn | Tổng -90; nhóm -30/-40/-20 |
| Tổng và phân bổ hiệu dụng | 910; `NB_M = 370`, `BH_M = 460`, `CS_M = 80` |
| Phiên bản bị thay thế | `J-M-01/v1`, `SUPERSEDED_MOCK`; vẫn tái hiện được tổng 880 |
| Dấu vết quyết định giả lập | Người lập `MAKER-M`; người duyệt độc lập `REVIEWER-M`; `DEC-M-01` gắn `v1`, `DEC-M-02` gắn `v2`; mỗi quyết định gắn dấu nhận diện nội dung tương ứng |
| Trạng thái hàng đợi | Không còn ứng viên chờ; không có hành động gửi ra ngoài |

| Given: điều kiện đầu | When: sự kiện kiểm chứng | Then: đầu ra phải quan sát được |
|---|---|---|
| Gốc 1.000, chưa có điều chỉnh hiệu lực, nguồn của `E-M-01/v1` đã được fixture xác nhận | Lập rồi duyệt độc lập đúng `J-M-01/v1`, ghi nhận thành công | Chỉ `v1` hiệu lực; tổng 880; gốc không đổi |
| `v1` hiệu lực, tập sự kiện của ứng viên `v2` chứa đúng hai sự kiện ca M và nền vẫn là `v1` | Duyệt đúng nội dung `v2` rồi chuyển nguyên tử | Chỉ `v2` hiệu lực; tổng 910; `v1` bị thay thế nhưng còn lịch sử |
| `v2` đã hiệu lực | Nhận lại `E-M-01/v1` cùng fixture dưới một mã yêu cầu mới | Trả liên kết kết quả cũ; tổng vẫn 910; không thêm hiệu ứng |
| Một ứng viên dự kiến nền `v1`, nhưng `v2` đã hiệu lực | Cố ghi nhận ứng viên dựa trên nền cũ | `STALE_BASE_MOCK`; giữ `v2` và ghi dấu vết thất bại |
| Fixture chưa xác nhận quyền dùng một mã lịch sử mới | Nhận sự kiện mang mã đó | `SOURCE_NOT_CONFIRMED_MOCK`; dừng nhánh này, không mở mã, không đổi điểm |

## 7. Dữ liệu trao đổi tối thiểu trong bài kiểm chứng

Ví dụ dưới đây là cấu trúc minh họa, không phải mẫu nộp hồ sơ hoặc hợp đồng tích hợp với dịch vụ bên ngoài. Không có địa chỉ mạng và không được dùng với dữ liệu thật.

```json
{
  "simulationOnly": true,
  "scenarioRef": "CASE-M",
  "snapshotRef": "S-M-01/v1",
  "eventRef": "E-M-01",
  "eventVersion": 1,
  "approvedHistoricalAdjustmentRef": "HADJ-M-71",
  "mockFixtureRef": "FX-M-01",
  "administrativePointsDelta": {
    "NB_M": -40,
    "BH_M": -60,
    "CS_M": -20
  },
  "observedSequence": 6
}
```

`mockFixtureRef` chỉ trỏ đến dữ kiện điểm giả lập của bài. Nó không mở đường truy xuất nội dung mã lịch sử. Chỉ danh tính sự kiện và hiệu ứng điểm đã được fixture xác nhận mới tham gia tính toán.

Bản điều chỉnh cần lưu ít nhất:

- Mã bản gốc cùng phiên bản và ranh giới chụp.
- Ngữ nghĩa cố định `REPLACEMENT_CUMULATIVE_MOCK`.
- Danh sách cặp `eventRef/eventVersion` được bao gồm.
- Chênh lệch cộng dồn và ảnh chụp tổng, phân bổ sau điều chỉnh.
- `expectedActiveVersion` và bản thực tế đã bị thay thế, nếu có.
- Dấu nhận diện nội dung được duyệt, vai trò lập, vai trò duyệt, tham chiếu quyết định.
- Trạng thái và chuỗi sự kiện chuyển trạng thái có thứ tự.

Không coi một mã chống lặp tùy ý ở tầng giao diện là đủ. Cùng một sự kiện có thể được nhập lại với mã yêu cầu mới. Phải kiểm tra cả khóa yêu cầu lẫn cặp định danh sự kiện trong tập dữ liệu của bản gốc.

## 8. Chống lặp, mâu thuẫn và đến sai thứ tự

### 8.1. Ba trường hợp khác nhau

| Tình huống | Phản hồi của bộ mô phỏng | Tác động điểm |
|---|---|---|
| Cùng `eventRef`, cùng phiên bản, cùng nội dung fixture | Trả kết quả đã có và dấu vết xử lý trước đó | Không cộng lại |
| Cùng `eventRef`, cùng phiên bản, khác nội dung fixture | `EVENT_CONFLICT_MOCK`; không đoán nội dung nào đúng | Không đổi |
| Cùng `eventRef`, phiên bản mới nhưng chưa có quan hệ thay thế được xác nhận | `VERSION_UNCONFIRMED_MOCK` | Không đổi |

Nếu một phiên bản sự kiện mới được fixture xác nhận là thay thế phiên bản cũ, tập sự kiện mới dùng **phiên bản mới thay cho phiên bản cũ**, không cộng cả hai. Bản điều chỉnh đã hiệu lực vẫn giữ tập cũ để tái hiện lịch sử; chỉ bản điều chỉnh kế tiếp mới dùng tập đã thay thế.

### 8.2. Hai người tạo ứng viên đồng thời

Giả sử hai người lập cùng đọc `J-M-01/v1` là bản hiệu lực. Người thứ nhất ghi nhận `v2` trước. Người thứ hai không được ghi đè kết quả đó bằng ứng viên vốn dựa trên `v1`.

Điều kiện chuyển phải so `expectedActiveVersion` với bản hiện tại. Khi không bằng nhau:

1. Giữ bản đang hiệu lực và bản nháp thất bại để xem lại.
2. Nạp trạng thái quản trị hiện hành của ca giả lập, không mở nội dung nguồn opaque.
3. Tạo một ứng viên có định danh phiên bản mới với tập sự kiện được xác nhận.
4. Kiểm tra cân bằng và duyệt lại nội dung mới.

Không bỏ qua kiểm tra nền chỉ vì hai ứng viên tình cờ cho cùng tổng. Chúng có thể khác phân bổ, tập sự kiện hoặc phạm vi quyền.

### 8.3. Tín hiệu ghi nhận đến muộn

Nếu bộ mô phỏng đã ghi nhận `v2`, một tín hiệu lặp liên quan `v1` không được làm `v1` sống lại. Cần đối chiếu mã bản, phiên bản và mã lần chuyển. Thứ tự nhận tín hiệu không thay thế thứ tự hiệu lực đã được ghi nhận.

## 9. Các liên kết nghiệp vụ cần giữ, không tự động biến thành điểm

Các tình huống dưới đây chỉ kiểm tra quan hệ dữ liệu giả lập. Không cộng các ca độc lập vào ca M.

| Tình huống liên quan | Quy tắc phân tích trong bài |
|---|---|
| Hai lịch hẹn bị đánh dấu trùng | Đánh dấu trùng lịch không đủ để thêm hoặc bớt điểm; phải có sự kiện quản trị riêng đã được fixture xác nhận |
| Hai hồ sơ chủ thể được xác nhận trùng | Không gộp tự động; cần quyết định của vai trò người duyệt và liên kết nguồn gốc. Bản gốc giữ định danh từng được chụp; chế độ xem hiện tại có thể hiển thị quan hệ định danh mới |
| Tín hiệu hủy một dịch vụ có cờ lịch sử giả lập `DA_THU_MOCK` sau mốc chụp | Không suy ra từ tín hiệu đó rằng một hiệu ứng điểm đã hoàn tất. Bài chỉ tiêu thụ sự kiện quản trị độc lập đã được xác nhận, không thực hiện bất kỳ quy trình tài chính nào |
| Kết quả tham chiếu đổi từ `r1` sang `r2` | Giữ liên kết `r2` thay thế `r1`; không đọc nội dung. Không tự sinh chênh lệch điểm từ việc sửa phiên bản kết quả |
| Mã lịch sử opaque xuất hiện lại | So khớp định danh và sự kiện liên kết để phát hiện xử lý lặp; không mở nguồn để quyết định |
| Phân bổ thay đổi nhưng tổng không đổi | Vẫn tạo phiên bản và kiểm tra quyền duyệt; không bỏ qua vì chỉ nhìn tổng |

Điểm chung là **sự kiện của một đối tượng không tự động có nghĩa là mọi đối tượng liên quan đã chuyển trạng thái**. Một lịch bị đánh dấu trùng không đồng nghĩa một lượt đã bị loại bỏ. Một bản kết quả mới không đồng nghĩa bản đề nghị cũ được phép sửa. Một bản điều chỉnh đã được lập không đồng nghĩa nó đã có hiệu lực.

## 10. Quyền truy cập và dấu vết

Quyền cần được kiểm tra tại thao tác và tại dữ liệu, không chỉ bằng việc ẩn nút trên giao diện.

| Vai trò giả lập | Được phép | Không được phép |
|---|---|---|
| Người lập | Xem bản chụp quản trị trong phạm vi được cấp; lập ứng viên và xem lỗi cân bằng | Tự duyệt ứng viên của mình hoặc mở nguồn opaque |
| Người duyệt | Xem đúng phiên bản ứng viên, tổng và phân bổ cần thiết để quyết định trong ca học tập | Sửa ngầm nội dung rồi dùng lại quyết định cũ |
| Người xem nhóm `NB_M` | Xem phần nhóm và trạng thái được cấp quyền | Suy ra hoặc truy cập phần nhóm khác nếu chưa được cấp quyền |
| Người xem nhóm `BH_M` | Xem phần nhóm và tham chiếu quản trị được cấp | Truy cập toàn bộ chuỗi ngoài phạm vi được phân quyền |
| Người kiểm tra | Tái hiện các phiên bản được cấp quyền, quyết định và thứ tự hiệu lực | Thay đổi bản gốc, thay đổi dấu vết hoặc mở nội dung nguồn opaque |

Mã định danh không tự là quyền truy cập. Một liên kết được sao chép từ người khác không cho phép xem bản gốc hoặc các nhóm ngoài phạm vi. Nếu chỉ được xem một nhóm thì không cung cấp tổng kèm tất cả phần còn lại khiến người đó tính ngược được dữ liệu bị hạn chế.

Dấu vết cần trả lời được: ai hoặc vai trò nào đã làm gì, trên bản nào, dựa vào phiên bản nào, quyết định nào cho phép chuyển, trước và sau là trạng thái gì. Chỉ ghi các tham chiếu quản trị tối thiểu; không ghi nội dung nguồn opaque hay nội dung kết quả.

Dấu nhận diện nội dung hoặc mã lần chuyển giúp đối chiếu một phiên bản cụ thể, nhưng không thay thế kiểm tra quyền và quyết định duyệt.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây sai | Cách sửa đặc tả |
|---|---|---|
| Sửa trực tiếp bản đã chụp | Không tái hiện được nội dung trước thay đổi | Giữ bản gốc bất biến, tạo chuỗi điều chỉnh riêng |
| Cộng toàn bộ các bản điều chỉnh cộng dồn | Tính lặp các sự kiện cũ | Chỉ dùng một phiên bản điều chỉnh hiệu lực so với cùng gốc |
| Chỉ kiểm tra tổng | Bỏ sót việc chuyển điểm sai giữa các nhóm | Kiểm tra từng nhóm và phương trình tổng |
| Lấy ngày nhận làm căn cứ duy nhất | Không nhận biết sự kiện đã nằm trong bản chụp hoặc đến muộn | Dùng định danh, phiên bản, tập bao gồm và ranh giới chụp |
| Thấy mã nguồn thì mở nội dung để kiểm tra | Vượt ranh giới bài học và quyền của luồng quản trị | Chỉ dùng mã opaque đã được xác nhận; thiếu xác nhận thì chặn |
| Tự điều chỉnh nhóm còn lại cho khớp | Che giấu dữ liệu đầu vào mâu thuẫn | Chặn và chỉ rõ phương trình không cân bằng |
| Đổi nội dung nhưng giữ quyết định duyệt cũ | Người duyệt chưa phê duyệt nội dung đang hiệu lực | Gắn quyết định với định danh nội dung và phiên bản cụ thể |
| Cho hai bản đồng thời hiệu lực | Chế độ xem không biết chọn tổng nào | Dùng kiểm tra phiên bản và chuyển con trỏ nguyên tử |
| Gọi trạng thái cục bộ là xác nhận của bên ngoài | Gây hiểu nhầm về điều đã xảy ra | Dùng nhãn có hậu tố `_MOCK`, không suy diễn ra thực tế |

## Bài thực hành

### Bài tập A: Bản mới là thay thế, không phải khoản cộng thêm

Dữ kiện tự chứa của bài A: gốc ca M có tổng 1.000 và ba nhóm 400/500/100. `J-M-01/v2` đã hiệu lực với chênh lệch cộng dồn -90 và ba nhóm -30/-40/-20, đã bao gồm `E-M-01/v1` có hiệu ứng -120, nhóm -40/-60/-20. Sau đó nhận lại thông báo của `E-M-01/v1` với nội dung fixture không đổi.

1. Tổng hiệu dụng và phân bổ là bao nhiêu?
2. Có tạo thêm một tác động `-120` không?
3. Cần lưu thông tin gì để chứng minh đây là lần nhận lặp?

### Bài tập B: Tổng bằng nhau nhưng phân bổ khác nhau

Đây là ca N riêng, không cộng vào ca M. Bản gốc có `T = 200`, `NB_M = 80`, `BH_M = 100`, `CS_M = 20`. Một sự kiện đã được fixture xác nhận có vectơ `(0, +15, -15)`.

1. Tổng và ba nhóm của ứng viên là bao nhiêu?
2. Có cần tạo phiên bản và duyệt không?
3. Một người chỉ có quyền xem `NB_M` có được tự động xem toàn bộ phân bổ không?

### Bài tập C: Mâu thuẫn phiên bản nền

Đây là ca Q riêng. Hai người lập cùng đọc bản điều chỉnh hiệu lực `v4`. Người thứ nhất chuyển `v5` thành hiệu lực. Người thứ hai đang giữ ứng viên có `expectedActiveVersion = v4` và chưa ghi nhận.

1. Ứng viên thứ hai phải bị chặn ở điều kiện nào?
2. Có được sửa trường nền thành `v5` rồi ghi nhận ngay không?
3. Những bước quản trị nào phải thực hiện lại trước khi cho phép ứng viên mới có hiệu lực?

### Bài tập D: Thay phiên bản sự kiện, không cộng hai lần

Đây là ca Z riêng, không cộng vào ca M, N hoặc Q. Gốc `S-Z/v1` có tổng 300 điểm M, nhóm 120/150/30. Bản `J-Z/v1` đang hiệu lực chỉ gồm `E-Z/v1`, có chênh lệch -30, nhóm -10/-15/-5. Fixture lớp học xác nhận `E-Z/v2` **thay thế** `E-Z/v1`, có chênh lệch -24, nhóm -8/-12/-4. Không có sự kiện nào khác; nguồn đã được xác nhận. Người lập dự kiến nền `J-Z/v1`; người duyệt độc lập đã được cấp đúng phạm vi.

1. Lập phiếu ứng viên `J-Z/v2`: bản gốc, tập sự kiện, chênh lệch, tổng và từng nhóm. Chỉ ra phiên bản sự kiện không được cộng thêm.
2. Viết một tiêu chí Given–When–Then cho chuyển thành công và một tiêu chí cho trường hợp nội dung ứng viên đổi sau quyết định duyệt.
3. Liệt kê dấu vết cần giữ để người kiểm tra tái hiện cả bản cũ lẫn bản mới mà không mở nguồn opaque.

<details>
<summary>Đáp án gợi ý bài thực hành A–D</summary>

**A.** Tổng vẫn `910`, phân bổ `370/460/80`. Không áp dụng `-120` lần nữa. Cần đối chiếu cùng bản gốc, `eventRef`, `eventVersion`, định danh nội dung fixture và kết quả xử lý trước; lần nhận lặp có thể được ghi lại như một lần nhận, không phải một hiệu ứng mới.

**B.** Tổng `200`, `NB_M = 80`, `BH_M = 115`, `CS_M = 5`; phương trình `80 + 115 + 5 = 200` vẫn đúng. Cần phiên bản và quyết định duyệt vì phân bổ đã đổi. Quyền xem `NB_M` không tự mở rộng sang các nhóm khác hoặc dữ liệu cho phép suy ngược phần bị hạn chế.

**C.** Điều kiện kiểm tra phiên bản nền thất bại vì bản hiện tại là `v5`. Không được chỉ sửa nhãn nền. Phải dựng ứng viên mới từ bản gốc và tập sự kiện hiện hành được xác nhận, kiểm tra cân bằng, xác định lại phiên bản bị thay thế và duyệt lại nội dung mới. Bản đang hiệu lực được giữ nguyên trong lúc xử lý.

**D.** Phiếu ứng viên lấy `S-Z/v1` làm gốc, chỉ chứa `{E-Z/v2}`; chênh lệch cộng dồn -24 và nhóm -8/-12/-4. Tổng ứng viên `300 - 24 = 276`; nhóm `112/138/26`, có `112 + 138 + 26 = 276`. Không cộng `E-Z/v1` vì nó đã được phiên bản sự kiện mới thay thế trong tập ứng viên.

- Thành công: **Given** nền vẫn `J-Z/v1`, fixture và phép cân bằng đạt, **When** người duyệt độc lập duyệt đúng nội dung `J-Z/v2` rồi ghi nhận nguyên tử, **Then** chỉ `J-Z/v2` hiệu lực, tổng 276 và `J-Z/v1` bị thay thế.
- Nội dung đổi: **Given** quyết định gắn dấu nhận diện nội dung cũ, **When** ứng viên được sửa, **Then** quyết định đó không còn đủ điều kiện ghi nhận; giữ bản hiệu lực cũ, lập phiên bản ứng viên nhận diện được và duyệt lại. Không áp dụng một phần thay đổi.
- Giữ mã và phiên bản gốc, từng tập sự kiện, quan hệ `E-Z/v2` thay `E-Z/v1` do fixture xác nhận, chênh lệch, phân bổ, phiên bản nền, trạng thái trước/sau, người lập/duyệt, dấu nhận diện nội dung và tham chiếu quyết định. Những tham chiếu này giải thích được bản cũ 270 (110/135/25) và bản mới 276 mà không cần nội dung nguồn opaque.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng nhãn ngày chụp chưa đủ để xác định một sự kiện đã nằm trong bản gốc?
2. Khi một bản điều chỉnh đang chờ duyệt, giao diện cần phân biệt hai tổng nào và vì sao?
3. Đánh dấu hai lịch hẹn trùng hoặc sửa kết quả từ `r1` sang `r2` có tự cho phép thay đổi điểm không?
4. Vì sao biết mã lịch sử opaque không đồng nghĩa được mở nguồn hoặc xem mọi nhóm?
5. `RECORDED_MOCK` xác nhận điều gì trong bài học, và không xác nhận điều gì ngoài bài học?
6. Khi lỗi xảy ra giữa lúc ghi bản mới và đổi con trỏ, điều kiện nào giúp xác định lần chuyển có đạt hay không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Nhãn ngày không thể hiện ranh giới chụp hoặc tập sự kiện đã bao gồm. Phải đối chiếu bản chụp, tập sự kiện và phiên bản để tránh vừa bỏ sót vừa tính lặp.
2. Phải phân biệt tổng ứng viên với tổng hiệu dụng. Bản chờ duyệt chưa được chuyển thành hiệu lực, nên hiển thị ứng viên như số đang áp dụng sẽ báo sai trạng thái quản trị.
3. Không. Đây là sự kiện của các đối tượng khác nhau; thay đổi điểm chỉ dùng hiệu ứng fixture đã xác nhận riêng. Giữ liên kết lịch hẹn và quan hệ phiên bản kết quả để tái hiện, không suy diễn nội dung kết quả.
4. Mã chỉ là định danh, không phải quyền. Bài chỉ nhận mã đã phê duyệt theo quy tắc opaque; quyền xem bản chụp, từng nhóm và dấu vết vẫn phải kiểm tra riêng tại dữ liệu.
5. Nó chỉ xác nhận lần chuyển đã được ghi nhận trong hàng đợi nội bộ lớp học. Nó không xác nhận việc gửi, tiếp nhận, quyết định quyền lợi hoặc xử lý thanh toán thật của một bên ngoài.
6. Phải quan sát được hoặc toàn bộ trạng thái mới nhất quán với đúng một bản hiệu lực và đầy đủ quyết định, hoặc toàn bộ trạng thái cũ được giữ nguyên. Hai bản hiệu lực hoặc thiếu dấu vết của lần chuyển là không đạt, dù tổng hiển thị tình cờ đúng.

</details>

## Checklist trước khi xuất bản

- [ ] Có tách hồ sơ chủ thể, lịch hẹn, lượt, chỉ định, kết quả, bản đề nghị và bản điều chỉnh không?
- [ ] Bản gốc, phiên bản và ranh giới chụp có được giữ nguyên để tái hiện không?
- [ ] Có tuyên bố rõ mô hình thay thế cộng dồn và chỉ một bản điều chỉnh hiệu lực không?
- [ ] Mọi hiệu ứng đều dùng điểm giả lập được cấp sẵn, không suy ra từ nguồn opaque không?
- [ ] Mã lịch sử đã được phê duyệt có được tiếp nhận như định danh opaque, không mở nội dung không?
- [ ] Tổng và phần từng nhóm có được kiểm tra ở cả gốc, chênh lệch và ứng viên không?
- [ ] Có phân biệt tổng ứng viên với tổng đang hiệu lực không?
- [ ] Xử lý lặp, mâu thuẫn nội dung, phiên bản mới và sự kiện đến muộn có nhánh riêng không?
- [ ] Có chặn nền cũ, duyệt sai nội dung và hai bản hiệu lực đồng thời không?
- [ ] Các thay đổi hồ sơ, lịch hẹn hoặc phiên bản kết quả có tránh tự sinh thay đổi điểm không?
- [ ] Quyền xem từng nhóm và quyền xem lịch sử có được kiểm tra riêng không?
- [ ] Tất cả thao tác, trạng thái và dữ kiện có nằm trong mô phỏng, không liên quan hồ sơ thật, tiền thật hoặc hướng dẫn chuyên môn không?

## Kết luận

Điều chỉnh sau mốc chụp là quản lý quan hệ giữa **bản gốc bất biến**, **tập sự kiện quản trị đã được xác nhận** và **một phiên bản điều chỉnh đang hiệu lực**. Trong mô hình của bài, `J-M-01/v2` thay thế `v1` và đưa tổng từ `1.000` về `910`; không cộng cả hai chênh lệch cộng dồn.

Giữ định danh opaque đúng ranh giới, phân biệt trạng thái ứng viên với trạng thái hiệu lực và cân bằng từng nhóm giúp bài kiểm chứng có thể tái hiện mà không cần nội dung nguồn hoặc dữ liệu thật. Mọi mã, phép tính và trạng thái ở đây là quy ước học tập tự chứa, không đại diện cho quy trình nộp hồ sơ, chuẩn kết nối hay quy định của một bên ngoài.

## Tài liệu tham khảo

Các nguồn sau chỉ dùng đối chiếu **nguồn gốc dữ liệu, kiểm soát phiên bản, quyền truy cập và dấu vết**. Mô hình điểm, phiếu ca M và mọi trạng thái `_MOCK` là thiết kế lớp học của bài này, không phải chuẩn hồ sơ hoặc hướng dẫn gửi đề nghị thật.

1. [W3C — PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/). Tra cứu quan hệ thực thể, hoạt động, nguồn gốc và tác nhân để giải thích vì sao phải bảo toàn bản gốc, tập sự kiện và vai trò tạo phiên bản.
2. [NIST — SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Tra cứu các nhóm Access Control và Audit and Accountability để rà soát quyền xem, quyền chuyển trạng thái và dấu vết quản trị; không suy diễn thành nghĩa vụ pháp lý của một cơ sở cụ thể.
3. [RFC Editor — RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html). Đối chiếu mục 13.1.1 về tiền điều kiện chống ghi đè và mục 9.2.2 về tính lặp không đổi hiệu ứng; cơ chế chống lặp theo định danh sự kiện của bài là quy tắc riêng của mô phỏng, không tự có chỉ nhờ chọn một phương thức HTTP.
