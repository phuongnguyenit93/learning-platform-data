# Thay đổi đơn sau khi đã cấp một phần và đối chiếu số lượng liên quan

> **Trọng tâm bài học:** Đối chiếu một phiên bản đơn đã có phê duyệt với lịch sử hành chính được xác nhận, đồng thời giải thích sự kiện đến muộn và thông điệp gửi lại. **Nguyên tắc cốt lõi:** Giữ nguyên phiên bản nguồn, chốt riêng thời gian nghiệp vụ và thời gian nhận dữ liệu; chênh báo cáo không tạo quyền thực hiện đơn hoặc điều chỉnh tiền.

## Mục tiêu học tập

1. Phân biệt danh tính hồ sơ đơn, phiên bản đơn, dòng tham chiếu và sự kiện hành chính đã xác nhận.
2. Lập bảng đối chiếu số ghi nhận trừu tượng theo từng dòng và từng phiên bản mà không cộng thông điệp trùng.
3. Giải thích tác động của sự kiện đến muộn, bản nháp và bút toán sửa sai được phê duyệt độc lập.
4. Thiết kế quyền xem, quyền xác nhận ngoại lệ và ranh giới giữa đối chiếu hồ sơ, nghiệp vụ chuyên môn và đối chiếu tài chính.
5. Kiểm chứng riêng nghĩa vụ từng bên, tiền nhận thuần, khoản chờ hoàn và tiền đã hoàn theo đúng căn cứ tài chính giả lập.

> **Phạm vi bài học:** Phân tích cách đối chiếu hồ sơ hành chính khi hệ thống tiếp nhận một phiên bản đơn đã được người có thẩm quyền phê duyệt từ trước, trong khi đã có các sự kiện cấp một phần được xác nhận trong quá khứ. Toàn bộ mã, con số và sự kiện bên dưới đều giả lập. Bài học không hướng dẫn sửa đơn, tính liều, lựa chọn thuốc, cấp thuốc thực tế, chẩn đoán hoặc điều trị.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một hồ sơ đơn có thể xuất hiện đồng thời ở nhiều màn hình: bản đã ký, lịch sử xử lý, danh sách giao dịch đã xác nhận, đối chiếu viện phí và nhật ký tích hợp. Khi phiên bản mới đến, thao tác thay toàn bộ dữ liệu cũ bằng dữ liệu mới sẽ làm mất khả năng trả lời những câu hỏi hành chính quan trọng:

- Sự kiện trong quá khứ được ghi nhận dựa trên phiên bản nào?
- Bản đang xem là bản nháp, bản đã phê duyệt hay ảnh chụp lịch sử?
- Một thông điệp gửi lại có phải là sự kiện mới cần cộng thêm không?
- Số chênh trên màn hình đối chiếu là khoảng cách giữa hai tập dữ liệu hay một quyền thực hiện tiếp?
- Nghĩa vụ tài chính của người bệnh và bên bảo hiểm đang dựa trên quyết định tài chính nào?

Điểm cần bảo toàn là **lịch sử có căn cứ**, không phải chỉ một con số tổng mới nhất. Việc đối chiếu chỉ tạo bảng giải thích và danh sách ngoại lệ. Nó không được tự sinh chỉ dẫn thực hiện đơn, thay đổi nội dung đã ký hoặc điều chỉnh tiền.

## 2. Quy ước an toàn cho dữ liệu thực hành

Trong bài này, `u*` là **đơn vị đếm trừu tượng của bộ dữ liệu học tập**. Nó không đại diện cho viên, hộp, thể tích, khối lượng, nồng độ, liều, ngày dùng hoặc bất kỳ đơn vị thuốc thực tế nào. Không có quy tắc quy đổi `u*` sang thuốc hay vật tư thật.

Các số gắn với dòng `A` và `B` chỉ giúp kiểm chứng việc giữ lịch sử và đối chiếu số liệu. Không có tên thuốc, hoạt chất, hướng dùng, lý do chuyên môn hoặc quy tắc thay thế trong bộ dữ liệu. Việc một phiên bản đã được phê duyệt là **đầu vào giả định có sẵn**, không phải quyết định mà người học hay chức năng đối chiếu được phép tạo ra.

Ba khái niệm số liệu được tách riêng:

| Khái niệm | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|
| Mốc tham chiếu phiên bản | Con số nằm trong ảnh chụp của một phiên bản đã được xác nhận | Một chỉ dẫn tự động thực hiện trong thực tế |
| Số ghi nhận thuần lịch sử | Tổng các sự kiện hồ sơ hợp lệ sau khi tính bút toán sửa sai đã được phê duyệt | Bằng chứng độc lập về hàng tồn, việc sử dụng hoặc tình trạng người bệnh |
| Chênh đối chiếu | Mốc tham chiếu trừ số ghi nhận thuần tại cùng một điểm chốt dữ liệu | Số được phép cấp tiếp, số phải thu hồi, hoặc số tiền phải hoàn |

Đặc biệt, chênh dương không phải nút cho phép thực hiện; chênh âm không phải lệnh thu hồi. Cả hai chỉ là đầu ra hành chính cần được đọc trong đúng ngữ cảnh.

## 3. Các đối tượng phải phân biệt

### 3.1. Hồ sơ người bệnh, lịch hẹn và lượt khám

- **Hồ sơ người bệnh** giúp xác định chủ thể gắn với dữ liệu. Mã này không phải mã đơn.
- **Lịch hẹn** biểu diễn việc đặt chỗ trong lịch vận hành. Hai lịch hẹn trùng không làm phát sinh hai giao dịch cấp đã xác nhận.
- **Lượt khám** là ngữ cảnh nghiệp vụ mà hồ sơ đơn được liên kết. Cùng một người bệnh có thể có nhiều lượt khác nhau; không cộng dữ liệu chỉ vì cùng mã người bệnh.
- **Đơn và phiên bản đơn** là tài liệu nghiệp vụ có danh tính, quan hệ phiên bản và chứng cứ phê duyệt riêng.
- **Chỉ định dịch vụ và kết quả** có vòng đời riêng. Điều chỉnh kết quả phải giữ phiên bản kết quả; không được biến sự kiện đó thành một sự kiện sửa đơn.

### 3.2. Danh tính đơn và danh tính phiên bản

Ví dụ `DT-MP-041` là danh tính xuyên suốt của hồ sơ đơn, còn `DT-MP-041/v1` và `DT-MP-041/v2` là hai ảnh chụp riêng. Một giao dịch lịch sử ghi dưới `v1` tiếp tục tham chiếu `v1` sau khi có `v2`.

Cần lưu cả:

