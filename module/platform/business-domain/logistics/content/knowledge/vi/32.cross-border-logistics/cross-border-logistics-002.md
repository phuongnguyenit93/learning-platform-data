# Liên kết mã vận đơn nội địa với mã theo dõi quốc tế và mã đối tác

> **Trọng tâm bài học:** Thiết kế quan hệ giữa mã nội địa, mã quốc tế và mã đối tác để mỗi lượt quét, bằng chứng giao hàng và dòng COD được quy về đúng kiện, chặng và lần giao. **Nguyên tắc cốt lõi:** Chỉ áp dụng tác động nghiệp vụ khi đã kiểm chứng bên cấp, phạm vi đối tượng, hiệu lực liên kết và chứng cứ; một chuỗi mã giống nhau hoặc một trạng thái cấp nhóm không đủ chứng minh từng kiện đã giao.

## Mục tiêu học tập

- Phân biệt mã nhận diện kiện với mã hồ sơ nhóm, mã vận đơn và mã lần giao để không gộp sai phạm vi theo dõi.
- Lập bảng liên kết mã có bên cấp, hiệu lực, phiên bản và chứng cứ cho hành trình qua nhiều đối tác.
- Thiết kế quy tắc phân giải sự kiện khi đổi nhãn, trùng mã, gửi lại hoặc cập nhật sai thứ tự do mất kết nối.
- Tính mức hoàn thành đơn và chênh lệch COD theo từng kiện có bằng chứng giao, không suy từ mã nhóm.
- Kiểm chứng tiêu chí nghiệm thu cho tra cứu, sửa liên kết và xử lý lại mà không nhân đôi lần giao hoặc tiền thu hộ.

## Bài toán cần giải quyết

Trong luồng xuyên biên giới, người gửi có thể tra cứu bằng mã vận đơn nội địa, bộ phận trung chuyển làm việc bằng mã theo dõi quốc tế, còn đơn vị giao chặng cuối chỉ trả trạng thái theo mã riêng của họ. Ba mã cùng xuất hiện trong hành trình nhưng không mặc nhiên đại diện cho cùng một đối tượng hoặc cùng một phạm vi hàng hóa.

Nếu hệ thống chỉ có ba cột “mã nội địa, mã quốc tế, mã đối tác” trên một đơn hàng, các tình huống sau rất dễ bị xử lý sai:

- Một đơn có nhiều kiện, trong khi mã quốc tế là mã chung của một lô gom.
- Kiện được đổi nhãn khi bàn giao, nhưng sự kiện gửi muộn vẫn mang mã cũ.
- Hai đối tác sử dụng chuỗi mã giống nhau.
- Một sự kiện giao thành công cấp lô bị áp xuống tất cả kiện bên trong.
- Bằng chứng giao hàng hoặc dòng tiền thu hộ được gắn vào nhầm kiện sau khi sửa liên kết.

Mục tiêu của phân tích nghiệp vụ không chỉ là giúp “tra được các mã”. Cần xác định được **mã thuộc hệ thống nào, nhận diện đối tượng gì, có hiệu lực trong giai đoạn nào và dựa vào chứng cứ nào để nối với hành trình của kiện**. Từ đó, vận hành kho, giao nhận, chăm sóc khách hàng và đối soát dùng chung một cách hiểu.

Bài này sử dụng các tình huống giả định về hàng hóa thông thường, trơ, không nguy hại, chẳng hạn hộp đựng bằng nhựa rỗng không có pin hay chất lỏng. Các quy tắc là thiết kế nghiệp vụ minh họa, không phải quy định mặc định của mọi hãng vận chuyển hay mọi thị trường. Nội dung chỉ xét liên kết mã và chứng cứ trong các quy trình bàn giao được cho phép; không dùng thay đổi mã để che giấu nguồn gốc, trạng thái hoặc trách nhiệm.

## 1. Xác định đúng đối tượng trước khi nối mã

### 1.1. Bốn đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa trong bài | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có thể được đáp ứng bởi nhiều kiện | `DH-240` | Một đơn luôn có một vận đơn hoặc một lần giao |
| Kiện hàng | Đơn vị vật lý được đóng, quét mã và bàn giao riêng | `K-01`, `K-02` | Một mã theo dõi luôn tương ứng đúng một kiện |
| Vận đơn hoặc hồ sơ vận chuyển | Hồ sơ nghiệp vụ của bên vận chuyển, có thể gắn một hay nhiều kiện theo thỏa thuận | `ND-1001`, `QT-7001` | Mọi mã trên hồ sơ đều là định danh kiện |
| Lần giao | Một lần thực hiện giao đối với phạm vi kiện xác định | `LG-01`, `LG-02` | Đổi mã đối tác đồng nghĩa đã tạo lần giao mới, hoặc một lần giao thất bại đồng nghĩa vận đơn đã kết thúc |

Một đơn giao ba kiện có thể có ba vận đơn nội địa. Hai trong ba kiện lại có cùng mã theo dõi quốc tế vì chúng thuộc một hồ sơ gom. Khi đến chặng cuối, từng kiện được cấp mã riêng. Cấu trúc này phải mô tả được mà không gộp ba kiện thành một đối tượng giả.

### 1.2. Định danh nội bộ ổn định và mã bên ngoài

Nên phân biệt:

- **Định danh nội bộ ổn định:** mã đối tượng dùng để liên kết dữ liệu trong phạm vi doanh nghiệp, ví dụ `parcel_id = K-01`.
- **Mã bên ngoài:** mã do một hệ thống hoặc đối tác cấp, dùng để tra cứu, quét hoặc trao đổi dữ liệu trong phạm vi đã thống nhất.
- **Mã quan hệ:** mã lô gom, bảng kê, chuyến bàn giao hoặc tài liệu chứa nhiều đối tượng. Đây là tham chiếu nghiệp vụ, không nhất thiết là bí danh của từng kiện.

Một mã bên ngoài tối thiểu cần được hiểu cùng bộ ngữ cảnh:

```text
Bên cấp + hệ thống/tài khoản cấp + loại mã + giá trị mã + phạm vi hiệu lực
```

Ví dụ, `DV-A / giao-chang-cuoi / parcel_tracking / 004812` khác với `DV-B / giao-chang-cuoi / parcel_tracking / 004812`. Không bỏ số 0 đầu và không gộp hai giá trị chỉ vì phần hiển thị giống nhau.

Nếu đối tác có thể tái sử dụng mã, hợp đồng dữ liệu phải nêu điều kiện phân biệt lần cấp, chẳng hạn mã lô cấp hoặc định danh hồ sơ của đối tác. Khi một sự kiện không chứa đủ thông tin để phân biệt, kết quả đúng là **chưa xác định được kiện**, không phải chọn đơn được tạo gần nhất.

## 2. Phân loại quan hệ, không ép tất cả thành một-một

### 2.1. Các dạng quan hệ thường cần mô hình hóa

| Dạng quan hệ | Ví dụ giả định | Cách hiểu đúng |
|---|---|---|
| Một kiện, nhiều mã theo các chặng | `K-01` có `ND-1001`, `QT-7101`, `DC-9001` | Các mã nhận diện cùng kiện ở những hệ thống khác nhau nếu có chứng cứ xác nhận |
| Nhiều kiện thuộc một hồ sơ quốc tế | `K-01`, `K-02` thuộc `QT-7001` | Mã quốc tế là tham chiếu cấp nhóm, không tự động là định danh riêng của từng kiện |
| Một mã cũ được thay bằng mã mới | `DC-9002` được thay bởi `DC-9202` cho `K-02` | Giữ lịch sử và điều kiện hiệu lực; không xóa mã cũ |
| Tách một kiện thành hai kiện mới | `K-03` được đóng lại thành `K-03A`, `K-03B` | Có quan hệ nguồn gốc giữa các kiện, không chỉ đổi bí danh cho một kiện |
| Một lượt bàn giao chứa nhiều kiện | Bảng kê `BK-18` chứa 20 kiện | Mã bảng kê chỉ xác nhận phạm vi bàn giao; không thay thế mã của 20 kiện |

Đối với đóng lại hoặc tách kiện, BA phải làm rõ kiện cũ có còn là đơn vị vật lý tiếp tục lưu thông hay đã kết thúc. Nếu tạo ra đơn vị vật lý mới, cần định danh kiện mới, danh sách thành phần và sự kiện chuyển đổi có phê duyệt. Đổi một ô mã trên kiện cũ sẽ làm mất khả năng biết hàng nào được giao, thiếu hay hoàn về.