- mã đơn ổn định;
- mã phiên bản và phiên bản đứng trước;
- trạng thái phê duyệt được nhận từ nguồn có thẩm quyền;
- mốc hiệu lực được công bố trong sự kiện phiên bản;
- mốc hệ thống nhận được thông tin;
- bằng chứng phê duyệt và nguồn gửi;
- liên kết tới lượt khám và hồ sơ người bệnh tại thời điểm ghi nhận.

Không dùng số thứ tự lớn nhất để tự kết luận rằng đó là bản đã được phê duyệt. Một bản `v3` đang nháp không được thay bản `v2` đã được xác nhận trên báo cáo đối chiếu.

### 3.3. Danh tính dòng và quan hệ qua phiên bản

Dòng số 1 trên hai bản không nhất thiết là cùng một đối tượng. Bài học sử dụng `line_key` ổn định `A` và `B`, kèm bảng ánh xạ đã được xác nhận. Nếu dòng bị tách, gộp hoặc không có quan hệ tương ứng rõ ràng, báo cáo phải ghi `CHƯA_ĐỦ_CĂN_CỨ_ĐỐI_CHIẾU` thay vì tự chia số.

Không suy ra quan hệ dòng từ tên gần giống, vị trí hiển thị, giá tiền hoặc phép quy đổi đơn vị. Khi dữ liệu nguồn không đủ, người xử lý hành chính chỉ được yêu cầu xác minh quan hệ hồ sơ theo phân quyền.

## 4. Dữ liệu tối thiểu của một sự kiện hồ sơ

Bảng dưới mô tả mô hình học tập, không phải cấu trúc bắt buộc của một phần mềm hoặc chuẩn tích hợp cụ thể.

| Nhóm trường | Ví dụ giả lập | Câu hỏi cần trả lời |
|---|---|---|
| Danh tính sự kiện nguồn | `source_system`, `source_event_id` | Thông điệp này đã được nhận và xử lý chưa? |
| Liên kết nghiệp vụ | `order_id`, `version_id`, `line_key`, `encounter_id` | Sự kiện thuộc đúng đơn, đúng bản và đúng lượt không? |
| Giá trị ghi nhận | `recorded_count`, `abstract_unit=u*` | Con số có đúng cùng miền đối chiếu không? |
| Trạng thái nguồn | `DRAFT`, `CONFIRMED` | Đây là dự kiến hay sự kiện lịch sử đã được xác nhận? |
| Thời gian nghiệp vụ | `occurred_at`, `effective_at` nếu áp dụng | Sự kiện xảy ra trước hay sau mốc phiên bản? |
| Thời gian hệ thống | `received_at` | Vì sao báo cáo cũ chưa có sự kiện này? |
| Sửa sai | `corrects_event_id`, `approval_ref` | Bút toán này sửa sự kiện nào và căn cứ ở đâu? |
| Dấu vết | người gửi, nguồn, lý do, mã lần đối chiếu | Ai có thể giải trình thay đổi của kết quả báo cáo? |

Khóa chống ghi nhận trùng cần bao gồm phạm vi nguồn. Hai hệ thống có thể tình cờ dùng cùng chuỗi mã sự kiện. Ngược lại, cùng nguồn và cùng mã sự kiện nhưng khác nội dung là một xung đột, không được âm thầm lấy bản mới nhất.

Bút toán sửa sai chỉ xuất hiện trong tính toán khi nó đã được phê duyệt độc lập và chỉ rõ sự kiện gốc. Bài học không hướng dẫn người học tạo bút toán thay cho người có thẩm quyền.

## 5. Luồng đối chiếu hành chính

```mermaid
flowchart TD
    A[Nhận sự kiện phiên bản đã có phê duyệt] --> B[Kiểm tra danh tính và bằng chứng nguồn]
    B --> C{Đủ căn cứ hành chính?}
    C -- Không --> X[Ghi ngoại lệ và chờ người có quyền xác minh]
    C -- Có --> D[Giữ nguyên các ảnh chụp phiên bản trước]
    D --> E[Chốt tập sự kiện lịch sử và mốc nhận dữ liệu]
    E --> F[Loại thông điệp gửi lại theo khóa nguồn]
    F --> G[Tách bản nháp và xung đột chưa giải quyết]
    G --> H[Đối chiếu số ghi nhận theo từng dòng có ánh xạ]
    H --> I[Lập bảng giải thích chênh và liên kết chứng cứ]
    I --> J[Lưu phiên bản báo cáo đối chiếu]
```

### 5.1. Tiếp nhận nhưng không sửa lịch sử

Khi nhận sự kiện phiên bản, báo cáo lưu thông tin đủ để biết mình đang sử dụng ảnh chụp nào. Bản mới không làm biến mất chữ ký, trạng thái hay giao dịch của bản trước.

Nếu bằng chứng phê duyệt chưa xác minh được, dữ liệu đến có thể được thể hiện trong danh sách chờ xác minh. Nó chưa được dùng để thay mốc tham chiếu đã xác nhận trong báo cáo chính.

### 5.2. Chốt hai mốc nhìn dữ liệu

Một lần đối chiếu cần có:

- **Mốc nghiệp vụ:** giới hạn các sự kiện được xem xét theo thời điểm xảy ra.
- **Mốc nhận dữ liệu:** những sự kiện hệ thống thực sự đã biết khi tạo báo cáo.

Hai báo cáo cùng mốc nghiệp vụ có thể khác nhau nếu một sự kiện hợp lệ đến muộn. Vì vậy cần lưu mã lần đối chiếu, thời điểm tạo và tập sự kiện đầu vào, không ghi đè báo cáo cũ như thể nó chưa từng tồn tại.

### 5.3. Phân loại trước khi cộng

| Loại dữ liệu nhận được | Cách thể hiện trong báo cáo |
|---|---|
| Sự kiện đã xác nhận, đúng liên kết và có căn cứ | Đưa vào tập lịch sử đủ điều kiện |
| Thông điệp gửi lại giống hệt sự kiện đã biết | Không cộng thêm; giữ dấu vết lần nhận lại |
| Cùng khóa sự kiện nhưng khác nội dung | Đưa vào ngoại lệ; không tự cập nhật số |
| Bản nháp hoặc dự kiến | Hiển thị riêng nếu có quyền; không cộng vào lịch sử đã xác nhận |
| Sự kiện đến muộn, thời điểm xảy ra thuộc bản trước và có căn cứ đầy đủ | Giữ liên kết bản trước; tạo báo cáo đối chiếu mới |
| Không xác định được dòng tương ứng | Không phân bổ số; đánh dấu thiếu quan hệ ánh xạ |
| Bút toán sửa sai có phê duyệt và tham chiếu gốc | Tính theo dấu đã công bố; giữ cả gốc và sửa sai |

Không dùng trạng thái của cả đơn để suy ra trạng thái của mọi giao dịch con. Một đơn có sự kiện phiên bản mới không có nghĩa tất cả các bản nháp liên quan đã được xác nhận hoặc đã bị hủy.

## 6. Sản phẩm mẫu: đối chiếu đầu-cuối khi phiên bản mới đến

### 6.1. Hồ sơ và giả định

Dữ liệu giả lập gồm:

- Hồ sơ người bệnh: `HS-MP-041`.
- Lịch hẹn: `LH-MP-041`.
- Lượt khám: `LK-MP-041`.
- Danh tính đơn: `DT-MP-041`.
- Hai dòng trừu tượng độc lập: `A`, `B`; không quy đổi hay cộng hai dòng thành một tổng chung.
- Quan hệ `A/v1 → A/v2` và `B/v1 → B/v2` đã được nguồn có thẩm quyền xác nhận là tương ứng để đối chiếu.
- Các mốc `T0 < T1 < T1b < T2 < T3 < T4` chỉ biểu diễn thứ tự, không phải lịch thực tế.

Ảnh chụp phiên bản đã có sẵn:

| Phiên bản | Mốc hiệu lực nguồn công bố | Trạng thái đầu vào | Mốc dòng A | Mốc dòng B |
|---|---|---|---:|---:|
| `v1` | `T0` | Đã được phê duyệt | 12 u* | 8 u* |
| `v2` | `T2` | Đã được phê duyệt | 9 u* | 8 u* |

Bộ dữ liệu không cung cấp lý do chuyên môn của khác biệt giữa hai ảnh chụp. Người học không được suy ra hoặc đề xuất một lý do như vậy.

### 6.2. Nhật ký sự kiện đầu vào

| Mã sự kiện | Bản tham chiếu | Dòng | Số ghi nhận | Trạng thái | Xảy ra | Nhận được |
|---|---|---|---:|---|---|---|
| `E-01` | `v1` | A | 4 u* | Đã xác nhận | `T1` | `T1` |
| `E-02` | `v1` | B | 3 u* | Đã xác nhận | `T1` | `T1` |
| `E-03` | `v1` | A | 2 u* | Nháp | `T1` | `T1` |
| `EV-v2` | `v2` | Không áp dụng | Không áp dụng | Sự kiện phiên bản đã phê duyệt | `T2` | `T2` |
| `E-04` | `v1` | A | 1 u* | Đã xác nhận | `T1b` | `T3` |
| `E-01` gửi lại | `v1` | A | 4 u* | Nội dung giống bản đầu | `T1` | `T4` |

Các dòng sự kiện thuộc cùng nguồn `SRC-MP`. `E-04` có đủ chứng cứ xác nhận lịch sử và xảy ra trước `T2`; nó đến muộn chứ không phải một yêu cầu thực hiện mới. `E-03` vẫn là bản nháp theo dữ liệu nguồn ở điểm chốt, nên không tham gia số đã xác nhận.

### 6.3. Đối chiếu tại T2

Tại `T2`, hệ thống chưa biết `E-04`. Với tập dữ liệu đã nhận:

| Dòng | Mốc tham chiếu v2 | Lịch sử xác nhận đã biết | Chênh đối chiếu |
|---|---:|---:|---:|
| A | 9 u* | 4 u* từ `E-01` | 5 u* |
| B | 8 u* | 3 u* từ `E-02` | 5 u* |

Kết quả này phải được gắn nhãn theo điểm chốt nhận dữ liệu `T2`. Không mô tả nó là kết quả bất biến cho toàn bộ quá khứ. `E-03` có thể được liệt kê trong nhóm bản nháp chưa giải quyết, nhưng 2 u* của bản nháp không được cộng vào lịch sử xác nhận.

### 6.4. Đối chiếu lại tại T4

Sau khi nhận `E-04` và thông điệp gửi lại, tập sự kiện duy nhất đủ điều kiện là `E-01`, `E-02`, `E-04`.

Quy tắc tính trong bộ dữ liệu:

```text
Số ghi nhận thuần của một dòng
  = tổng số ghi nhận của các sự kiện gốc đủ điều kiện, không trùng
    + tổng giá trị có dấu của bút toán sửa sai đã được phê duyệt

Chênh đối chiếu của một dòng
  = mốc tham chiếu phiên bản được chọn
    - số ghi nhận thuần trong tập lịch sử có liên quan
```

Các sự kiện gốc ở vế thứ nhất không bao gồm bút toán sửa sai ở vế thứ hai, để mỗi giá trị chỉ được tính một lần. Không có bút toán sửa sai trong nhánh chính này.

| Dòng | Căn cứ lịch sử | Số ghi nhận thuần | Mốc v2 | Chênh tại T4 |
|---|---|---:|---:|---:|
| A | `E-01` và `E-04` | 5 u* | 9 u* | 4 u* |
| B | `E-02` | 3 u* | 8 u* | 5 u* |

Giải thích chênh giữa hai lần báo cáo:

- Dòng A đổi từ 5 u* sang 4 u* vì hệ thống biết thêm `E-04`, không phải vì sửa `E-01`.
- Dòng B không đổi.
- `E-01` gửi lại không làm số lịch sử tăng thêm.
- Cả `E-01`, `E-02`, `E-04` vẫn mang `version_id=v1`; báo cáo dùng `v2` làm mốc tham chiếu nhưng không chuyển giao dịch cũ sang bản mới.
- 4 u* và 5 u* là chênh báo cáo. Không sử dụng chúng làm chỉ dẫn cấp tiếp hoặc căn cứ tự động thu tiền.

Một cách đặt nhãn đầu ra rõ nghĩa là: `Đối chiếu hành chính DT-MP-041, tham chiếu v2, mốc nghiệp vụ T2, dữ liệu nhận đến T4`. Các sự kiện có `occurred_at` trước hoặc bằng `T2` vẫn có thể được biết thêm ở lần chốt sau.

### 6.5. Bộ đầu ra bàn giao hoàn chỉnh

Nhân sự đối chiếu lưu hai bản báo cáo riêng, không thay báo cáo cũ bằng một tổng mới. Bảng sau cùng các bảng từng dòng ở mục 6.3–6.4 là sản phẩm bàn giao của nhánh chính:

| Thành phần | Báo cáo `DC-MP-041-01` | Báo cáo `DC-MP-041-02` |
|---|---|---|
| Liên kết hồ sơ | `HS-MP-041 / LK-MP-041 / DT-MP-041` | Giữ nguyên liên kết của báo cáo trước |
| Phiên bản tham chiếu | `v2`, có bằng chứng phê duyệt đầu vào | `v2`, cùng bằng chứng đầu vào |
| Mốc nghiệp vụ / mốc nhận | `T2 / T2` | `T2 / T4` |
| Tập lịch sử duy nhất được tính | `SRC-MP:E-01`, `SRC-MP:E-02` | `SRC-MP:E-01`, `SRC-MP:E-02`, `SRC-MP:E-04` |
| Số thuần / chênh theo dòng | A: 4 u* / 5 u*; B: 3 u* / 5 u* | A: 5 u* / 4 u*; B: 3 u* / 5 u* |
| Dữ liệu không cộng | `E-03` là nháp; `EV-v2` chỉ chọn mốc | Như bản trước; lần nhận lại `E-01` không cộng |
| Truy nguyên | Giữ bản nguồn `v1` của `E-01`, `E-02` | Thêm `E-04/v1` và dấu vết nhận muộn `T3` |
| Quan hệ báo cáo | Bản chốt đầu | Tham chiếu `DC-MP-041-01`, lý do: thêm sự kiện đến muộn |
| Trạng thái đầu ra | Đã lập đối chiếu theo tập đã biết | Đã lập lại đối chiếu; bản trước còn nguyên |
| Hành động tự sinh | Không có | Không có |

`E-04` chưa được nhận tại `T2`, nên không ghi như một sự kiện đã biết nhưng bị loại khỏi báo cáo đầu. Các chứng cứ nguồn đã mô tả trong dữ kiện phải truy được qua liên kết có kiểm soát quyền; bảng trên không thay cho bằng chứng phê duyệt. Trong nhánh chính này chưa tiếp nhận quyết định tài chính mới, nên nghĩa vụ vẫn tham chiếu `TC-01` ở mục 8, không suy từ chênh `u*`.

Phiếu bàn giao nêu rõ: không có xung đột chưa giải quyết trong tập được tính; `E-03` còn ở nhóm nháp; các nhánh tại mục 7 là bộ kiểm thử độc lập, không được cộng vào kết quả này. Người nhận có quyền đối chiếu được xem căn cứ trong phạm vi nhiệm vụ, còn bản xuất cho bộ phận viện phí chỉ chứa liên kết và thông tin cần thiết theo phân quyền.

### 6.6. Điểm thiết kế và tiêu chí chấp nhận

1. **Tách mã đơn và mã phiên bản:** Báo cáo tham chiếu `v2` nhưng sự kiện vẫn trỏ `v1`, giúp giải thích đúng căn cứ lịch sử thay vì viết lại quá khứ.
2. **Hai điểm chốt và hai bản báo cáo:** Cùng mốc nghiệp vụ `T2`, tập đã biết tăng tại `T4`; giữ cả hai bản để kiểm tra viên tái lập được kết quả từng lần.
3. **Chống trùng theo nguồn và mã sự kiện:** `E-01` nhận lại chỉ bổ sung dấu vết vận chuyển, không bổ sung một lần nghiệp vụ. Nếu cùng khóa mà khác nội dung, phải mở ngoại lệ thay vì chọn bản đến sau.
4. **Tách báo cáo khỏi quyền hành động:** Kết quả chỉ giải thích số liệu; quyền ghi nhận thực tế và quyền điều chỉnh nghĩa vụ nằm ở quy trình khác, tránh dùng chênh để tự thực hiện hoặc tự hoàn tiền.

| Mã | Given: dữ kiện | When: thao tác hành chính | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| `AC-01` | Đã biết `E-01`, `E-02`, `E-03`, `EV-v2` tại `T2` | Lập `DC-MP-041-01` | A thuần 4 u*, B thuần 3 u*; `E-03` tách nháp, không sinh tác vụ khác |
| `AC-02` | Nhận đủ chứng cứ `E-04` tại `T3` và bản gửi lại `E-01` tại `T4` | Lập lại với mốc nghiệp vụ `T2`, nhận đến `T4` | A thuần 5 u*, B thuần 3 u*; lưu bản `-02`, giữ bản `-01` và các liên kết `v1` |
| `AC-03` | Nhánh độc lập `vX` có mốc A=4 u*, lịch sử A=5 u* | Đối chiếu nhánh ngoại lệ | Hiển thị -1 u* và `CHÊNH_CẦN_XÁC_MINH`; không ghi đè, không tự sửa sai hoặc hoàn tiền |
| `AC-04` | Tài khoản chỉ được xem phần viện phí | Yêu cầu xuất báo cáo chứa toàn bộ hồ sơ đơn | Từ chối phần vượt quyền, ghi nhật ký; chỉ cung cấp đầu ra tối thiểu được phép |

## 7. Các nhánh ngoại lệ phải giải thích được

### 7.1. Mốc tham chiếu nhỏ hơn số lịch sử đã xác nhận

Đây là nhánh độc lập với nhánh chính: giả sử một ảnh chụp `vX` đã có phê duyệt cung cấp mốc dòng A là 4 u*, còn lịch sử đủ điều kiện của A là 5 u*. Chênh bằng -1 u*.

Báo cáo cần thể hiện nguyên vẹn cả hai vế và đánh dấu `CHÊNH_CẦN_XÁC_MINH`. Không được:

- biến 5 thành 4 bằng cách ghi đè sự kiện gốc;
- làm tròn chênh về 0;
- tự tạo bút toán âm;
- suy ra phải hoàn, thu hồi hoặc thay đổi nội dung đơn;
- bù số âm của dòng A bằng số dương của dòng B.

Đây là điểm chuyển giao cho người có thẩm quyền kiểm tra căn cứ hồ sơ. Kết luận chuyên môn, nếu có, nằm ngoài chức năng đối chiếu và ngoài bài học.

### 7.2. Bút toán sửa ghi nhận trùng không phải hoàn trả thực tế

Nhánh độc lập khác: ngoài lịch sử A=5 u*, hệ thống nguồn đã ghi thêm một sự kiện trùng nghiệp vụ với mã khác `E-05`, giá trị +1 u*. Sau đó nguồn gửi bút toán `E-06`, giá trị -1 u*, đã được phê duyệt và chỉ rõ sửa `E-05`.

Lịch sử đối chiếu khi đã có đủ chứng cứ là `5 + 1 - 1 = 5 u*`. Vẫn lưu `E-05`, `E-06` và lý do sửa; không xóa hai sự kiện để làm lịch sử trông đơn giản hơn.

Phép tính trên chỉ sửa một lần ghi nhận trùng trong dữ liệu. Nó không chứng minh có hoàn trả vật lý, hoàn tiền hoặc thay đổi chuyên môn. Nếu không có `E-06` đã được phê duyệt, chức năng đối chiếu không tự tạo -1 u* để làm cân số.

### 7.3. Sự kiện tham chiếu bản trước nhưng xảy ra sau mốc bản mới