### 2.2. Phân biệt liên kết định danh và liên kết thành phần

Hai câu sau không tương đương:

1. “`DC-9001` nhận diện kiện `K-01`.”
2. “Kiện `K-01` là thành phần của hồ sơ `QT-7001`.”

Câu thứ nhất có thể cho phép đưa sự kiện cấp kiện vào lịch sử của `K-01` sau khi kiểm tra thời gian và nguồn. Câu thứ hai chỉ cho biết quan hệ thành phần. Một sự kiện “đã đến điểm trung chuyển” cấp hồ sơ có thể được hiển thị là **thông tin chặng chung** theo quy tắc đã thống nhất, nhưng không được biến thành một lượt quét vật lý riêng cho từng kiện.

Đặc biệt, “đã giao” ở mã nhóm không đủ chứng minh từng kiện đã tới người nhận. Phải biết phạm vi mà đối tác xác nhận, danh sách kiện và loại bằng chứng đi kèm. Nếu chưa đủ, ghi nhận sự kiện cấp nhóm và giữ trạng thái giao của từng kiện như trước.

### 2.3. Sơ đồ hành trình tham chiếu

```mermaid
flowchart LR
    O["Đơn DH-240"] --> K1["Kiện K-01"]
    O --> K2["Kiện K-02"]
    O --> K3["Kiện K-03"]
    K1 -->|"Có mã nội địa"| N1["ND-1001"]
    K2 -->|"Có mã nội địa"| N2["ND-1002"]
    K3 -->|"Có mã nội địa"| N3["ND-1003"]
    K1 -->|"Thành phần của"| Q1["Hồ sơ nhóm QT-7001"]
    K2 -->|"Thành phần của"| Q1
    K3 -->|"Thành phần của"| Q2["Hồ sơ QT-7002"]
    K1 -->|"Nhận diện ở chặng cuối"| D1["DC-9001"]
    K2 -->|"Mã trước 14:00"| D2["DC-9002"]
    D2 -->|"Thay nhãn theo BN-02"| D22["DC-9202 từ 14:00"]
    K2 -->|"Mã từ 14:00"| D22
    K3 -->|"Nhận diện ở chặng cuối"| D3["DC-9003"]
```

Sơ đồ thể hiện liên kết, không chứng minh các kiện đã di chuyển hoặc đã được giao. Những kết luận đó cần sự kiện và bằng chứng riêng.

## 3. Chứng cứ tạo liên kết tại từng lần bàn giao

### 3.1. Điểm phát sinh và bên chịu trách nhiệm

| Điểm nghiệp vụ | Dữ liệu cần giữ | Kiểm soát trước khi dùng |
|---|---|---|
| Tiếp nhận và tạo hồ sơ nội địa | Đơn, kiện, vận đơn nội địa, người/hệ thống tạo | Xác định mỗi mã ở cấp đơn, kiện hay hồ sơ |
| Lập bảng kê chuyển sang chặng quốc tế | Danh sách kiện và mã nội địa, mã hồ sơ quốc tế, số phiên bản bảng kê | Bảng kê phải có nguồn và trạng thái xác nhận; bản nháp không đồng nghĩa đã bàn giao |
| Đối tác tiếp nhận | Mã đối tác cấp, tham chiếu mã cũ, kết quả tiếp nhận từng kiện | Tách “đã cấp mã” khỏi “đã nhận hàng vật lý” |
| Đổi nhãn có cho phép | Mã cũ, mã mới, kiện liên quan, thời điểm hiệu lực, lý do và người xác nhận | Kiểm tra không có xung đột với kiện khác; lưu bằng chứng thay nhãn |
| Giao hoặc hoàn | Mã dùng khi quét, lần giao, kết quả, bằng chứng giao/hoàn | Giải mã về đúng kiện trước khi cập nhật kết quả |
| Đối soát thu hộ | Dòng bảng kê COD, mã tham chiếu, số tiền, tiền tệ, kỳ đối soát | Liên kết tới nghĩa vụ thu hộ của kiện/lần giao; không chỉ nối với mã lô chung |

BA cần chỉ ra bên nào có thẩm quyền xác nhận từng loại dữ liệu. Ví dụ: kho xác nhận cặp mã trên nhãn trong quy trình thay nhãn; đối tác cấp mã xác nhận mã mới thuộc hồ sơ nào; bộ phận đối soát xác nhận xử lý chênh lệch COD. Một bên có quyền sửa liên kết mã không mặc nhiên được xác nhận giao thành công hoặc xóa chênh lệch tiền.

### 3.2. Nguồn thông tin không có cùng sức nặng

Có thể thống nhất một ma trận nguồn cho từng luồng:

- Bảng kê điện tử đã được hai bên xác nhận là nguồn xác nhận danh sách bàn giao trong phạm vi bảng kê đó.
- Phản hồi cấp mã có tham chiếu kiện/hồ sơ gốc là nguồn cho liên kết định danh, nhưng chưa chứng minh đã tiếp nhận hàng.
- Nhật ký quét mã tại điểm bàn giao là nguồn cho quan sát vật lý; cần biết thiết bị, điểm quét và phạm vi sự kiện.
- Bằng chứng giao hàng là nguồn cho kết quả giao theo điều kiện đã thống nhất, không tự chứng minh số tiền đã được quyết toán.
- Bảng kê COD là nguồn đối chiếu thu hộ theo dòng giao dịch; không tự chứng minh mọi kiện trong vận đơn đã giao.

Không xác nhận liên kết chỉ từ tên người nhận, số điện thoại hoặc địa chỉ giống nhau. Các trường này có thể hỗ trợ tra soát trong quyền truy cập phù hợp, nhưng không đủ để thay thế cặp mã, phạm vi kiện và chứng cứ bàn giao.

Nếu hai nguồn có thẩm quyền mâu thuẫn, ghi nhận tranh chấp và khoanh vùng đối tượng bị ảnh hưởng. Không đặt quy tắc chung “bản đến sau luôn thắng”.

## 4. Mô hình dữ liệu nghiệp vụ tối thiểu

Đây là mô hình khái niệm để BA trao đổi với vận hành và đội triển khai, không bắt buộc cách đặt bảng hay công nghệ lưu trữ.

### 4.1. Hồ sơ mã bên ngoài

| Thuộc tính | Ý nghĩa nghiệp vụ |
|---|---|
| `external_reference_id` | Định danh riêng cho một lần ghi nhận mã bên ngoài |
| `issuer`, `source_system`, `account_scope` | Bên cấp, hệ thống và phạm vi tài khoản nếu cần để chống nhầm mã |
| `reference_type` | Mã vận đơn nội địa, mã theo dõi quốc tế, mã kiện đối tác, mã hồ sơ nhóm… |
| `raw_value` | Giá trị nguyên gốc nhận từ nguồn, giữ nguyên để đối chiếu |
| `lookup_value` | Giá trị dùng tra cứu sau chuẩn hóa được hai bên chấp thuận |
| `object_scope` | Mã nhận diện kiện, hồ sơ vận chuyển, lô hay đối tượng khác |
| `issue_instance` | Thông tin phân biệt lần cấp nếu có khả năng tái sử dụng mã |

Chuẩn hóa phải theo từng loại mã và đối tác. Có thể loại khoảng trắng do thao tác nhập nếu hợp đồng cho phép; không tự bỏ dấu gạch, đổi chữ hoa/thường hoặc bỏ số 0 đầu khi chưa biết chúng có ý nghĩa hay không. Luôn giữ giá trị gốc.

### 4.2. Bản ghi liên kết có phiên bản

| Thuộc tính | Vì sao cần |
|---|---|
| `mapping_id`, `version` | Theo dõi chính xác liên kết nào đã được sử dụng |
| `target_type`, `target_id` | Đối tượng được liên kết: kiện hoặc hồ sơ cụ thể |
| `external_reference_id` | Mã bên ngoài tương ứng |
| `relation_type` | Nhận diện cùng đối tượng, thành phần của nhóm, thay thế nhãn… |
| `leg_or_handoff_id` | Chặng hoặc lần bàn giao mà quan hệ có ý nghĩa |
| `effective_from`, `effective_to` | Khoảng thời gian quan hệ có hiệu lực trong nghiệp vụ |
| `recorded_at` | Thời điểm hệ thống biết và ghi nhận quan hệ |
| `mapping_state` | Đề xuất, đã xác nhận, có tranh chấp, đã bị thay thế hoặc đã hủy hiệu lực |
| `evidence_ref`, `confirmed_by` | Tham chiếu chứng cứ và bên có thẩm quyền xác nhận |
| `supersedes_mapping_id`, `reason` | Liên kết bị thay thế và lý do sửa |

Có thể quy ước khoảng hiệu lực là `[từ, đến)`: bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc. Nếu đổi nhãn đúng 14:00, các sự kiện xảy ra trước 14:00 dùng quy tắc mã cũ; từ 14:00 dùng quy tắc mã mới, trừ trường hợp quy trình đã xác nhận cho phép cả hai mã tồn tại song song. Khoảng song song phải tường minh, không tự suy ra.

Cần tách **thời điểm có hiệu lực** và **thời điểm ghi nhận**. Một liên kết có hiệu lực từ 10:00 nhưng đến 10:20 mới nhập vào hệ thống không có nghĩa các sự kiện 10:05 là sai. Ngược lại, thay đổi ở 10:20 không được âm thầm viết lại báo cáo đã phát hành mà không có dấu vết điều chỉnh.

### 4.3. Nhật ký sự kiện và kết quả phân giải

Một sự kiện nên lưu được:

- Bên gửi, hệ thống nguồn, mã sự kiện nguồn hoặc khóa chống trùng đã thống nhất.
- Mã được quan sát đúng như nguồn gửi; loại mã và ngữ cảnh mã.
- Loại sự kiện, phạm vi kiện hay nhóm, chặng/lần bàn giao và lần giao nếu có.
- `occurred_at`: thời điểm sự kiện được ghi nhận là xảy ra tại nguồn, kèm múi giờ hoặc độ lệch giờ.
- `received_at`: thời điểm hệ thống nhận được sự kiện.
- Tham chiếu chứng cứ như bản ghi quét mã, bảng kê hoặc bằng chứng giao hàng.
- Kết quả phân giải: đối tượng nội bộ, phiên bản liên kết được dùng, trạng thái xử lý hoặc lý do chờ.

Không chỉ lưu trạng thái cuối “đã giao”. Nếu trạng thái được áp nhầm, cần truy ngược được sự kiện nào, mã nào và phiên bản liên kết nào dẫn tới kết quả đó.

## 5. Quy tắc phân giải mã và chuyển trạng thái

### 5.1. Luồng quyết định

```mermaid
flowchart TD
    A["Nhận sự kiện hoặc dòng đối soát"] --> B{"Nguồn và cấu trúc hợp lệ?"}
    B -->|"Không"| W["Giữ để xác minh, ghi lý do"]
    B -->|"Có"| C["Xác định bên cấp, loại mã và phạm vi"]
    C --> D{"Trùng sự kiện đã xử lý?"}
    D -->|"Có"| E["Ghi lần nhận lại, không lặp tác động"]
    D -->|"Không"| F{"Có đúng một liên kết đã xác nhận đúng hiệu lực và chặng?"}
    F -->|"Không có hoặc xung đột"| W
    F -->|"Có"| G{"Phạm vi sự kiện là gì?"}
    G -->|"Cấp nhóm"| H["Lưu thông tin nhóm, không tự xác nhận giao từng kiện"]
    G -->|"Cấp kiện"| I["Kiểm tra lần giao, bằng chứng và điều kiện chuyển trạng thái"]
    I --> J["Áp dụng kết quả hợp lệ hoặc giữ tác động đang thiếu chứng cứ"]
    H --> K["Lưu kết quả phân giải và phiên bản liên kết"]
    J --> K
    W --> K
    E --> K
```

**Liên kết đúng là điều kiện cần, chưa phải điều kiện đủ để đổi trạng thái.** Ví dụ, mã đã nối đúng `K-01` nhưng một thông báo “đã cấp mã chặng cuối” chỉ cho phép cập nhật thông tin mã. Nó không đủ chuyển kiện sang “đối tác đã nhận” hoặc “đang giao”.

### 5.2. Tách hai nhóm trạng thái

| Trạng thái liên kết | Trạng thái vận hành | Kết quả cần thể hiện |
|---|---|---|
| Đã xác nhận | Chưa có quét nhận hàng | Có thể tra cứu mã mới; chưa xác nhận đối tác giữ kiện |
| Chờ liên kết | Có sự kiện mã lạ báo đã giao | Giữ sự kiện chờ xử lý; không tự đánh dấu đơn đã giao |
| Có tranh chấp | Kiện đang được giao | Theo dõi vận hành đã xác minh; khóa áp dụng các sự kiện phụ thuộc liên kết đang tranh chấp |
| Liên kết cũ hết hiệu lực | Sự kiện cũ được gửi muộn | Xét thời điểm xảy ra, lịch sử liên kết và độ tin cậy thời gian; không loại bỏ chỉ vì mã không còn là mã hiện tại |

Việc liên kết bị tranh chấp không làm hàng hóa tự biến mất khỏi kho hoặc khỏi trách nhiệm một bên. Màn hình nên tách “thông tin mã chưa chắc chắn” khỏi “tình trạng vật lý đã được xác nhận”.

### 5.3. Không dùng thời điểm nhận tin để quyết định mọi thứ

Đối tác có thể mất kết nối và gửi bù. Một lượt quét lúc 13:55 đến hệ thống lúc 14:15, sau khi mã đã đổi từ 14:00, vẫn có thể thuộc mã cũ hợp lệ. Hệ thống cần kiểm tra:

1. Nguồn có gửi thời điểm xảy ra và múi giờ rõ ràng không?
2. Đồng hồ nguồn có đạt độ tin cậy theo hợp đồng dữ liệu không?
3. Tại thời điểm xảy ra, mã đang nhận diện đối tượng nào?
4. Có chứng cứ về lần bàn giao hoặc thay nhãn phù hợp không?
5. Sự kiện này có xung đột với sự kiện đã xác minh khác không?

Nếu thời gian bị thiếu, đồng hồ sai hoặc mã đã được tái sử dụng mà không đủ thông tin phân biệt, giữ sự kiện để xác minh. Không lấy thời điểm nhận làm thời điểm xảy ra giả định rồi tự đổi trách nhiệm.

### 5.4. Chống trùng và cập nhật sai thứ tự

Ưu tiên khóa sự kiện có ý nghĩa theo nguồn, chẳng hạn `(bên gửi, hệ thống nguồn, mã sự kiện nguồn)`. Nếu đối tác không có mã sự kiện, cần thống nhất cách tạo khóa và các trường hợp có thể va chạm. Không dùng riêng `(mã vận đơn, loại trạng thái)` vì một kiện có thể có nhiều lượt quét hoặc nhiều lần giao cùng loại kết quả.

- Gửi lại cùng sự kiện: ghi nhận số lần nhận nếu cần, không tạo thêm lần giao hay thêm tiền COD.
- Hai sự kiện khác nhau cùng báo trạng thái: giữ cả hai nếu thực sự là hai quan sát; chỉ áp dụng tác động nghiệp vụ phù hợp.
- Sự kiện cũ đến muộn: bổ sung lịch sử, không tự kéo trạng thái hiện tại từ “đã giao” về “đang vận chuyển”.
- Sự kiện sửa sai có thẩm quyền: tạo điều chỉnh tham chiếu sự kiện gốc và lý do; không xử lý như một sự kiện cũ thông thường.

## 6. Sản phẩm mẫu: giao một phần và đổi mã chặng cuối

### 6.1. Dữ kiện đã thống nhất

Đơn `DH-240` có ba kiện hàng thông thường. Các thời điểm dưới đây cùng ngày 12/08/2026, theo giờ `+07:00`. Đây là tình huống học tập giả định, không gắn với hãng hoặc tuyến thực tế.

| Kiện | Mã nội địa | Mã quốc tế | Vai trò mã quốc tế | Mã chặng cuối ban đầu | COD phải thu |
|---|---|---|---|---|---:|
| `K-01` | `ND-1001` | `QT-7001` | Hồ sơ nhóm chứa `K-01`, `K-02` | `DC-9001` | 90.000 VND |
| `K-02` | `ND-1002` | `QT-7001` | Hồ sơ nhóm chứa `K-01`, `K-02` | `DC-9002` | 120.000 VND |
| `K-03` | `ND-1003` | `QT-7002` | Hồ sơ chỉ chứa `K-03` | `DC-9003` | 0 VND |