Không kết luận chỉ từ thời gian nhận. Nếu sự kiện khai báo xảy ra sau `T2` nhưng tham chiếu `v1`, báo cáo tách thành ngoại lệ cần xác minh hiệu lực và liên kết. Không tự đổi sang `v2`, không tự xem là hợp lệ, cũng không xóa sự kiện khỏi dấu vết.

### 7.4. Dòng mới, dòng mất hoặc ánh xạ nhiều-một

Giữ riêng nhóm không so sánh được. Cần hiển thị mã dòng ở cả hai phía và lý do thiếu căn cứ. Không dùng sự giống nhau về số để kết luận hai dòng là một; không tự chuyển số lịch sử sang một dòng khác.

### 7.5. Tranh chấp dữ liệu từ nhiều nơi

Nếu hai điểm ghi nhận gửi dữ liệu khác nhau cho cùng một giao dịch, lưu từng nguồn và đánh dấu tranh chấp. Chỉ dữ liệu có căn cứ theo thỏa thuận nghiệp vụ của hệ thống mới được đưa vào báo cáo chính. Không ưu tiên nguồn đến sau chỉ vì nó mới hơn.

## 8. Tách đối chiếu số ghi nhận khỏi phần viện phí từng bên chịu

Không gắn một đơn giá vào `u*`. Các con số tài chính bên dưới là bộ dữ liệu độc lập, không suy ra từ mốc dòng A hoặc B.

Giả sử hồ sơ tài chính của cùng lượt có ảnh chụp cũ `TC-01`:

| Bên chịu nghĩa vụ | Nghĩa vụ cũ | Đã nhận theo chứng từ tiền | Còn phải thu theo ảnh chụp cũ |
|---|---:|---:|---:|
| Người bệnh | 300.000 đồng | 300.000 đồng | 0 đồng |
| Bên bảo hiểm giả lập | 600.000 đồng | 200.000 đồng | 400.000 đồng |
| Tổng | 900.000 đồng | 500.000 đồng | 400.000 đồng |

Sự kiện `EV-v2` không tự thay đổi bảng này. Trong một nhánh tài chính **đã có phê duyệt độc lập**, hồ sơ `TC-02` xác nhận nghĩa vụ mới: người bệnh 250.000 đồng, bên bảo hiểm 550.000 đồng. Chứng từ `HT-01` xác nhận đã hoàn 50.000 đồng cho người bệnh. Khi có đủ hai căn cứ này:

| Bên | Nghĩa vụ theo TC-02 | Tiền nhận thuần sau chứng từ HT-01 | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 250.000 đồng | 250.000 đồng | 0 đồng |
| Bên bảo hiểm giả lập | 550.000 đồng | 200.000 đồng | 350.000 đồng |
| Tổng | 800.000 đồng | 450.000 đồng | 350.000 đồng |

Điểm kiểm soát:

- 800.000 = 450.000 + 350.000 đồng trong nhánh đã đủ chứng từ.
- Chứng từ thu ban đầu vẫn còn trong lịch sử; tiền nhận thuần là kết quả đối chiếu thu và hoàn, không phải giá trị ghi đè lên chứng từ gốc.
- Nếu mới có `TC-02` nhưng chưa có `HT-01`, báo cáo phải nêu khoản người bệnh đang được ghi nhận phải hoàn theo hồ sơ được duyệt; không được báo “đã hoàn”.
- Nếu thiếu căn cứ `TC-02`, không dùng chênh `u*` để tự giảm nghĩa vụ của bất kỳ bên nào.
- Tỷ lệ và mức tiền ở đây đều giả lập, không mô tả quyền lợi bảo hiểm thực tế hoặc quy định thanh toán.

Như vậy, liên kết đơn và viện phí giúp truy vết, nhưng không đồng nhất phiên bản đơn, quyết định tài chính và chứng từ tiền.

## 9. Quyền truy cập và trách nhiệm trong đối chiếu

Mô hình phân vai dưới đây dành cho tình huống học tập. Khi áp dụng ở một tổ chức, cần dùng quy chế và phân quyền đã được tổ chức phê duyệt.

| Vai trò | Dữ liệu cần xem để làm việc | Có thể ghi trong phạm vi đối chiếu | Không được làm bằng chức năng này |
|---|---|---|---|
| Nhân sự đối chiếu hồ sơ | Mã liên kết, phiên bản, sự kiện, trạng thái, chênh cần xử lý | Ghi chú ngoại lệ, yêu cầu xác minh, kết quả đối chiếu có căn cứ | Sửa nội dung đã ký, tự phê duyệt phiên bản hoặc xác nhận sự kiện thực tế thay đơn vị nguồn |
| Người được giao xác nhận hồ sơ | Chi tiết chứng cứ theo phạm vi được giao | Xác nhận hoặc bác bỏ căn cứ hành chính, kèm lý do | Biến xác nhận hành chính thành quyết định chuyên môn |
| Nhân sự viện phí | Hồ sơ nghĩa vụ, chứng từ thu/hoàn, liên kết cần thiết | Đối chiếu theo quyết định tài chính đã được duyệt | Tự chuyển số `u*` thành khoản thu hoặc tự đổi phần bảo hiểm chịu |
| Kiểm tra, kiểm toán nội bộ | Bản chốt, lịch sử và bằng chứng theo nhiệm vụ | Ghi kết quả kiểm tra độc lập | Làm mất lịch sử để khớp báo cáo |
| Quản trị kỹ thuật | Nhật ký tích hợp và thông tin tối thiểu cần hỗ trợ | Ghi trạng thái kỹ thuật theo quyền | Dùng quyền quản trị để thay người phê duyệt nghiệp vụ |

Màn hình danh sách nên dùng mã giả lập hoặc dữ liệu định danh tối thiểu cần thiết. Xuất báo cáo phải giữ cùng phạm vi quyền như màn hình; quyền xem tổng tiền không mặc nhiên bao gồm quyền xem toàn bộ nội dung hồ sơ.

Mỗi quyết định giải quyết ngoại lệ cần truy được người thực hiện, vai trò, mốc thời gian, căn cứ, trước-sau và mã đối chiếu liên quan. Nhật ký không thay thế chứng cứ phê duyệt; hai thành phần bổ sung cho nhau.

## 10. Liên kết với các tình huống vận hành khác