Nguồn liên kết là bảng kê đã xác nhận `BK-18`. Cả ba mã chặng cuối do cùng đối tác `DV-A` cấp. COD được thỏa thuận thu riêng theo từng kiện đã giao, không thu tiền của kiện chưa giao. Tổng phải thu nếu giao đủ là **210.000 VND**. Không có thu hộ bằng ngoại tệ hoặc quy đổi tiền trong bài.

Lúc 14:00, `K-02` được thay nhãn từ `DC-9002` sang `DC-9202` theo biên bản được phép `BN-02`. Mã cũ có hiệu lực trước 14:00, mã mới từ 14:00. Thông tin thay nhãn được nhập vào hệ thống lúc 14:05. Không có thay đổi hàng bên trong hoặc nghĩa vụ COD.

### 6.2. Nhật ký nhận thông tin

| Mã sự kiện | Xảy ra | Hệ thống nhận | Nội dung nguồn |
|---|---:|---:|---|
| `E-10` | 13:00 | 13:01 | `QT-7001`: “hoàn tất giao”; không có danh sách kiện hoặc bằng chứng giao từng kiện |
| `E-11` | 13:10 | 13:11 | `DC-9001`: giao thành công ở lần giao `LG-01`, có bằng chứng hợp lệ `POD-01`, đã thu 90.000 VND |
| `E-11` gửi lại | 13:10 | 13:12 | Cùng nguồn, cùng mã sự kiện và nội dung như dòng trước |
| `E-12` | 13:55 | 14:15 | `DC-9002`: giao chưa thành công ở lần giao `LG-02`, chưa thu tiền; thiết bị gửi bù sau khi có mạng |
| `E-13` | 14:20 | 14:21 | `DC-9202`: giao thành công ở lần giao `LG-03`, có bằng chứng hợp lệ `POD-02`, ghi nhận đã thu 100.000 VND |

Giả định thời điểm nguồn đáng tin cậy, các bằng chứng đã vượt qua kiểm tra nghiệp vụ tương ứng. `K-03` chưa có bằng chứng giao thành công. Dòng bảng kê COD `COD-01` của `K-01` xác nhận 90.000 VND; dòng `COD-02` của `K-02` xác nhận 100.000 VND, đều thuộc cùng một kỳ đối soát và không có khoản điều chỉnh khác.

### 6.3. Phân tích kết quả

**Sự kiện `E-10`:** Đây là thông tin cấp nhóm, thiếu phạm vi giao cụ thể. Không đánh dấu `K-01` và `K-02` đều giao thành công. Lưu sự kiện ở `QT-7001` với cảnh báo thiếu bằng chứng cấp kiện và đưa yêu cầu xác minh vào hàng chờ. Cũng không lấy mã nhóm này để thu toàn bộ 210.000 VND.

**Sự kiện `E-11`:** Tra cứu trong không gian mã của `DV-A` trả về `K-01`. Lần giao `LG-01` và bằng chứng `POD-01` đáp ứng điều kiện, nên `K-01` được ghi nhận giao thành công. Bản gửi lại cùng mã sự kiện không tạo lần giao mới và không làm số tiền thành 180.000 VND.

**Sự kiện `E-12`:** Dù nhận lúc 14:15, sự kiện xảy ra lúc 13:55, khi `DC-9002` còn hiệu lực cho `K-02`. Gắn vào `LG-02` của `K-02`, không gắn sang kiện khác và không loại bỏ chỉ vì màn hình hiện đang hiển thị `DC-9202`. Đây là lần giao chưa thành công, không phát sinh thu tiền.

**Sự kiện `E-13`:** Mã mới có hiệu lực và được xác nhận. Kết quả giao thuộc `K-02`, lần giao `LG-03`. Tiền dự kiến của kiện vẫn là 120.000 VND, không đổi thành 100.000 VND theo số đối tác gửi về. Ghi nhận riêng kết quả giao vật lý và vấn đề thiếu thu hộ.

Trong tình huống này, chính sách đã cho phép ghi nhận giao vật lý có bằng chứng nhưng gắn cờ tài chính khi thiếu thu. Vì vậy:

- `K-01`: giao thành công, thu đủ 90.000 VND.
- `K-02`: giao thành công về vật lý, thiếu thu hộ 20.000 VND, chờ xử lý chênh lệch.
- `K-03`: chưa có xác nhận giao thành công.
- `DH-240`: giao một phần, vì mới xác nhận giao hai trong ba kiện; không phải “đã giao đủ”.
- Đối với hai kiện đã giao: phải thu 210.000 VND, được xác nhận thu 190.000 VND, chênh lệch thiếu **20.000 VND**.

Không được kết luận “đã quyết toán” chỉ từ số đã thu hoặc từ bảng kê của đối tác. Nếu quy trình phân biệt tiền người giao đã thu, tiền đối tác báo cáo và tiền doanh nghiệp đã nhận, cần ba mốc đối soát riêng. Dữ kiện bài này chỉ đủ xác định chênh lệch thu hộ theo bảng kê, chưa chứng minh đã chuyển tiền về doanh nghiệp.

### 6.4. Bộ kết quả bàn giao hoàn chỉnh cho tình huống

Sau khi xử lý hết nhật ký ở 6.2, bảng kết quả tối thiểu có thể nghiệm thu như sau. Mọi giờ trong bảng vẫn thuộc ngày và múi giờ đã nêu ở 6.1.

| Hồ sơ đầu ra | Kết quả phải lưu | Chứng cứ hoặc căn cứ |
|---|---|---|
| Liên kết của `K-01` | `ND-1001` và `DC-9001` nhận diện kiện; `QT-7001` là hồ sơ nhóm chứa kiện | `BK-18`, không biến quan hệ thành phần thành bí danh kiện |
| Liên kết của `K-02` | `ND-1002`; `DC-9002` kết thúc hiệu lực lúc 14:00; `DC-9202` bắt đầu hiệu lực lúc 14:00; thuộc nhóm `QT-7001` | `BK-18`, `BN-02`; giữ thời điểm ghi nhận thay nhãn là 14:05 |
| Liên kết của `K-03` | `ND-1003`, `DC-9003` và quan hệ thuộc hồ sơ `QT-7002` | `BK-18`; chưa có sự kiện giao hợp lệ |
| Sổ lần giao | `LG-01`: `K-01` thành công; `LG-02`: `K-02` chưa thành công; `LG-03`: `K-02` thành công | `E-11`, `E-12`, `E-13`; tổng cộng ba lần giao riêng, không tính lần gửi lại |
| Kết quả đơn | `DH-240` giao một phần: hai trong ba kiện được xác nhận giao | `POD-01`, `POD-02`; không lấy `E-10` làm bằng chứng cấp kiện |
| Đối chiếu COD | Phải thu của hai kiện đã giao: 210.000 VND; xác nhận thu: 190.000 VND; thiếu: 20.000 VND ở `K-02` | `COD-01`, `COD-02`; chưa đủ căn cứ xác nhận tiền đã về doanh nghiệp |
| Hàng chờ ngoại lệ | `E-10`: vận hành đối tác xác minh phạm vi; thiếu thu `K-02`: đối soát xác minh 20.000 VND | Đóng ngoại lệ nhóm khi có kết luận nguồn và phạm vi; đóng chênh lệch khi có chứng cứ bổ sung hoặc điều chỉnh được duyệt, không chỉ vì đã đổi mã |

Các tiêu chí AC-01 đến AC-11 ở phần 9 là bộ nghiệm thu cho đầu ra này. Khi kiểm thử ngoại lệ, phải giữ nguyên nghĩa vụ COD và liên kết gốc để có thể đối chiếu trước/sau.

### 6.5. Bốn quyết định thiết kế và lý do

1. **Dùng kiện nội bộ làm trục, giữ mã nhóm ở quan hệ thành phần.** Nhờ vậy cùng `QT-7001` vẫn có thể chứa hai kết quả giao khác nhau; `E-10` không làm cả hai kiện bị giao giả.
2. **Tra hiệu lực theo thời điểm xảy ra đã được kiểm chứng, đồng thời giữ thời điểm hệ thống nhận.** Thiết kế này nhận được `E-12` gửi bù qua mã cũ mà không mất lịch sử thay nhãn; nếu đồng hồ không đáng tin, chuyển xác minh chứ không đoán hiệu lực.
3. **Tách kết quả giao vật lý, nghĩa vụ thu hộ và xác nhận tiền.** `K-02` có bằng chứng giao nhưng thiếu 20.000 VND, nên không được giảm nghĩa vụ thành số tiền thực nhận hoặc gọi là đã quyết toán.
4. **Chống trùng theo nguồn và sự kiện, không theo mã hiện hành.** Gửi lại `E-11` hoặc xử lý lại sau sửa liên kết không sinh thêm lần giao và tiền; nếu nguồn đổi mã sự kiện khi gửi lại, cần thỏa thuận khóa nghiệp vụ bổ sung trước khi tự áp tác động tài chính.

## 7. Các ngoại lệ và quyết định cần chốt với vận hành

| Tình huống | Rủi ro nếu chỉ nối theo chuỗi mã | Quy tắc đề xuất và chứng cứ cần có |
|---|---|---|
| Mã giống nhau ở hai đối tác | Đưa trạng thái hoặc tiền của đối tác A sang kiện của B | Tìm theo bên cấp, hệ thống, phạm vi tài khoản và loại mã; thiếu nguồn thì chờ xác minh |
| Cấp mã trước khi nhận hàng | Trách nhiệm giữ kiện bị chuyển sớm | Ghi liên kết mã; chỉ chuyển trách nhiệm khi đủ điều kiện bàn giao vật lý theo quy trình |
| Nhãn được quét hai lần khi bàn giao | Tăng số kiện hoặc ghi nhận hai lần nhận | Phân biệt quét lặp và hai quan sát khác nhau; số kiện bàn giao tính theo danh sách kiện duy nhất đã xác nhận |
| Mã đối tác chưa được gửi tới | Sự kiện báo giao không tìm ra kiện | Lưu sự kiện chờ liên kết, có thời hạn xử lý và người phụ trách; không bỏ mất dữ liệu |
| Liên kết được bổ sung sau sự kiện | Trạng thái chỉ đúng với các sự kiện về sau | Phân giải lại đúng tập sự kiện chờ, dùng phiên bản liên kết và chống tác động trùng |
| Một mã cấp kiện đang gắn hai kiện cùng thời gian | Giao nhầm, thu hộ nhầm | Báo xung đột, ngăn tự áp dụng sự kiện; cần xác nhận bên cấp hoặc chứng cứ sửa liên kết |
| Sửa liên kết sau khi đã giao | Bằng chứng và tiền bị chuyển ngầm sang kiện khác | Lưu phiên bản, đánh giá tác động, duyệt điều chỉnh theo thẩm quyền; không xóa kết quả cũ |
| Hoàn hàng được cấp mã mới | Nhầm hành trình hoàn với hành trình giao ban đầu | Lập liên kết của chặng hoàn, tham chiếu kiện và hồ sơ gốc; trạng thái hoàn không thay thế lịch sử đã giao hoặc chưa giao |
| Hồ sơ nhóm bị tách sang hai đối tác | Cập nhật nhóm ghi đè đối tác của mọi kiện | Ghi phạm vi kiện, chặng và thời gian của từng liên kết; kiểm tra danh sách bàn giao mới |
| Thiết bị mất mạng hoặc đồng hồ sai | Gắn mã theo phiên bản không phù hợp | Giữ hai mốc thời gian; nếu thời điểm không đáng tin, xử lý ngoại lệ thay vì tự đoán |
| Bảng kê COD chỉ có mã nhóm | Không xác định được kiện hoặc lần giao chịu tiền | Chờ chi tiết phân bổ được xác nhận; không chia đều tiền theo số kiện |

Một ngoại lệ cần có người chịu trách nhiệm, dữ liệu phải bổ sung, tác động đang bị giữ lại và tiêu chí đóng. “Chưa xác định được mã” không nên trở thành trạng thái treo vô thời hạn mà không ai nhìn thấy.

## 8. Sửa liên kết mà không làm mất lịch sử

### 8.1. Ví dụ phát hiện liên kết sai

Giả sử `DC-9003` đã bị nhập nhầm vào `K-02`, trong khi bảng kê xác nhận nó thuộc `K-03`. Trước khi sửa, BA cần xác định:

1. Sai ở thao tác nhập nội bộ hay dữ liệu bên cấp cũng mâu thuẫn?
2. Những sự kiện nào đã được phân giải bằng bản liên kết sai?
3. Có trạng thái giao, lần giao, bằng chứng hoặc dòng COD nào đã bị gắn nhầm không?
4. Báo cáo nào đã sử dụng kết quả đó và cần thông báo điều chỉnh cho bên nào theo quy trình được phê duyệt?

Thao tác sửa nên tạo phiên bản mới và ghi rõ bản cũ bị thay thế do sai dữ liệu. Không sửa thẳng mã trong toàn bộ nhật ký. Giá trị mã nguồn, thời điểm nhận và chứng cứ ban đầu vẫn phải giữ nguyên để giải thích vì sao trước đó hệ thống đưa ra kết quả khác.

### 8.2. Phân giải lại có kiểm soát

Phân giải lại nghĩa là đánh giá lại các sự kiện bị ảnh hưởng bằng liên kết đã xác nhận, không có nghĩa phát sinh lại các tác động đã hoàn thành.

- Với sự kiện chỉ đang chờ: có thể gắn đúng kiện rồi chạy kiểm tra chuyển trạng thái một lần.
- Với sự kiện đã áp nhầm: cần quy trình điều chỉnh, chỉ rõ kết quả nào bị thu hồi hoặc thay thế và kết quả mới thuộc kiện nào.
- Với COD đã hạch toán hoặc đối soát: chuyển yêu cầu điều chỉnh tới vai trò có thẩm quyền; không tự sao chép khoản tiền sang kiện khác vì đổi liên kết.
- Với bằng chứng giao hàng: giữ bản chứng cứ gốc, cập nhật quan hệ bằng bản điều chỉnh có lý do; hạn chế quyền xem theo nhu cầu công việc.

Nhân viên tra cứu có thể cần thấy mã và tóm tắt bằng chứng nhưng không cần tải toàn bộ ảnh người nhận hay thông tin cá nhân. Khả năng nối mã không phải quyền truy cập không giới hạn vào hồ sơ giao hàng.

## 9. Tiêu chí nghiệm thu theo kết quả vận hành

Các tiêu chí dưới đây dùng dữ kiện ở phần 6. Chúng kiểm tra tác động nghiệp vụ, không chỉ kiểm tra trường dữ liệu có được lưu hay không.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Tra `ND-1001` hoặc `DC-9001` trong đúng phạm vi bên cấp | Tìm được `K-01`, đơn `DH-240`, các mã liên quan và căn cứ liên kết; không làm thay đổi trạng thái chỉ vì tra cứu |
| AC-02 | Tra `QT-7001` | Thấy hồ sơ nhóm gồm `K-01`, `K-02`, cùng trạng thái riêng từng kiện; không hiển thị như một kiện duy nhất |
| AC-03 | Nhận `E-10` cấp nhóm, không có bằng chứng cấp kiện | Không tự đánh dấu các kiện đã giao; sự kiện còn tra cứu được và có lý do chờ xác minh |
| AC-04 | Nhận hai lần cùng `E-11` | Chỉ một kết quả giao của `LG-01`; số tiền thu của sự kiện không vượt 90.000 VND vì gửi lại |
| AC-05 | Nhận `E-12` sau khi mã mới đã được ghi nhận | Sự kiện gắn đúng `K-02`, `LG-02` theo hiệu lực mã cũ lúc 13:55; lưu cả thời điểm xảy ra và nhận |
| AC-06 | Áp dụng `E-13` rồi tiếp tục nhận lại một trạng thái vận chuyển cũ hợp lệ | Bổ sung lịch sử nếu chưa có, nhưng không tự lùi kết quả giao hiện tại; ngoại lệ mâu thuẫn có lý do riêng |
| AC-07 | Chỉ `K-01`, `K-02` có bằng chứng giao hợp lệ | Đơn `DH-240` vẫn là giao một phần; `K-03` không được kế thừa trạng thái từ cùng đơn |
| AC-08 | Đối soát `COD-01`, `COD-02` và nhận lại bản gửi trùng | Tổng đã thu được xác nhận là 190.000 VND, thiếu 20.000 VND; không sửa nghĩa vụ 120.000 VND của `K-02` thành 100.000 VND |
| AC-09 | Một mã cấp kiện của cùng nguồn được xác nhận cho hai kiện trong khoảng hiệu lực giao nhau trái quy tắc | Sinh xung đột có danh sách đối tượng ảnh hưởng; không tự chọn một kiện để áp trạng thái hoặc tiền |
| AC-10 | Sự kiện có mã chưa biết, sau đó bổ sung liên kết hợp lệ | Sự kiện được xử lý lại có dấu vết; không mất dữ liệu và không nhân đôi lần giao, bằng chứng hay số tiền |
| AC-11 | Đổi liên kết đã từng được dùng để xác nhận giao | Xem được phiên bản trước và sau, lý do, người xác nhận và các kết quả cần điều chỉnh; không âm thầm chuyển bằng chứng |