| Tình huống liên quan | Điều phải giữ khi đối chiếu |
|---|---|
| Đặt trùng lịch | Hai lịch hẹn không đủ căn cứ để nhân đôi lịch sử sự kiện đơn; xác định lượt và sự kiện thực sự liên quan |
| Gộp hồ sơ người bệnh trùng | Chỉ sử dụng quan hệ gộp đã được người có thẩm quyền phê duyệt, giữ mã nguồn và dấu vết; không gộp các đơn hoặc cộng lại thông điệp cũ một lần nữa |
| Hủy dịch vụ đã thu tiền | Sự kiện hủy dịch vụ, quyết định điều chỉnh nghĩa vụ và chứng từ hoàn là ba đối tượng riêng; không thay bằng một số âm trong lịch sử đơn |
| Điều chỉnh kết quả | Giữ phiên bản kết quả gốc và bản điều chỉnh; liên kết này không tự làm phát sinh thay đổi đơn hoặc thay đổi tiền |
| Thay đổi quyền truy cập | Báo cáo tạo lại và bản xuất cần được kiểm soát theo quyền hiện tại; việc đã từng xem không phải quyền truy cập vĩnh viễn |

Các liên kết giúp giải thích nguồn gốc dữ liệu chứ không cho phép một sự kiện thay thế toàn bộ vòng đời của đối tượng khác.

## 11. Yêu cầu nghiệm thu cho chức năng báo cáo

Đây là tiêu chí kiểm chứng hệ thống hành chính bằng bộ dữ liệu giả lập, không phải kiểm thử quyết định chuyên môn.

1. **Giữ bản gốc:** Sau khi tiếp nhận `EV-v2`, có thể mở lại ảnh chụp `v1` và xem nguyên liên kết của `E-01`, `E-02`.
2. **Không tính nháp:** Có `E-03` nhưng số lịch sử A ở lần chốt `T2` vẫn là 4 u*.
3. **Xử lý đến muộn:** Sau `E-04`, báo cáo mới có A=5 u*, còn bản đối chiếu tại `T2` vẫn truy cập được với nhãn cũ.
4. **Không đếm gửi lại:** Nhận lại `E-01` tại `T4` không làm số lịch sử A tăng.
5. **Không có quyền thực hiện:** Bảng chênh không sinh tác vụ cấp tiếp, thay đổi đơn, thu hồi, thu tiền hoặc hoàn tiền.
6. **Không che chênh âm:** Nhánh `vX` hiển thị -1 u* và trạng thái cần xác minh, không sửa thành 0.
7. **Có căn cứ sửa sai:** Chỉ tính `E-06` khi có liên kết và phê duyệt; cả `E-05`, `E-06` còn trong dấu vết.
8. **Tách tài chính:** Chỉ `EV-v2` không làm đổi nghĩa vụ 900.000 đồng; phải có căn cứ tài chính riêng mới đối chiếu theo `TC-02`.
9. **Đúng trạng thái hoàn:** Thiếu `HT-01` thì không hiển thị đã hoàn 50.000 đồng.
10. **Đúng quyền:** Người chỉ có quyền viện phí không tải được toàn bộ nội dung hồ sơ ngoài phạm vi cần thiết.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách sửa trong mô hình đối chiếu |
|---|---|---|
| Ghi đè bản cũ bằng bản mới | Không còn biết giao dịch dựa trên bản nào | Giữ ảnh chụp bất biến và liên kết phiên bản rõ ràng |
| Dùng thời gian nhận làm thời gian xảy ra | Sự kiện đến muộn bị gán sai giai đoạn | Lưu và hiển thị hai mốc riêng |
| Cộng nháp với đã xác nhận | Số lịch sử lớn hơn dữ liệu có căn cứ | Phân nhóm trạng thái trước khi tổng hợp |
| Lấy số thứ tự bản lớn nhất | Bản nháp có thể thay bản đã phê duyệt | Chọn bản tham chiếu theo trạng thái và bằng chứng hiệu lực |
| Cộng thông điệp gửi lại | Tăng số dù không có sự kiện nghiệp vụ mới | Chống trùng theo phạm vi nguồn và mã sự kiện |
| Tự ghép dòng theo vị trí | Chuyển lịch sử sang sai đối tượng | Chỉ dùng ánh xạ có căn cứ; tách ngoại lệ nếu thiếu |
| Cho chênh dương thành quyền thực hiện | Chức năng báo cáo vượt phạm vi hành chính | Đặt nhãn rõ, không nối chênh sang hành động chuyên môn |
| Gộp mọi trạng thái thành “đã xong” | Không phân biệt đã phê duyệt, đã xác nhận, đã hoàn | Giữ trạng thái riêng của đơn, sự kiện và chứng từ tiền |

## Bài thực hành

Bốn bài dưới đây là bốn bộ dữ liệu độc lập, chỉ phục vụ đối chiếu hành chính. Mỗi bài đều có đủ đầu vào, không cộng dữ liệu giữa các bài và không quy đổi `u*` sang đơn vị thực tế.

### Bài tập 1: Sự kiện gửi lại và bản nháp

Dùng một hồ sơ mới, độc lập với `DT-MP-041`. Dòng `K` có mốc tham chiếu đã xác nhận là 11 u*. Tập dữ liệu nhận gồm `K-01` đã xác nhận 3 u*, `K-02` nháp 2 u*, một lần gửi lại nguyên vẹn `K-01`, và `K-03` đã xác nhận 1 u*. Không có bút toán sửa sai.

Hãy lập tập sự kiện được tính, số ghi nhận thuần, chênh đối chiếu và một câu giải thích vì sao chênh đó không phải số được phép thực hiện tiếp.

### Bài tập 2: Hai mốc thời gian

Một hồ sơ độc lập có dòng `L`, mốc tham chiếu đã phê duyệt là 11 u*. Bản tham chiếu `v2` có hiệu lực tại `H2`; các sự kiện `L-01` 3 u* và `L-03` 1 u* đều đã xác nhận, xảy ra dưới bản `v1` tại `H1 < H2` và được nhận trước khi chốt `H2`. Bản nháp `L-02` 2 u* chưa được xác nhận. Báo cáo đầu có mốc nghiệp vụ và mốc nhận đều là `H2`.

Sự kiện `L-04` đã xác nhận 2 u* xảy ra tại `H1b` với `H1 < H1b < H2`, tham chiếu `v1`, nhưng đến `H3 > H2` mới được nhận. Nguồn cung cấp đầy đủ chứng cứ và ánh xạ dòng `L/v1 → L/v2` đã được xác nhận; không có bút toán sửa sai hoặc sự kiện khác.

Hãy lập đầu ra trước và sau khi nhận `L-04`, nêu cần lưu thêm báo cáo hay sửa đè báo cáo cũ, cùng các liên kết và mốc thời gian để giải thích khác biệt. Không thay đổi phiên bản nguồn của `L-04` chỉ để đồng nhất màn hình.

### Bài tập 3: Chênh âm và thiếu căn cứ tài chính