Cần bổ sung kiểm thử ở đúng ranh giới thời gian đổi nhãn, khi thiếu múi giờ và khi mã giống nhau nhưng khác đối tác. Nếu có cơ chế cho phép mã cũ và mới đồng thời có hiệu lực, phải kiểm tra chống trùng giữa hai mã cho cùng một sự kiện thực tế.

## 10. Hồ sơ BA cần bàn giao

Một đặc tả đủ dùng cho chủ đề này nên có các đầu ra sau, gắn với quy trình đang phân tích thay vì một danh sách kỹ thuật chung:

1. **Từ điển mã:** bên cấp, loại đối tượng, quy tắc định dạng, phạm vi duy nhất, khả năng tái sử dụng và quy tắc chuẩn hóa.
2. **Sơ đồ quan hệ:** đơn, kiện, hồ sơ vận chuyển, mã từng chặng, nhóm và lần giao; thể hiện rõ quan hệ một-nhiều hoặc nhiều-một.
3. **Ma trận bàn giao:** bên giao, bên nhận, dữ liệu/chứng cứ phải có và sự kiện đủ điều kiện xác nhận nhận hàng.
4. **Bảng quy tắc phân giải:** xử lý thiếu mã, trùng mã, xung đột, đổi nhãn, sự kiện muộn và thiếu ngữ cảnh thời gian.
5. **Bảng trạng thái và điều kiện:** tách trạng thái liên kết, trạng thái vật lý của kiện, mức hoàn thành đơn và trạng thái thu hộ.
6. **Hợp đồng dữ liệu với đối tác:** các mã và tham chiếu bắt buộc, phạm vi sự kiện, khóa chống trùng, thời gian, sửa sai, gửi bù và kênh xử lý ngoại lệ.
7. **Bộ ví dụ nghiệm thu:** gồm cả luồng đúng và luồng phải chờ xác minh, với kết quả đếm kiện, số lần giao và COD tính được.

Màn hình phục vụ vận hành nên cho thấy mã hiện hành nổi bật nhưng vẫn xem được mã cũ, nguồn cấp, quan hệ nhóm và lịch sử thay đổi. Hàng chờ ngoại lệ cần tìm được theo cả mã nội địa lẫn mã đối tác để nhân viên không phải mở nhiều hệ thống rồi nối bằng tay.

Có thể theo dõi chất lượng bằng tỷ lệ sự kiện phân giải được, số xung đột mã đang mở, thời gian từ khi nhận sự kiện đến khi xác định đúng kiện và số kết quả phải điều chỉnh vì liên kết sai. Mỗi chỉ số cần quy định mẫu số, khoảng thời gian và cách loại bản gửi trùng. Tỷ lệ “có mã đối tác” không phản ánh đầy đủ khả năng theo dõi nếu các mã đó chưa gắn đúng đối tượng hoặc chưa có chứng cứ bàn giao.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng riêng `004812` để tìm kiện | Bỏ qua bên cấp; mã giống nhau ở hai đối tác làm chuyển nhầm trạng thái và COD | Sai: chọn kiện tạo gần nhất. Đúng: tra theo bên cấp, hệ thống, loại mã, phạm vi tài khoản và lần cấp cần thiết; thiếu ngữ cảnh thì giữ chờ |
| Chép “đã giao” của mã nhóm xuống mọi kiện | Nhầm quan hệ thành phần với nhận diện cùng đối tượng; đơn bị báo giao đủ dù thiếu kiện | Giữ sự kiện cấp nhóm; yêu cầu danh sách kiện và bằng chứng phù hợp trước khi xác nhận từng kiện |
| Ghi đè mã cũ khi thay nhãn | Chỉ giữ nhãn hiện tại; sự kiện gửi muộn không còn đường phân giải, trách nhiệm bị đứt | Lưu hai bản liên kết có hiệu lực và biên bản thay nhãn; dùng thời điểm xảy ra đáng tin cậy để chọn phiên bản |
| Mỗi bản gửi lại tạo một lần giao và cộng COD | Khóa chống trùng dựa trên lần nhận hoặc không có khóa; số tiền và số lần giao tăng giả | Giữ khóa nguồn của sự kiện và kết quả đã áp; bản gửi lại chỉ tăng thông tin lần nhận, không lặp tác động |
| Lấy trạng thái nhận sau ghi đè trạng thái hiện tại | Nhầm thời điểm nhận với trình tự nghiệp vụ; sự kiện offline kéo kiện đã giao về đang vận chuyển | Giữ hai mốc thời gian, kiểm tra điều kiện chuyển trạng thái; sự kiện cũ bổ sung lịch sử, điều chỉnh phải tham chiếu bản gốc |
| Đổi nghĩa vụ 120.000 VND thành 100.000 VND theo bảng kê | Gộp phải thu với đã thu; che mất khoản thiếu 20.000 VND và sai đối soát | Giữ nghĩa vụ đã duyệt, ghi riêng số thu và chênh lệch; chỉ điều chỉnh nghĩa vụ khi có quyết định đúng thẩm quyền |
| Chuyển bằng chứng và tiền sang kiện khác ngay khi sửa liên kết | Xem sửa mã như sửa toàn bộ nghiệp vụ; báo cáo cũ và sổ tiền mất dấu vết | Liệt kê sự kiện chịu ảnh hưởng, tạo phiên bản liên kết và hồ sơ điều chỉnh; giao bộ phận có thẩm quyền xử lý POD/COD, không sao chép tác động |

## Bài thực hành

Bốn bài dưới đây độc lập, dùng hàng thông thường, trơ, không nguy hại. Mã và số liệu chỉ phục vụ học tập; mọi tra cứu và thay nhãn đều trong phạm vi được phép. Không cộng dồn số tiền giữa các bài.

### Bài 1. Phân biệt phạm vi và giao một phần

Một đơn `DH-500` có hai kiện `K-A`, `K-B`. Mã nội địa tương ứng là `ND-A`, `ND-B`. Cả hai cùng thuộc hồ sơ quốc tế cấp nhóm `QT-X`. Đối tác `DV-Z` cấp `Z-001` cho `K-A` và `Z-002` cho `K-B`; các liên kết đều có chứng cứ và đang có hiệu lực. COD theo từng kiện đã giao là 50.000 VND cho `K-A`, 70.000 VND cho `K-B`.

Hệ thống nhận bốn dòng sau, cùng một ngày, cùng múi giờ:

1. Sự kiện `Z-E1` báo `QT-X` đã giao, nhưng không có danh sách kiện và không có bằng chứng giao cấp kiện.
2. Sự kiện `Z-E2` báo `Z-001` giao thành công, có lần giao và bằng chứng hợp lệ, thu 50.000 VND.
3. Đối tác gửi lại chính sự kiện `Z-E2` với cùng khóa và nội dung.
4. Sự kiện `Z-E3` báo `Z-002` giao chưa thành công, chưa thu tiền.

Không có đổi nhãn, sự kiện điều chỉnh hoặc bằng chứng giao khác. Quy tắc không cho dùng thông báo cấp nhóm thiếu chi tiết để xác nhận giao từng kiện.

**Đầu ra:** Lập bảng trạng thái hai kiện và đơn; tính tiền đã ghi nhận thu, tiền dự kiến của kiện chưa giao; chỉ ra dòng chờ xác minh và dòng gửi trùng; giải thích vì sao `QT-X` không thể làm khóa duy nhất cho lần giao hoặc COD.

### Bài 2. Trùng chuỗi mã và ranh giới đổi nhãn

Đơn `DH-600` gồm `K-C`, `K-D`, không COD. `DV-A` cấp mã `004812` cho `K-C` đến trước 10:00 và mã `A-778` từ 10:00; biên bản thay nhãn đã xác nhận, không có khoảng song song. `DV-B` dùng mã `004812` cho `K-D` suốt ngày. Mọi thời điểm cùng ngày, múi giờ `+07:00`; đồng hồ nguồn đáng tin.