Một hồ sơ độc lập có mốc dòng `M` là 6 u*, lịch sử xác nhận thuần là 7 u*. Người dùng đề nghị đổi lịch sử thành 6 để báo cáo hết âm, đồng thời hoàn một khoản tiền chưa có quyết định tài chính.

Hãy chỉ ra hai yêu cầu vượt phạm vi, trạng thái báo cáo phù hợp và loại chứng cứ cần chuyển cho người có thẩm quyền xác minh. Không đề xuất thay đổi đơn hoặc hành động với thuốc thực tế.

### Bài tập 4: Thiết kế hồ sơ ngoại lệ và đầu ra theo quyền

Một hồ sơ độc lập `DT-N` có bản tham chiếu đã phê duyệt `v2`, dòng `N` có mốc 10 u*. Sự kiện `SRC-N:N-01` 3 u*, bản nguồn `v1`, có căn cứ xác nhận và ánh xạ `N/v1 → N/v2`; đây là sự kiện duy nhất đủ điều kiện ở bản chốt đầu. Sau đó có hai thông điệp đến trong cùng kỳ báo cáo mới:

- Cùng khóa `SRC-N:N-01` nhưng giá trị 4 u*, không có bằng chứng sửa sai hay quyết định giải quyết xung đột.
- `SRC-N:N-02` 2 u*, trạng thái xác nhận, thuộc dòng cũ `X/v1`; chưa có ánh xạ được xác nhận từ `X` sang dòng nào của `v2`.

Quy tắc của bài tập: khi một khóa có nội dung xung đột chưa được giải quyết, đưa toàn bộ khóa đó vào danh sách tranh chấp của bản mới, không chọn một trong hai giá trị. Giữ bản chốt đầu như lịch sử, không dùng nó làm tổng đầy đủ cho kỳ mới. Vai trò `FIN-READ` chỉ được xem nghĩa vụ tài chính và mã liên kết, không có quyền xem chi tiết hồ sơ đơn; chưa có quyết định tài chính mới.

Hãy thiết kế bảng phân loại hai ngoại lệ, nhãn hoàn chỉnh/không hoàn chỉnh cho báo cáo mới, ít nhất ba tiêu chí Given–When–Then và nội dung trả về khi `FIN-READ` yêu cầu tải toàn bộ hồ sơ. Không tự ánh xạ dòng, không tự chốt một tổng 0 u* khi dữ liệu còn tranh chấp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

- **Bài 1:** Tính `K-01`, `K-03` đúng một lần mỗi sự kiện. Số thuần là 4 u*, chênh là 7 u*. `K-02` là nháp; lần gửi lại không là sự kiện mới. Chênh chỉ mô tả khoảng cách giữa mốc hồ sơ và lịch sử đủ điều kiện.
- **Bài 2:** Báo cáo đầu tại `H2/H2` có tập `L-01`, `L-03`, số thuần 4 u*, chênh 7 u*. Báo cáo mới tại `H2/H3` thêm `L-04`, có số thuần 6 u*, chênh 5 u*; `L-02` vẫn là nháp. Tạo bản đối chiếu mới với điểm chốt nhận dữ liệu mới, giữ báo cáo cũ. Lưu mã sự kiện, bản nguồn `v1`, bản tham chiếu `v2`, ánh xạ dòng, thời điểm xảy ra `H1b`, thời điểm nhận `H3`, bằng chứng nguồn và mã hai lần đối chiếu. Sự khác biệt xuất phát từ dữ liệu biết thêm, không phải thay lịch sử. Những số này vẫn không cho phép thực hiện tiếp.
- **Bài 3:** Ghi đè lịch sử và tự hoàn tiền đều vượt phạm vi. Giữ chênh -1 u* cùng ngoại lệ cần xác minh; chuyển chứng cứ ảnh chụp, sự kiện gốc và liên kết nguồn cho người có quyền. Phần tiền cần hồ sơ quyết định nghĩa vụ và chứng từ riêng theo đúng quy trình được duyệt; không tự tạo chúng.
- **Bài 4:** Bảng ngoại lệ có hàng `SRC-N:N-01`: cùng khóa, hai nội dung 3 u* và 4 u*, cần nguồn có thẩm quyền xác minh; giữ cả hai cùng dấu vết nhận. Hàng `SRC-N:N-02`: dòng `X/v1` chưa có ánh xạ, cần người có quyền xác nhận quan hệ hồ sơ, không tự chuyển sang `N`. Báo cáo mới mang nhãn `CHƯA_ĐỦ_CĂN_CỨ_ĐỐI_CHIẾU`, không công bố tổng thuần hay chênh đầy đủ của dòng `N`. Bản chốt đầu vẫn có số thuần 3 u*, chênh 7 u* và phải gắn rõ mốc cũ. Ba tiêu chí tối thiểu: (1) Given cùng khóa khác nội dung chưa giải quyết, When lập bản mới, Then cả khóa ở nhóm tranh chấp và tổng mới chưa được chốt; (2) Given `X/v1` chưa có ánh xạ, When lập báo cáo, Then giữ ngoại lệ riêng, không phân bổ 2 u*; (3) Given `FIN-READ` chỉ có quyền viện phí, When yêu cầu tải toàn hồ sơ đơn, Then từ chối phần vượt quyền và ghi nhật ký. Có thể trả bản tài chính tối thiểu theo quyền với mã liên kết và căn cứ hiện có; không đổi nghĩa vụ vì chưa có phê duyệt mới. Cách này không lấy một con số có vẻ cân để che thiếu chứng cứ hoặc vượt quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã đơn ổn định không đủ để xác định ảnh chụp mà một sự kiện lịch sử từng dựa vào?
2. Nếu đã có `v3` đang nháp, vì sao báo cáo vẫn có thể phải tham chiếu `v2` đã phê duyệt?
3. Hai nguồn khác nhau cùng dùng mã `E-01` có đủ căn cứ để coi là một sự kiện gửi lại không?
4. Vì sao không cộng chênh của dòng A với dòng B thành một số cho cả đơn, dù cùng ký hiệu `u*`?
5. Nhật ký ai đã xem báo cáo có thay thế được bằng chứng phê duyệt phiên bản không?
6. Nếu có `TC-02` nhưng chưa có `HT-01`, phải phân biệt nghĩa vụ mới và trạng thái tiền như thế nào?
7. Sau khi hai hồ sơ người bệnh được gộp có phê duyệt, vì sao không cộng lại toàn bộ thông điệp đơn của cả hai hồ sơ?
8. Một kết quả được điều chỉnh có tự tạo phiên bản đơn mới hoặc thay phần bảo hiểm chịu không? Tại sao?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. **Cần cả mã phiên bản.** Mã đơn xác định chuỗi hồ sơ, còn mã phiên bản xác định ảnh chụp và căn cứ tại thời điểm sự kiện. Chỉ giữ mã đơn sẽ khiến báo cáo có nguy cơ gán lịch sử cho nội dung hiện tại.
2. **Số thứ tự không chứng minh hiệu lực.** `v3` là nháp nên chưa có căn cứ thay mốc đã phê duyệt; việc chọn bản tham chiếu phải dựa vào trạng thái, bằng chứng và mốc nghiệp vụ, không chỉ tên phiên bản lớn nhất.
3. **Không.** Khóa phải bao gồm phạm vi nguồn và mã sự kiện. Cùng chuỗi mã giữa hai nguồn có thể là hai sự kiện khác nhau; nếu nghi là cùng giao dịch, cần căn cứ liên kết nghiệp vụ được xác minh, không tự loại một bên.
4. **Hai dòng có miền đối chiếu riêng.** Ký hiệu trừu tượng giống nhau không tạo quan hệ thay thế hoặc bù trừ. Cộng chênh khác dòng có thể che một ngoại lệ âm bằng một chênh dương không liên quan.
5. **Không.** Nhật ký chứng minh sự kiện truy cập hoặc thao tác, còn chứng cứ phê duyệt giải thích ai có thẩm quyền xác nhận ảnh chụp nào và dựa trên căn cứ gì. Cần bảo toàn cả hai, không dùng lần xem làm phê duyệt.
6. **Nghĩa vụ theo `TC-02`, tiền theo chứng từ thực có.** Người bệnh có nghĩa vụ 250.000 đồng nhưng chứng từ thu vẫn là 300.000 đồng, nên 50.000 đồng được ghi là khoản cần hoàn theo quyết định, chưa phải đã hoàn. Phía bảo hiểm có nghĩa vụ 550.000 đồng, đã nhận 200.000 đồng và còn phải thu 350.000 đồng. Chỉ sau `HT-01` mới ghi nhận tiền người bệnh nhận thuần còn 250.000 đồng; không viết lại chứng từ thu cũ.
7. **Gộp danh tính không tạo thêm giao dịch.** Giữ mã nguồn, quan hệ gộp được duyệt và tập sự kiện duy nhất; các thông điệp đã tính không được cộng lần nữa. Lượt khám, đơn và phiên bản của mỗi sự kiện vẫn có danh tính riêng để truy vết.
8. **Không tự tạo thay đổi nào trong hai nhóm đó.** Kết quả, đơn và nghĩa vụ tài chính có vòng đời và căn cứ phê duyệt riêng. Liên kết dùng để tra cứu nguồn gốc; không được dùng sự kiện của một đối tượng để thay quyết định ở đối tượng khác.