| Sự kiện | Bên cấp, mã | Xảy ra / nhận | Nội dung |
|---|---|---|---|
| `X-1` | `DV-A`, `004812` | 09:59 / 10:05 | Quét nhận kiện có chứng cứ hợp lệ |
| `X-2` | `DV-A`, `004812` | 10:00 / 10:06 | Quét nhận theo mã đã hết hiệu lực |
| `X-3` | `DV-B`, `004812` | 10:01 / 10:02 | Quét nhận kiện có chứng cứ hợp lệ |
| `X-4` | Thiếu bên cấp, `004812` | 09:58 / 10:07 | Báo giao nhưng thiếu ngữ cảnh nguồn |

**Đầu ra:** Phân giải từng dòng về kiện hoặc hàng chờ kèm lý do; nêu cách giữ giá trị mã gốc và vì sao không dùng thời điểm nhận để chọn liên kết. Chỉ xét tính hợp lệ liên kết, không tự suy thêm lần giao từ quét nhận.

### Bài 3. Mất mạng, liên kết đến muộn và chống lặp tác động

Kiện `K-E`, mã nội địa `ND-E`, COD 0 VND, đã có quét nhận hợp lệ. Đối tác `DV-C` cấp mã `C-500` cho kiện từ 08:00; liên kết có chứng cứ nhưng đến 09:20 mới được nhập và xác nhận. Các giờ cùng ngày `+07:00`, thời gian nguồn đáng tin. Nhận các dòng theo thứ tự:

- 09:05: `C-E2`, xảy ra 09:00, mã `C-500`, giao thành công lần `LG-E1`, có POD hợp lệ.
- 09:06: gửi lại `C-E2` cùng nguồn, khóa và nội dung.
- 09:20: xác nhận liên kết, yêu cầu phân giải lại tập sự kiện đang chờ của `C-500`.
- 09:25: `C-E1`, xảy ra 08:30, mã `C-500`, đang vận chuyển, gửi bù sau mất kết nối.

Không có tranh chấp, đổi nhãn hay điều chỉnh kết quả giao.

**Đầu ra:** Lập bảng kết quả tại 09:05, 09:06, 09:20 và 09:25: liên kết đã biết chưa, sự kiện chờ/đã áp, trạng thái hiện tại, số lần giao. Viết hai tiêu chí Given–When–Then cho xử lý lại và sự kiện đến sai thứ tự.

### Bài 4. Sửa liên kết sau khi giao và đối soát

Đơn `DH-800` gồm hai kiện `K-F`, `K-G`, mỗi kiện có nghĩa vụ COD đã duyệt 80.000 VND. Cả hai đã bàn giao hợp lệ cho `DV-D`. Bảng kê gốc xác nhận `D-01` thuộc `K-F`, `D-02` thuộc `K-G`, nhưng bản liên kết nhập nội bộ bị đảo hai mã. Sự kiện duy nhất `D-E1` theo `D-01` có lần giao `LG-F1`, POD hợp lệ thể hiện kiện `K-F`, báo thu 70.000 VND; ban đầu hệ thống đã áp nhầm vào `K-G`. Dòng COD duy nhất `COD-F1` cũng tham chiếu `D-01`, xác nhận thu 70.000 VND; chưa có hạch toán cuối cùng, chưa có chứng cứ tiền chuyển về doanh nghiệp. `K-G` không có bằng chứng giao riêng.

Kho và đối tác đã xác nhận lỗi nhập; người có thẩm quyền chấp thuận sửa liên kết và mở quy trình điều chỉnh nghiệp vụ. Chính sách cho phép ghi nhận giao vật lý có POD nhưng gắn cờ thiếu thu. Không thay đổi nghĩa vụ COD, không có khoản thu hoặc điều chỉnh khác.

**Đầu ra:** Đề xuất trình tự điều chỉnh giữ được bản cũ; lập bảng kết quả sau khi hoàn tất điều chỉnh được duyệt cho hai kiện, đơn và COD; chỉ rõ khoản nào là thiếu thu của kiện đã giao, khoản nào mới là tiền dự kiến của kiện chưa giao. Viết ít nhất ba tiêu chí nghiệm thu bao gồm truy vết và không nhân đôi tiền.

<details>
<summary>Đáp án gợi ý bốn bài thực hành</summary>

**Bài 1.** Chỉ `K-A` giao thành công; `K-B` chưa giao thành công nên `DH-500` giao một phần. Đã ghi nhận thu **50.000 VND**, không phải 100.000 VND; **70.000 VND** là dự kiến thuộc kiện `K-B` khi giao, chưa phải thiếu thu của kiện đã giao. `Z-E1` giữ ở cấp nhóm để xác minh phạm vi/bằng chứng; dòng ba chỉ là bản gửi lại `Z-E2`. `QT-X` chứa hai kiện có kết quả khác nhau, nên không đủ phân biệt lần giao, POD và dòng COD; cần tham chiếu kiện cùng nghiệp vụ tương ứng.

**Bài 2.**

| Dòng | Kết quả phân giải | Vì sao |
|---|---|---|
| `X-1` | `K-C` | 09:59 nằm trước thời điểm kết thúc hiệu lực của mã cũ; nhận muộn không vô hiệu hóa quan sát |
| `X-2` | Chờ xác minh, không tự đổi sang mã mới | Đúng 10:00 đã ngoài khoảng hiệu lực `[từ, đến)` của mã cũ; cần chứng cứ sửa nguồn hoặc quy trình ngoại lệ được duyệt |
| `X-3` | `K-D` | Mã giống chuỗi nhưng bên cấp là `DV-B`, liên kết vẫn có hiệu lực |
| `X-4` | Chờ bổ sung ngữ cảnh nguồn | Thiếu bên cấp nên không đủ phân biệt hai không gian mã; không chọn theo đơn gần nhất |

Giữ `raw_value = 004812`, không bỏ số 0 đầu. Thời điểm nhận phục vụ theo dõi độ trễ; thời điểm xảy ra đã kiểm chứng mới dùng xét hiệu lực. `X-1` và `X-3` chỉ xác nhận quan sát nhận kiện theo điều kiện đã cho, không phải bằng chứng giao người nhận.

**Bài 3.**

| Mốc nhận | Kết quả xử lý | Trạng thái hiện tại và số lần giao |
|---|---|---|
| 09:05 | `C-E2` chờ liên kết; giữ POD và dữ liệu nguồn | Chưa xác nhận giao; chưa tạo lần giao từ sự kiện đang chờ |
| 09:06 | Ghi nhận gửi lại cùng khóa, không tạo bản tác động thứ hai | Giữ nguyên kết quả chờ và số lần giao |
| 09:20 | Liên kết đã xác nhận có hiệu lực từ 08:00; xử lý `C-E2` một lần về `K-E` | Đã giao; một lần `LG-E1`, COD 0 VND |
| 09:25 | `C-E1` hợp lệ về liên kết, thêm vào lịch sử lúc 08:30 | Vẫn đã giao; vẫn một lần giao, không lùi về đang vận chuyển |

- **Given** `C-E2` cùng bản gửi lại đang chờ và liên kết đã xác nhận có hiệu lực trước 09:00, **When** xử lý lại tập chờ hai lần, **Then** chỉ một kết quả giao `LG-E1`, một liên hệ POD, giữ khóa nguồn và phiên bản liên kết đã dùng. Chạy lại không được tạo tác động mới vì đó vẫn là cùng một sự kiện.
- **Given** `C-E2` đã xác nhận giao lúc 09:00, **When** nhận `C-E1` xảy ra 08:30, **Then** lưu quan sát cũ theo thời điểm xảy ra và giữ kết quả giao hiện tại. Thứ tự nhận không thay thế quy tắc chuyển trạng thái.

**Bài 4.** Đóng băng tác động phụ thuộc hai liên kết sai, giữ nguyên sự kiện/POD/dòng COD gốc; xác định `D-E1`, `LG-F1`, `COD-F1` và báo cáo bị ảnh hưởng. Tạo phiên bản liên kết sửa có hiệu lực theo chứng cứ, tham chiếu phiên bản cũ và quyết định duyệt. Thực hiện điều chỉnh thu hồi kết quả gắn nhầm `K-G`, ghi kết quả đúng cho `K-F` với cùng sự kiện gốc; bộ phận đối soát điều chỉnh phân bổ dòng COD một lần, không sao chép khoản thu. Chỉ coi hoàn tất sau khi các kết quả phụ thuộc đã được kiểm chứng.

| Đối tượng sau điều chỉnh | Kết quả |
|---|---|
| `K-F` | Giao vật lý thành công ở `LG-F1`; phải thu 80.000 VND, xác nhận thu 70.000 VND, thiếu 10.000 VND |
| `K-G` | Chưa xác nhận giao; 80.000 VND là tiền dự kiến khi giao, không ghi là thiếu thu của kiện đã giao |
| `DH-800` | Giao một phần, một trong hai kiện được xác nhận |
| Toàn bộ dòng tiền được cho | Chỉ một dòng thu 70.000 VND; chưa xác nhận doanh nghiệp đã nhận tiền; không lấy tổng nghĩa vụ 160.000 VND trừ 70.000 VND để gọi toàn bộ 90.000 VND là thiếu thu |

Ba tiêu chí nghiệm thu: (1) Từ kết quả mới tra được bản liên kết sai, bản sửa, người duyệt và tác động đã thu hồi vì cần giải thích báo cáo trước/sau. (2) Xử lý lại `D-E1` hoặc nhận lại `COD-F1` vẫn chỉ có một khoản thu 70.000 VND và một lần giao hợp lệ vì sửa mã không tạo giao dịch mới. (3) `K-G` không còn kết quả giao nhầm nhưng lịch sử điều chỉnh còn nguyên; chênh lệch 10.000 VND thuộc `K-F`, còn 80.000 VND của `K-G` theo dõi riêng, không tự xóa nghĩa vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã quốc tế chứa một kiện ở hiện tại vẫn không mặc nhiên là mã nhận diện riêng của kiện đó?
2. Cấp mã chặng cuối và nhận hàng vật lý khác nhau ở bằng chứng nào?
3. Khi nào hai lượt quét cùng mã và cùng trạng thái vẫn phải giữ như hai quan sát khác nhau?
4. Nếu mất thông tin múi giờ ở đúng khoảng đổi nhãn, có thể dùng giờ hệ thống nhận để tự xác nhận kiện không? Vì sao?
5. Tại sao sửa đúng liên kết mã chưa đủ để tuyên bố POD và COD cũ đã được điều chỉnh xong?
6. Bằng chứng giao hợp lệ và dòng COD khớp nghĩa vụ có đủ để kết luận doanh nghiệp đã nhận tiền chưa?

<details>
<summary>Đáp án gợi ý sáu câu hỏi tự kiểm tra</summary>

1. Không; phạm vi được xác định bởi loại hồ sơ và thỏa thuận nguồn, không bởi số thành phần ở một thời điểm. Hồ sơ nhóm có thể thêm/tách kiện, nên phải giữ quan hệ thành phần dù hiện chỉ có một kiện.
2. Cấp mã cần phản hồi có thẩm quyền nối mã tới đối tượng; nhận hàng cần chứng cứ bàn giao vật lý theo quy trình, như quét nhận và bảng kê xác nhận. Có mã chỉ chứng minh đã có hồ sơ, không chứng minh đối tác đã giữ kiện.
3. Khi chúng là hai sự kiện nguồn khác nhau, chẳng hạn quét ở hai điểm bàn giao hoặc hai lần giao khác nhau. Phải phân biệt chúng bằng ngữ cảnh và định danh sự kiện, thay vì loại trùng chỉ theo mã và trạng thái; bản gửi lại cùng sự kiện thì không lặp tác động.
4. Không. Thời điểm nhận chỉ cho biết lúc hệ thống biết tin, không xác định được bên nào giữ kiện tại lúc quét. Cần bổ sung múi giờ/chứng cứ đáng tin hoặc đưa vào hàng chờ, nếu không có thể chọn sai phiên bản liên kết.
5. Liên kết chỉ là đầu vào phân giải; các kết quả đã áp, báo cáo và phân bổ tiền có đời sống riêng. Phải liệt kê tác động và hoàn tất điều chỉnh đúng thẩm quyền, giữ dấu vết trước/sau thay vì tự chuyển toàn bộ hồ sơ khi sửa mã.
6. Chưa đủ. POD xác nhận kết quả giao theo điều kiện, còn bảng kê xác nhận số thu do nguồn báo cáo; cần chứng cứ chuyển/nhận tiền và đối chiếu tương ứng mới xác nhận tiền đã về doanh nghiệp. Tách các mốc giúp không đóng sớm nghĩa vụ đối soát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại mã được xác định rõ bên cấp, phạm vi tài khoản/hệ thống, loại đối tượng và quy tắc chuẩn hóa; số 0 đầu không bị mất.
- [ ] Quan hệ nhận diện cùng kiện được tách khỏi quan hệ thuộc nhóm; tra mã nhóm hiển thị được danh sách kiện và kết quả riêng.
- [ ] Thay nhãn lưu được mã cũ/mới, khoảng hiệu lực, thời điểm ghi nhận, lý do và chứng cứ xác nhận; kiểm thử đúng ranh giới kết thúc hiệu lực.
- [ ] Cấp mã không tự chuyển trách nhiệm giữ kiện; quét nhận và bàn giao phải đủ chứng cứ theo quy trình.
- [ ] Nhật ký giữ thời điểm xảy ra, thời điểm nhận, múi giờ, nguồn, mã nguồn và phiên bản liên kết đã dùng.
- [ ] Sự kiện chưa có liên kết hoặc có nhiều ứng viên đi vào hàng chờ có người phụ trách, dữ liệu cần bổ sung và tiêu chí đóng.
- [ ] Kiểm thử gửi lại sự kiện và xử lý lại sau bổ sung liên kết không tăng số lần giao, số kiện hoặc COD.
- [ ] Sự kiện offline đến muộn được ghi đúng lịch sử; trạng thái cũ không tự ghi đè giao thành công, thời gian không tin cậy được giữ xác minh.
- [ ] Giao một phần được tính từ phạm vi kiện và POD hợp lệ; thông báo giao cấp nhóm thiếu chi tiết không hoàn tất toàn đơn.
- [ ] COD tách nghĩa vụ, đã thu, chênh lệch và tiền doanh nghiệp đã nhận; tiền dự kiến của kiện chưa giao không bị gọi là thiếu thu.
- [ ] Sửa liên kết có phiên bản và danh sách tác động; POD/COD đã áp chỉ điều chỉnh theo thẩm quyền, truy được kết quả trước/sau.
- [ ] Quyền tra cứu/bằng chứng giới hạn theo vai trò; mã mới không xóa nguồn gốc hoặc trách nhiệm bàn giao, không lộ dữ liệu người nhận không cần thiết.

## Kết luận

Liên kết mã xuyên biên giới là quản lý **quan hệ định danh có nguồn, phạm vi và lịch sử**, không phải nối các chuỗi ký tự giống nhau. Thiết kế đúng giúp mỗi lượt quét, lần giao, bằng chứng giao hàng và dòng COD trở về đúng kiện, đúng chặng và đúng phiên bản liên kết. Khi chưa đủ chứng cứ, hệ thống phải thể hiện rõ điều chưa biết và giữ tác động cần xác minh, thay vì tạo một trạng thái trông có vẻ hoàn chỉnh nhưng sai trách nhiệm hoặc sai tiền.

## Tài liệu tham khảo

Các nguồn dưới đây để tra cứu chuẩn và thuật ngữ, không thay thế hợp đồng dữ liệu với đối tác. Liên kết về cổng chính thức khi đường dẫn tài liệu con có thể thay đổi; quy tắc COD và trạng thái trong bài là thiết kế minh họa, không phải yêu cầu bắt buộc của các chuẩn này.

- [GS1 — Cổng tiêu chuẩn chính thức](https://www.gs1.org/): Tra bộ chuẩn EPCIS/CBV về sự kiện quan sát, thời gian và ngữ cảnh; tham khảo cách phân biệt định danh đối tượng với sự kiện và quan hệ gom nhóm.
- [Universal Postal Union — UPU](https://www.upu.int/): Tìm mục Standards, chuẩn S10 về định danh bưu gửi và tài liệu trao đổi dữ liệu điện tử; dùng để đối chiếu loại mã bưu chính, không mặc định mọi mã đối tác đều theo S10.
- [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Tra các mô hình dữ liệu tham chiếu về vận tải đa phương thức và trao đổi thương mại; đối chiếu phạm vi tham chiếu hồ sơ vận chuyển, bên tham gia và hàng hóa với mã kiện trong trao đổi xuyên biên giới.