</details>

## Checklist trước khi xuất bản

- [ ] Truy được mã đơn ổn định, ảnh chụp phiên bản và bản nguồn của từng sự kiện; bản mới không ghi đè bản cũ.
- [ ] Mỗi tổng theo dòng chỉ ra tập sự kiện duy nhất, trạng thái đủ điều kiện, phạm vi nguồn và bút toán sửa sai riêng, không tính một giá trị hai lần.
- [ ] Mỗi báo cáo ghi cả mốc nghiệp vụ và mốc nhận; trường hợp đến muộn tạo bản báo cáo mới liên kết bản chốt cũ.
- [ ] Thông điệp gửi lại giống hệt không làm tăng số; cùng khóa khác nội dung được đưa vào ngoại lệ, không lấy bản đến sau.
- [ ] Dòng chưa có ánh xạ được xác nhận hoặc ánh xạ nhiều-một thiếu căn cứ được giữ riêng, không tự phân bổ hay công bố tổng đầy đủ.
- [ ] Chênh dương, chênh âm và bản nháp được gắn nhãn đúng; không tự bù chênh giữa các dòng hoặc sinh quyền thực hiện từ chênh.
- [ ] Phần người bệnh chịu, bảo hiểm chịu, tiền đã nhận, khoản cần hoàn và tiền đã hoàn đều truy được căn cứ riêng; `u*` không có đơn giá.
- [ ] Quyền xem, ghi chú, xác nhận ngoại lệ và quản trị kỹ thuật tách biệt; bản xuất tuân cùng phạm vi quyền và có nhật ký.
- [ ] Đặt trùng lịch, gộp hồ sơ, hủy dịch vụ và điều chỉnh kết quả không nhân đôi sự kiện hoặc tự đổi đơn, nghĩa vụ hay chứng từ tiền.
- [ ] Tất cả số ghi nhận hồ sơ dùng `u*` giả lập; không có tên thuốc, đơn vị dùng thực tế, tính liều, chỉ dẫn cấp tiếp hoặc khuyến nghị cho người bệnh.

## Tổng kết

Điểm kết thúc của bài là một bộ hồ sơ đối chiếu giải thích được: biết đang tham chiếu bản nào, dữ liệu nào được tính, ngoại lệ nào còn mở, ai có quyền xác minh và chứng cứ nào bảo toàn lịch sử. Mọi quyết định chuyên môn hoặc thao tác thực tế ngoài đối chiếu hành chính đều nằm ngoài phạm vi.

## Tài liệu tham khảo

Các trang dưới thuộc đặc tả HL7 FHIR R4 (4.0.1), dùng để tra cứu ranh giới tài nguyên và nguồn gốc dữ liệu. Mô hình `u*`, khóa chống trùng, điểm chốt và tiêu chí đối chiếu trong bài là thiết kế học tập, không phải thuật toán do FHIR quy định hoặc bộ dữ liệu FHIR hoàn chỉnh.

1. [HL7 FHIR R4 — MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html): Tra cứu `identifier`, `status`, `priorPrescription` và `eventHistory` để phân biệt danh tính, trạng thái và quan hệ thay thế của hồ sơ đơn. Quan hệ thay thế nghiệp vụ không đồng nhất với phiên bản kỹ thuật của cùng tài nguyên.
2. [HL7 FHIR R4 — MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html): Tra cứu `status` và `authorizingPrescription` để phân biệt bản ghi sự kiện với hồ sơ đơn được tham chiếu; chỉ dùng cho mô hình liên kết hành chính, không hướng dẫn thực hiện cấp phát.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu nguồn gốc của phiên bản tài nguyên, đối tượng đích, tác nhân và hoạt động tạo hoặc sửa hồ sơ; tham khảo khi thiết kế liên kết chứng cứ.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký an ninh, tác nhân, nguồn và kết quả sự kiện truy cập; phân biệt nhật ký thao tác với chứng cứ phê duyệt nghiệp vụ. Nhiều nhật ký cho một lần xử lý không có nghĩa có nhiều giao dịch để cộng số.
