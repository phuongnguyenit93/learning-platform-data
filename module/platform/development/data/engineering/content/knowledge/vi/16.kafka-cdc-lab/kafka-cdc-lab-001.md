# Định nghĩa khóa, vị trí log và phiên bản cho bộ thay đổi đơn hàng từ hai phân vùng

Trong một luồng CDC, một bản ghi có thể đồng thời mang danh tính đơn hàng, vị trí trong log và thông tin về phiên bản nghiệp vụ. Ba loại dữ liệu này trả lời ba câu hỏi khác nhau. Nhầm chúng với nhau có thể khiến một đơn hàng bị ghi đè bởi dữ liệu cũ, một bản xóa bị mất dấu hoặc một consumer đọc tiếp từ sai vị trí sau khi khởi động lại.

Bài thực hành sử dụng tình huống `phat-lai-cdc`: khôi phục đơn hàng ở ranh giới snapshot và log. Dữ liệu là bản ghi mô phỏng sau bước chuyển đổi từ nguồn, dùng để kiểm tra quy tắc xử lý. Nó không phải thông điệp Debezium nguyên bản và không đại diện cho schema cố định của một connector.

Mục tiêu của bài là định nghĩa chính xác khóa, địa chỉ bản ghi và thứ tự phiên bản, rồi sử dụng chúng để giải thích việc đọc lại trên hai phân vùng. Các thao tác chỉ được mô tả trên dữ kiện học tập; bài không báo cáo đã chạy Kafka, Debezium hoặc một chương trình xử lý.

## 1. Ba câu hỏi phải tách riêng

| Thành phần | Câu hỏi nó trả lời | Giá trị trong tình huống |
|---|---|---|
| Khóa nghiệp vụ | Đây là trạng thái của đơn hàng nào? | `order_id`, ví dụ O1 |
| Vị trí bản ghi | Đây là lần ghi nào trong phân vùng nguồn đang xét? | `(partition, offset)`, ví dụ `(0, 12)` |
| Phiên bản nghiệp vụ | Thay đổi này mới hay cũ so với trạng thái của chính đơn hàng đó? | `version`, ví dụ O1 phiên bản 4 |

Khóa O1 có thể xuất hiện ở nhiều offset do được cập nhật hoặc phát lại. Một offset cao hơn trong cùng phân vùng có thể chứa phiên bản nghiệp vụ thấp hơn. Và version của O1 không được dùng để kết luận O1 mới hơn hay cũ hơn O2.

Một pipeline cần giữ đủ cả ba loại thông tin. Khóa tổ chức state, vị trí log phục vụ truy vết và tiếp tục đọc, còn version bảo vệ ý nghĩa cập nhật theo đơn.

### 1.1. Những phép so sánh có và không có ý nghĩa

```text
Cùng phân vùng 0:
    offset 14 nằm sau offset 12 trong log minh họa.

Cùng đơn O1:
    version 4 mới hơn version 3 theo hợp đồng nghiệp vụ.

Khác phân vùng:
    không lấy offset 20 ở phân vùng 1 so với offset 14 ở phân vùng 0
    để kết luận thứ tự chung của hai sự kiện.

Khác đơn:
    không dùng O1 version 4 và O2 version 3
    để kết luận một đơn mới hơn đơn kia về thời gian nghiệp vụ.
```

Vị trí log cũng không phải đồng hồ. Dữ kiện không cung cấp timestamp để suy ra thời gian thực trôi qua hoặc thời điểm commit tại cơ sở dữ liệu nguồn. Không tự bổ sung các timestamp đó từ giá trị offset.

### 1.2. Tách vị trí Kafka với vị trí log tại nguồn CDC

Khi triển khai thực tế, một thông điệp CDC có thể còn mang metadata về vị trí thay đổi tại nguồn. Giá trị đó phục vụ một phạm vi khác với vị trí bản ghi trong topic Kafka.

Trong bài này, `partition` và `offset` là địa chỉ trong log mô phỏng mà consumer đọc. Chúng không được định nghĩa là số giao dịch nguồn, vị trí WAL/binlog hay version của đơn hàng. Không dùng một cột làm thay tất cả các loại tiến độ đó.

Khi ánh xạ thông điệp thật, cần ghi riêng metadata nguồn và metadata Kafka có thể quan sát được, rồi nêu rõ mỗi trường do thành phần nào cung cấp.

## 2. Dữ kiện của tình huống `phat-lai-cdc`

### 2.1. Snapshot trạng thái ban đầu

Bảng đơn hàng đang hoạt động ban đầu:

| `order_id` | `version` | `amount` |
|---|---:|---:|
| O1 | 2 | 100 |
| O2 | 1 | 60 |

Tổng ban đầu là `100 + 60 = 160`. Không có O3 trong snapshot này.

`amount` là số tiền trong một đơn vị chung của dữ liệu học tập; đề không chỉ định loại tiền. Bài không đổi đơn vị hoặc gán một tên loại tiền cụ thể.

Snapshot là trạng thái khởi đầu được cung cấp. Không suy ra rằng consumer đã đọc những offset trước 10 hoặc trước 20, vì đề không cung cấp lịch sử đó. Với lượt dựng lại của bài, các vị trí bắt đầu đọc được xác định là 10 ở phân vùng 0 và 20 ở phân vùng 1.

### 2.2. Bộ thay đổi cần đọc

Đọc theo thứ tự dòng trong bảng sau để đối chiếu thực hành. Số thứ tự dòng chỉ là nhãn của bài, không phải offset toàn cục của Kafka.

| Dòng | Partition | Offset | `order_id` | `version` | `op` | `amount` |
|---:|---:|---:|---|---:|---|---:|
| 1 | 0 | 10 | O1 | 2 | upsert | 100 |
| 2 | 1 | 20 | O2 | 2 | upsert | 75 |
| 3 | 0 | 11 | O1 | 3 | upsert | 120 |
| 4 | 1 | 21 | O3 | 1 | upsert | 40 |
| 5 | 0 | 12 | O1 | 4 | delete | — |
| 6 | 0 | 13 | O1 | — | tombstone | — |
| 7 | 0 | 14 | O1 | 3 | upsert | 120 |
| 8 | 1 | 22 | O2 | 3 | upsert | 90 |

Dấu `—` biểu thị trường không có giá trị theo dữ kiện, không phải số 0. Riêng tombstone ở dòng 6 có giá trị thông điệp rỗng; cột `op = tombstone` là cách bộ dữ liệu chuyển đổi mô tả loại bản ghi đó.

Các upsert mang **giá trị thay thế**, không phải phần tăng. O2 từ 60 sang 75 có nghĩa giá trị mới là 75, không phải `60 + 75 = 135`.

### 2.3. Các mốc phục hồi đã cho

Sau ba dòng đầu, lưu vị trí đọc kế tiếp:

```text
partition 0 -> 12
partition 1 -> 21
```

Sau đó ghi tiếp O3 và xóa O1, rồi dừng trước khi cập nhật vị trí đã lưu. Khi khởi động lại, bảng đích đã có hai thay đổi đó nhưng consumer vẫn đọc từ `(12, 21)` theo từng phân vùng.

Tình huống cố ý tạo việc đọc lại phần đã tác động lên bảng. Quy tắc version phải làm cho việc đó an toàn về trạng thái đơn hàng, kể cả khi tombstone và một upsert cũ xuất hiện sau bản xóa.

## 3. Định nghĩa khóa và state theo đơn hàng

### 3.1. Khóa nghiệp vụ của bộ dữ liệu

Trong tình huống này, dùng `order_id` làm khóa của đơn hàng. O1, O2 và O3 là ba danh tính khác nhau. Dữ kiện chỉ có một tập đơn hàng; không tự thêm tenant, nguồn thứ hai hay một cách ghép khóa khác vào phép tính.

Ở một hệ thống thật, phải kiểm tra phạm vi duy nhất của order ID. Nếu ID chỉ duy nhất trong tenant hoặc hệ thống nguồn, khóa đầy đủ có thể cần thêm namespace. Đó là phần phải ghi rõ khi ánh xạ dữ liệu thật, không phải giả định thay đổi bộ dữ liệu bài tập.

Khóa trong thông điệp và khóa trong payload sau chuyển đổi cần tương ứng theo hợp đồng. Nếu không còn khóa cho một tombstone, consumer không thể biết bản ghi rỗng đó thuộc đơn nào; phải giữ thông tin khóa khi lưu mẫu thật.

### 3.2. Tách bảng đang hoạt động khỏi nơi kiểm soát phiên bản

Chỉ lưu các đơn còn hoạt động là chưa đủ để xử lý một bản xóa có thể bị theo sau bởi dữ liệu cũ. Bài sử dụng hai góc nhìn logic:

```text
active_orders[order_id]:
    version, amount cho đơn đang hoạt động

version_control[order_id]:
    latest_version
    deleted
    nội dung hoặc dấu nhận diện cần để đối chiếu cùng version
```

Chúng có thể được hiện thực trong một bảng có cờ xóa hoặc nhiều cấu trúc phù hợp. Điều bắt buộc là giữ mốc version đã xóa khi hàng không còn nằm trong tập hoạt động.

Sau khi áp dụng O1 phiên bản 4 delete:

```text
active_orders:
    không có O1

version_control[O1]:
    latest_version = 4
    deleted = true
```

Khi O1 phiên bản 3 quay lại, phải so với mốc 4 này. Nếu chỉ kiểm tra “O1 không có trong active_orders” rồi insert, đơn đã xóa sẽ bị khôi phục sai.

### 3.3. Snapshot khởi tạo cả giá trị lẫn mốc phiên bản

Trạng thái kiểm soát khởi đầu:

| Khóa | Version đã biết | Trạng thái | Giá trị hoạt động |
|---|---:|---|---:|
| O1 | 2 | Đang hoạt động | 100 |
| O2 | 1 | Đang hoạt động | 60 |
| O3 | Chưa có | Chưa biết | — |

Vì snapshot đã có O1 phiên bản 2 bằng 100, dòng đầu không phải sự kiện cần cộng thêm 100. Nó là cùng phiên bản và cùng nội dung đã biết, nên được bỏ tác động lặp theo quy tắc đề.

Một snapshot không mang version sẽ không cung cấp đủ dữ kiện cho phép so sánh như trên nếu không có cơ chế khác. Bài được cung cấp version trong snapshot nên không cần tự xây một mốc thay thế từ offset.

## 4. Định nghĩa vị trí đọc trên hai phân vùng

### 4.1. Địa chỉ bản ghi

Trong phạm vi một topic/log của bài, địa chỉ là `(partition, offset)`. Khi lưu bằng chứng từ hệ thống thật, cần thêm danh tính nguồn/topic để tránh nhầm hai topic có cùng số partition và offset.

Bản ghi `(0, 10)` và `(1, 20)` là hai địa chỉ độc lập. Không tạo một biến `last_offset = max(10, 20)` để biểu diễn tiến độ của cả nguồn.

### 4.2. Vector vị trí đọc kế tiếp

Ký hiệu:

```text
N = (N0, N1)
N0: offset tiếp theo cần đọc ở partition 0
N1: offset tiếp theo cần đọc ở partition 1
```

Các offset trong fixture là dãy liên tiếp nhìn thấy được, nên sau khi giải quyết dòng tại offset 10 ở P0, vị trí kế tiếp của P0 là 11. P1 chưa được đọc nên vị trí của nó vẫn 20.

```text
Ban đầu:        N = (10, 20)
Sau dòng 1:     N = (11, 20)
Sau dòng 2:     N = (11, 21)
Sau dòng 3:     N = (12, 21)
```

Không áp công thức “số hàng = end - start” lên mọi nguồn thật nếu vị trí không liên tiếp hoặc cách đọc ẩn một số bản ghi. Với dữ kiện bài này, phép tăng từng offset được nêu rõ để đối chiếu.

### 4.3. Đã xử lý không đồng nghĩa đã lưu tiến độ

Cần phân biệt:

- Vị trí đọc/xử lý kế tiếp mà lượt đang chạy đã đạt.
- Vị trí được lưu bền vững để dùng khi khởi động lại.

Trong bài, sau dòng 5 lượt xử lý đã đi qua O3 và bản xóa O1. Tuy nhiên, vị trí **đã lưu** vẫn là `(12, 21)` vì chưa cập nhật sau mốc ba dòng đầu.

Đó là lý do khởi động lại đọc cả những bản ghi đã có tác động ở đích. Một thông điệp được bỏ tác động vì trùng hoặc cũ vẫn phải được đánh dấu đã giải quyết ở vị trí nguồn khi giao thức tiến độ cho phép; nếu không, consumer có thể mắc lại ở cùng offset mãi mãi.
## 5. Định nghĩa quy tắc phiên bản theo từng khóa

### 5.1. So với mốc cao nhất đã chấp nhận

Với bản ghi upsert hoặc delete có version hợp lệ, đối chiếu với `version_control` của chính `order_id` đó:

| Điều kiện | Quyết định |
|---|---|
| Chưa có mốc cho khóa | Áp dụng thay đổi hợp lệ, lưu version và nội dung/trạng thái |
| Version nhận lớn hơn mốc đã biết | Áp dụng giá trị thay thế hoặc bản xóa, nâng mốc version |
| Version bằng nhau, cùng nội dung nghiệp vụ | Bỏ tác động lặp; trạng thái giữ nguyên |
| Version bằng nhau, nội dung khác nhau | Báo xung đột theo hợp đồng, không âm thầm ghi đè |
| Version thấp hơn mốc đã biết | Bỏ tác động vì dữ liệu cũ; không hạ mốc version |

Nội dung so sánh cần bao gồm hành động/trạng thái có ý nghĩa. Một delete và một upsert cùng version không phải cùng nội dung chỉ vì chúng có cùng order ID. Metadata lần giao, như offset mới hoặc trace ID mới, không tự biến một trạng thái giống nhau thành cập nhật nghiệp vụ mới.

Trong bài, version là số nghiệp vụ tăng theo đơn. Không tạo version bằng cách lấy offset, lấy số dòng hoặc gán timestamp xử lý.

### 5.2. Upsert là đặt lại giá trị

Khi O2 phiên bản 2 bằng 75 thay phiên bản 1 bằng 60:

```text
Giá trị hoạt động cũ: 60
Giá trị hoạt động mới: 75
Nếu duy trì tổng tăng dần, phần thay đổi là: 75 - 60 = 15
```

Tổng từ 160 lên 175, không lên 235. Khi O1 đổi 100 thành 120, phần thay đổi của tổng là 20, không phải 120.

Cách đơn giản để đối chiếu bài tập là tính lại tổng từ các hàng còn hoạt động sau mỗi dòng. Nếu hiện thực tổng tăng dần, việc cập nhật hàng, mốc version và tổng cần nằm trong ranh giới nhất quán phù hợp.

Lặp lại một delete đã áp dụng không được trừ tiền lần nữa. Quy tắc cùng version và cùng nội dung giúp lần đọc lại bản xóa trở thành thao tác không đổi trạng thái.

### 5.3. Cập nhật thay thế khác chuỗi delta bắt buộc

Bộ dữ liệu cho upsert là ảnh giá trị thay thế. Việc so phiên bản giúp giữ giá trị mới có thẩm quyền theo hợp đồng này.

Nếu dữ liệu thật chỉ mang delta, hoặc bước sau bắt buộc áp dụng mọi bước trước, chỉ giữ version lớn nhất có thể chưa đủ. Phải có quy tắc xử lý khoảng trống, thứ tự và khả năng tái dựng tương ứng.

Không thêm điều kiện “version phải đúng bằng mốc cộng 1” vào bài nếu đề chỉ yêu cầu so sánh lớn/bằng/nhỏ và giá trị thay thế. Tuy nhiên, trong dữ liệu thật cần ghi rõ nguồn có cho phép bỏ qua một số version trong luồng hay không.

### 5.4. Bản ghi không có version

Tombstone của fixture là một trường hợp được định nghĩa riêng. Một upsert hoặc delete không có version không tự trở thành hợp lệ chỉ vì tombstone không có trường đó.

Nếu thiếu dữ kiện bắt buộc ở bản ghi thực, không gán version 0 hoặc lấy offset để bù vào. Cần một nhánh lỗi với thông tin nguồn và quy tắc tiến độ rõ ràng. Nếu cùng version khác payload, phải báo xung đột; cách dừng hoặc chuyển sang xử lý ngoại lệ cần bảo vệ bản ghi trước khi tiến nguồn theo chính sách đã chọn.

Không có xung đột cùng version khác nội dung trong tám dòng đã cho. Không tự sửa dữ liệu bài để tạo thêm trường hợp đó vào kết quả chính.

## 6. Delete và tombstone không phải cùng một quyết định

### 6.1. Delete chứa mốc xóa có thể so sánh

Dòng `(0, 12)` là O1 phiên bản 4 delete. Sau khi áp dụng:

```text
O1 không còn trong bảng hoạt động.
Mốc kiểm soát O1 vẫn là version 4, trạng thái deleted.
```

Không thay `amount` rỗng bằng số 0 rồi giữ O1 như một đơn hoạt động bình thường. Một đơn bị xóa và một đơn hoạt động có giá trị bằng 0 có ý nghĩa khác nhau.

Trong snapshot ban đầu, O1 có version 2. Trước delete, O1 đã lên version 3 bằng 120. Bản xóa version 4 mới hơn cả hai mốc đó.

### 6.2. Tombstone không cung cấp version nghiệp vụ mới

Dòng `(0, 13)` là tombstone cho O1, có value thông điệp rỗng. Với hợp đồng của tình huống, nó không làm mất mốc xóa version 4.

Điểm quan trọng khi xử lý là đọc khóa của bản ghi rỗng, nhận diện đúng loại bản ghi và không chạy nhánh upsert/delete cần version như thể value là một object đầy đủ.

Trong mô hình chuyển đổi của bài:

```text
tombstone O1:
    không thêm đơn vào bảng hoạt động
    không xóa version_control[O1]
    không phát sinh một version mới
    giải quyết vị trí log theo giao thức tiến độ
```

Một chuỗi ký tự `"null"`, một object JSON có trường `amount: null` và value thông điệp rỗng không được tự coi là cùng biểu diễn. Khi thu mẫu thật cần ghi rõ byte/value đã quan sát và phép chuyển đổi nào tạo dòng chuẩn hóa.

### 6.3. Upsert cũ sau tombstone

Dòng `(0, 14)` mang O1 version 3 upsert bằng 120. Offset 14 lớn hơn offset 12, nhưng version 3 nhỏ hơn mốc xóa 4.

Quyết định đúng:

```text
So sánh: incoming 3 < stored 4
Hành động: bỏ tác động của dữ liệu cũ
O1: tiếp tục không hoạt động
Mốc kiểm soát: giữ deleted version 4
```

Offset cao hơn chứng minh đây là lần ghi sau trong partition 0 của fixture. Nó không làm payload nghiệp vụ cũ trở thành phiên bản mới hơn.

Bài không có upsert version lớn hơn 4 của O1 nên không kết luận gì về việc tái tạo đơn bằng một phiên bản mới hợp lệ. Điều cần bảo vệ ở đây là lượt cũ version 3 không được khôi phục đơn sau bản xóa version 4.

### 6.4. Thời hạn giữ mốc xóa

Nếu xóa mốc version 4 trước khi phát lại version 3, hệ thống có thể không còn đủ thông tin để từ chối bản cũ. Tombstone trong log không phải bằng chứng cho phép dọn mọi state kiểm soát phiên bản ngay lập tức.

Thiết kế thực cần khớp thời hạn giữ marker với phạm vi replay, nguồn dữ liệu còn có thể xuất hiện và khả năng dựng lại từ snapshot/log. Nếu chỉ giữ marker có thời hạn, phải công bố giới hạn đó và có đường bảo vệ lịch sử tương ứng.

Trong phạm vi bài thực hành, giữ mốc xóa 4 cho O1 xuyên suốt lần dừng, khởi động lại và đối chiếu cuối. Không thêm TTL khiến marker biến mất giữa các bước.

## 7. Hợp đồng bản ghi chuẩn hóa

Có thể viết ý định của dữ liệu sau chuyển đổi như sau:

```text
NormalizedChange:
    origin:
        source/topic identity
        partition
        offset
    key:
        order_id
    kind:
        UPSERT | DELETE | TOMBSTONE
    business:
        version, bắt buộc với UPSERT/DELETE trong bài
        amount, bắt buộc với UPSERT trong bài
```

Với tombstone, `order_id` phải còn lấy được từ key; không tạo business object giả với version bằng 0. Với delete, mốc version được giữ dù không có amount hoạt động.

Các trạng thái `ACTIVE`, `DELETED` hoặc tên kind viết hoa trong mô hình là cách mô tả, không yêu cầu connector gửi đúng các chuỗi đó. `upsert`, `delete`, `tombstone` là các giá trị chuẩn hóa mà fixture đã cung cấp.

### 7.1. Mã giả quyết định nghiệp vụ

```text
apply(change, stored_state):
    validate_key_and_origin(change)

    if change.kind == TOMBSTONE:
        preserve_business_version_marker(change.key)
        return HANDLED_WITHOUT_BUSINESS_CHANGE

    require_business_version(change)
    if change.kind == UPSERT:
        require_replacement_amount(change)

    current = version_control.lookup(change.key)

    if current exists and change.version < current.version:
        return STALE_IGNORED

    if current exists and change.version == current.version:
        if same_business_state(current, change):
            return DUPLICATE_IGNORED
        return VERSION_CONFLICT

    if change.kind == UPSERT:
        replace_active_order_and_version_marker_consistently(change)
    else if change.kind == DELETE:
        remove_active_order_and_preserve_delete_version_consistently(change)
    else:
        return UNSUPPORTED_KIND

    return APPLIED
```

`consistently` là yêu cầu cần hiện thực bằng giao dịch hoặc giao thức phù hợp. Nó không phải một API bảo đảm tự có. Nhánh xung đột cần báo và đi theo quy trình lỗi; không coi `VERSION_CONFLICT` là thành công rồi bỏ mọi bằng chứng.

Việc tiến vị trí nguồn diễn ra sau khi kết quả đã được bảo vệ theo thiết kế. Mã giả không tự cung cấp commit offset, checkpoint hay giao dịch liên kết broker với database.

## 8. Chuẩn bị phần thực hành trước khi xem đối chiếu

Từ snapshot và tám dòng fixture, hãy tự tạo bảng theo từng dòng với các cột:

```text
dòng, địa chỉ bản ghi, khóa
version trước, version nhận, quyết định và lý do
trạng thái O1/O2/O3 sau xử lý
tổng bảng hoạt động
vị trí đọc kế tiếp N0/N1
vị trí đã lưu nếu tới mốc cần lưu
```

Thực hiện ba lượt riêng:

1. Lượt liên tục từ snapshot, xử lý đủ tám dòng theo thứ tự đã cho.
2. Lượt gián đoạn: lưu `(12, 21)` sau ba dòng; ghi O3 và xóa O1, rồi dừng trước khi lưu tiến độ mới; khởi động lại đúng điểm đã lưu.
3. Lượt dựng lại độc lập từ snapshot ban đầu, state kiểm soát khởi tạo lại đúng snapshot và đọc toàn bộ fixture.

Lượt thứ ba không dùng lại bảng đích đang có từ lượt hai rồi gọi đó là “dựng lại sạch”. Nó phải có trạng thái khởi đầu và tiến độ được xác định riêng, để kết quả có thể so sánh.

Không thực hiện reset offset hoặc xóa state trên một môi trường đang phục vụ chỉ để minh họa bài. Có thể làm bằng bảng tính tay, mã mô phỏng trong môi trường thử hoặc một hệ thực hành có dữ liệu và đích cách ly.

Phần dưới là tự đối chiếu cho các lượt này; hãy hoàn thành bảng trước khi sử dụng nó để kiểm tra kết quả của mình.
## 9. Tự đối chiếu lượt chạy liên tục

Ký hiệu trong bảng:

- `v/a`: đơn hoạt động ở version `v`, amount `a`.
- `D4`: đơn không còn hoạt động nhưng nơi kiểm soát vẫn giữ dấu xóa version 4.
- `—`: chưa có trạng thái cho khóa.
- `N = (N0, N1)`: vị trí đọc kế tiếp sau khi giải quyết dòng, chưa tự có nghĩa đã commit/lưu bền vững.

| Dòng | Địa chỉ | Quyết định và lý do | O1 | O2 | O3 | Tổng hoạt động | N sau dòng |
|---:|---|---|---|---|---|---:|---|
| Khởi đầu | — | Nạp snapshot và mốc version | 2/100 | 1/60 | — | 160 | (10, 20) |
| 1 | P0:10 | Bỏ tác động lặp: O1 cùng version 2 và amount 100 | 2/100 | 1/60 | — | 160 | (11, 20) |
| 2 | P1:20 | Áp dụng: O2 version 2 lớn hơn 1, thay 60 bằng 75 | 2/100 | 2/75 | — | 175 | (11, 21) |
| 3 | P0:11 | Áp dụng: O1 version 3 lớn hơn 2, thay 100 bằng 120 | 3/120 | 2/75 | — | 195 | (12, 21) |
| 4 | P1:21 | Áp dụng: O3 chưa có mốc, thêm version 1 bằng 40 | 3/120 | 2/75 | 1/40 | 235 | (12, 22) |
| 5 | P0:12 | Áp dụng: xóa O1 với version 4 lớn hơn 3; giữ D4 | D4 | 2/75 | 1/40 | 115 | (13, 22) |
| 6 | P0:13 | Xử lý tombstone, không đổi mốc xóa nghiệp vụ | D4 | 2/75 | 1/40 | 115 | (14, 22) |
| 7 | P0:14 | Bỏ dữ liệu cũ: O1 version 3 nhỏ hơn mốc xóa 4 | D4 | 2/75 | 1/40 | 115 | (15, 22) |
| 8 | P1:22 | Áp dụng: O2 version 3 lớn hơn 2, thay 75 bằng 90 | D4 | 3/90 | 1/40 | 130 | (15, 23) |

Sau ba dòng đầu, trạng thái O1 bằng 120 và O2 bằng 75 cho tổng 195, đúng mốc đề đã cung cấp. Tại đây lưu vị trí `(12, 21)` theo từng phân vùng.

Sau dòng 5, bảng hoạt động chỉ còn O2 và O3, tổng `75 + 40 = 115`. O1 có marker xóa D4, không phải một hàng amount 0 trong tập hoạt động.

Dòng 6 và dòng 7 đều không đổi tổng, nhưng lý do khác nhau. Dòng 6 là một tombstone không cung cấp version mới; dòng 7 có version 3 và bị từ chối tác động vì thấp hơn mốc xóa 4. Vị trí đọc vẫn tiến qua cả hai dòng.

### 9.1. Kiểm tra tổng bằng phần chênh lệch

Có thể đối chiếu phép cập nhật thay thế bằng chuỗi sau:

```text
Snapshot:                   160
Dòng 1: cùng trạng thái       +0 -> 160
Dòng 2: O2 60 -> 75          +15 -> 175
Dòng 3: O1 100 -> 120        +20 -> 195
Dòng 4: thêm O3 40           +40 -> 235
Dòng 5: xóa O1 120          -120 -> 115
Dòng 6: tombstone             +0 -> 115
Dòng 7: dữ liệu cũ            +0 -> 115
Dòng 8: O2 75 -> 90          +15 -> 130
```

Đây là cách giải thích số học của trạng thái thay thế, không có nghĩa mọi thông điệp nguồn vốn chứa delta. Các delta trong bảng được suy ra từ giá trị cũ và mới mà state kiểm soát.

### 9.2. Phân loại các quyết định

Trong lượt liên tục, tám dòng gồm:

```text
4 upsert được áp dụng: dòng 2, 3, 4, 8
1 delete được áp dụng: dòng 5
1 lần cùng version và nội dung: dòng 1
1 tombstone không đổi mốc nghiệp vụ: dòng 6
1 bản cũ thấp version bị bỏ tác động: dòng 7
```

Không có xung đột cùng version khác nội dung trong fixture. Tombstone không được tính như một upsert version 0. Dòng 7 không phải bản sao cùng version của state hiện tại; nó là dữ liệu cũ hơn state xóa đã giữ.

## 10. Tự đối chiếu lượt dừng và khởi động lại

### 10.1. Mốc đã lưu và trạng thái đích có thể khác về độ mới

Sau dòng 3, đã lưu `C = (12, 21)`. Ký hiệu C để phân biệt vị trí bền vững dùng khi khởi động với N mà lượt xử lý đã đạt.

Sau đó xử lý dòng 4 và 5 rồi dừng trước khi cập nhật C:

| Mốc | O1 | O2 | O3 | Tổng | N đã xử lý tới | C đã lưu |
|---|---|---|---|---:|---|---|
| Sau dòng 3 | 3/120 | 2/75 | — | 195 | (12, 21) | (12, 21) |
| Sau ghi dòng 4 | 3/120 | 2/75 | 1/40 | 235 | (12, 22) | (12, 21) |
| Sau ghi dòng 5, trước dừng | D4 | 2/75 | 1/40 | 115 | (13, 22) | (12, 21) |

Bảng giả định đúng tình huống: dữ liệu O3 và trạng thái xóa O1 đã được ghi, nhưng tiến độ đọc mới chưa được lưu. Marker O1 version 4 cần được giữ bền vững cùng trạng thái đã xóa, không chỉ tồn tại trong RAM rồi mất khi dừng.

Không lấy N chưa lưu từ một log ứng dụng để tự thay cho C khi khởi động lại. Tiến độ dùng để phục hồi phải là ranh giới có thẩm quyền theo giao thức của hệ thống.

### 10.2. Phần được đọc lại

Khởi động lại từ:

```text
P0 -> 12
P1 -> 21
```

Các bản ghi còn nằm trong phạm vi cần đọc của fixture là P0 offset 12, 13, 14 và P1 offset 21, 22. Để tự đối chiếu, tiếp tục dùng thứ tự dòng gốc trong tập con đó: dòng 4, 5, 6, 7, 8.

Trạng thái đích lúc bắt đầu lại đã là O1 D4, O2 version 2 bằng 75 và O3 version 1 bằng 40. Không nạp lại snapshot ban đầu lên trên bảng này trong lượt khởi động lại được mô tả.

### 10.3. Bảng sau từng dòng đọc lại

| Dòng gốc đọc lại | Địa chỉ | Quyết định và lý do | O1 | O2 | O3 | Tổng | N của lượt mới |
|---:|---|---|---|---|---|---:|---|
| Trước đọc lại | — | Giữ đích đã ghi và mốc xóa D4; dùng C để bắt đầu | D4 | 2/75 | 1/40 | 115 | (12, 21) |
| 4 | P1:21 | Bỏ tác động lặp: O3 cùng version 1 và amount 40 | D4 | 2/75 | 1/40 | 115 | (12, 22) |
| 5 | P0:12 | Bỏ tác động lặp: O1 đã deleted ở version 4 | D4 | 2/75 | 1/40 | 115 | (13, 22) |
| 6 | P0:13 | Tombstone không làm mất marker D4 | D4 | 2/75 | 1/40 | 115 | (14, 22) |
| 7 | P0:14 | Bỏ version 3 vì thấp hơn mốc xóa 4 | D4 | 2/75 | 1/40 | 115 | (15, 22) |
| 8 | P1:22 | Áp dụng O2 version 3, thay 75 bằng 90 | D4 | 3/90 | 1/40 | 130 | (15, 23) |

Hai dòng đã tác động trước khi dừng được xử lý lại mà không tạo tác động thêm. Delete lặp không trừ lần nữa; upsert O3 lặp không cộng thêm 40. Dòng cũ O1 không thể khôi phục đơn vì marker 4 vẫn tồn tại.

Sau khi hoàn tất và lưu tiến độ cuối thành công theo giao thức, C trở thành `(15, 23)`. Nếu dừng tiếp trước khi lưu C, việc đọc lại có thể còn xảy ra; quy tắc theo khóa vẫn phải bảo vệ trạng thái.

### 10.4. Ranh giới nhất quán vẫn cần khi hiện thực

Kết quả bài tập dựa vào state kiểm soát đúng và còn tồn tại sau dừng. Nếu ứng dụng xóa hàng O1 rồi lỗi trước khi lưu marker D4, nó có thể mất khả năng chống phiên bản cũ. Nếu lưu marker mới trước khi giá trị hoạt động được thay đúng rồi coi là hoàn tất, lần đọc lại có thể bị bỏ qua trong khi giá trị đích còn sai.

Vì vậy, cập nhật hàng hoạt động và marker cần một giao dịch hoặc giao thức nhất quán phù hợp. Việc tiến nguồn cần phối hợp với đầu ra, hoặc chấp nhận đọc lại với cơ chế đích có thể xử lý lặp an toàn.

Một cache version trong bộ nhớ có thể tăng tốc, nhưng không được là nguồn duy nhất của mốc xóa nếu khởi động lại dựa vào dữ liệu đích đã ghi. Khi cache trống, phải tìm lại được trạng thái có thẩm quyền.

## 11. Tự đối chiếu lượt dựng lại từ snapshot ban đầu

Lượt dựng lại độc lập bắt đầu bằng đúng hai hàng snapshot, marker O1 version 2 và O2 version 1, không có marker O3, cùng vị trí bắt đầu `(10, 20)`.

Đọc lại toàn bộ tám dòng theo thứ tự đã cho tạo đúng bảng ở mục 9. Sau cùng:

| Khóa | Version kiểm soát | Trạng thái | Amount trong bảng hoạt động |
|---|---:|---|---:|
| O1 | 4 | Đã xóa | Không có hàng hoạt động |
| O2 | 3 | Đang hoạt động | 90 |
| O3 | 1 | Đang hoạt động | 40 |

Ba đường thực hành phải hội tụ:

| Lượt | Trạng thái cuối | Tổng hoạt động | Vị trí đọc kế tiếp |
|---|---|---:|---|
| Liên tục | O1 D4; O2 3/90; O3 1/40 | 130 | (15, 23) |
| Dừng rồi đọc lại | O1 D4; O2 3/90; O3 1/40 | 130 | (15, 23) |
| Dựng lại từ snapshot | O1 D4; O2 3/90; O3 1/40 | 130 | (15, 23) |

Chỉ so tổng 130 chưa đủ. Hai lỗi có thể bù nhau về tổng; cần kiểm tra cả trạng thái từng khóa, version đã xóa và vector tiến độ. O1 không có trong bảng hoạt động nhưng vẫn phải có bằng chứng kiểm soát D4.

Việc dựng lại này có nghĩa theo snapshot và log đã được đề xác định. Trong môi trường thật, snapshot và điểm bắt đầu log cần một giao thức lấy dữ liệu nhất quán; không tự chụp bảng ở một thời điểm rồi chọn offset gần đó theo phỏng đoán.

## 12. Vị trí cuối log và độ trễ theo phân vùng

Bản ghi cuối nhìn thấy trong fixture là offset 14 ở P0 và 22 ở P1. Vị trí đọc kế tiếp sau toàn bộ fixture là 15 và 23.

Nếu đây cũng là các vị trí cuối log theo quy ước **điểm tiếp theo sau dữ liệu cuối**, ký hiệu:

```text
E0 = 15
E1 = 23
N0 = 15
N1 = 23
```

Độ trễ vị trí tương ứng:

```text
lag_P0 = E0 - N0 = 15 - 15 = 0
lag_P1 = E1 - N1 = 23 - 23 = 0
```

Kết luận bằng 0 cần điều kiện đề đã nêu: không có dữ liệu sau các mốc cuối đó. Không tuyên bố consumer đã bắt kịp một log thật đang tiếp tục được ghi chỉ vì đã đọc hết tám dòng của bản mẫu.

Cũng cần phân biệt N đã xử lý với C đã commit khi chọn loại lag muốn báo cáo. Nếu đích đã đúng nhưng C vẫn cũ, lag theo tiến độ đã lưu chưa về 0. Nếu client đã fetch hết nhưng sink chưa ghi, lag theo fetch có thể về 0 trong khi dữ liệu đích chưa hoàn tất.

Lag offset không phải độ trễ thời gian tính bằng giây. Bộ dữ liệu không có timestamp để tính thời gian sự kiện tới bảng đích. Không lấy `15 + 23` làm một offset toàn cục hay dùng phép cộng đó để so trực tiếp với một bản ghi ở phân vùng khác.
## 13. Ánh xạ một thông điệp Debezium thật khi thực hành

Khi thực hành Debezium trong môi trường thử, lưu một thông điệp thật cùng key, value và metadata Kafka mà công cụ đọc cung cấp. Ghi rõ connector, phiên bản, bộ chuyển đổi/serializer và các bước biến đổi liên quan để người khác hiểu biểu diễn đang xem.

Một bản ghi sau chuyển đổi thành sáu cột CSV không đủ để chứng minh thông điệp nguồn ban đầu có cùng schema. Cần chỉ ra đường đi từ từng trường hoặc metadata đã quan sát tới mô hình chuẩn hóa.

### 13.1. Bảng ánh xạ cần nộp

| Trường chuẩn hóa | Bằng chứng phải chỉ rõ ở mẫu thật | Câu hỏi kiểm tra |
|---|---|---|
| `order_id` | Trường key và/hoặc dữ liệu bản ghi được dùng làm danh tính | Với value rỗng còn lấy được khóa không? |
| `partition` | Metadata partition của bản ghi Kafka quan sát được | Đây có đúng là partition Kafka, không phải trường nghiệp vụ tự khai? |
| `offset` | Metadata offset trên đúng topic/partition | Có giữ topic/nguồn để truy vết không? |
| `version` | Trường phiên bản nghiệp vụ có thẩm quyền của đơn, nếu nguồn cung cấp | Nó tăng trong phạm vi khóa nào, có sẵn cho delete không? |
| `op` | Biểu diễn thay đổi thực tế và quy tắc đổi sang upsert/delete/tombstone | Nhánh value rỗng có được nhận diện riêng không? |
| `amount` | Trường giá trị nghiệp vụ và quy tắc kiểu/đơn vị | Đây là giá trị thay thế, delta hay một biểu diễn khác? |
| Metadata log nguồn | Trường nguồn được mẫu thật cung cấp, nếu có | Nó phục vụ phạm vi nào và khác offset Kafka ra sao? |

Ở cột bằng chứng, ghi đường dẫn trường hoặc loại metadata thực sự đã quan sát, không chỉ viết “lấy từ CDC”. Nếu mẫu thật không có `version` nghiệp vụ như fixture, hãy ghi rõ thiếu điều kiện này và cách nguồn/thiết kế cần cung cấp nó. Không đổi tên offset thành version để lấp chỗ trống.

Một mẫu upsert có thể chưa chứng minh được cách ánh xạ delete hoặc tombstone. Đối với loại chưa quan sát, đánh dấu chưa có bằng chứng và thu thêm mẫu phù hợp khi thực hiện phần đó của thực hành; không dựng một thông điệp giả rồi gọi là thông điệp thật đã ghi nhận.

### 13.2. Lưu raw cùng kết quả chuẩn hóa

Bằng chứng thực hành nên tách:

```text
Mẫu gốc đã quan sát:
    key, value, metadata topic/partition/offset
    thông tin phiên bản và biến đổi của môi trường thử

Kết quả chuẩn hóa:
    order_id, business version, kind, replacement amount
    nguồn của từng trường và cách xử lý null/value rỗng
```

Nếu công cụ hiển thị value sau giải mã, cần nói rõ đó là biểu diễn đã giải mã. Với payload rỗng, giữ bằng chứng rằng không có value; không để thao tác xuất dữ liệu tự biến nó thành chuỗi `"null"` mà không ghi chú.

Dữ liệu mẫu nên thuộc môi trường thử, với thông tin nhạy cảm được quản lý phù hợp. Bằng chứng không cần chứa credential hoặc cấu hình bí mật kết nối broker.

### 13.3. Kiểm tra hợp đồng trước khi chạy mô hình phiên bản

Mô hình trong bài cần version nghiệp vụ cùng khóa, nội dung thay thế cho upsert và mốc version trên delete. Nếu nguồn thật khác các điều kiện đó, cần định nghĩa lại adapter hoặc mô hình cập nhật trước khi dùng quy tắc bài.

Một connector có thể cung cấp nhiều metadata hữu ích, nhưng việc có metadata không tự tạo ra trường phiên bản nghiệp vụ với mọi tính chất mà fixture yêu cầu. Phải chứng minh ý nghĩa và phạm vi của trường được chọn.

## 14. Bài tập củng cố

Các câu hỏi dưới đây dùng đúng dữ kiện `phat-lai-cdc`. Câu hỏi tình huống tổng quát được ghi rõ và không thêm dòng vào fixture.

### Bài 1: Phân loại trường

Với dòng P0 offset 14 của O1 version 3, chỉ ra khóa nghiệp vụ, địa chỉ bản ghi và version. Vì sao offset 14 không cho phép khôi phục O1 sau bản xóa P0 offset 12?

### Bài 2: Đọc vị trí kế tiếp

Sau ba dòng đầu, vì sao vị trí cần lưu là P0 12 và P1 21? Chúng có nghĩa là “bản ghi cuối đã xử lý” hay “bản ghi tiếp theo cần đọc”? Nếu lấy số lớn nhất 21 cho cả hai phân vùng, thông tin gì bị mất?

### Bài 3: Upsert thay thế

Tính tổng sau dòng 2 và dòng 3. Giải thích vì sao không cộng trực tiếp amount mới vào tổng cũ. Khi xử lý lại dòng O3 version 1 bằng 40 sau khởi động, vì sao không tăng tổng thêm 40?

### Bài 4: Mốc xóa và tombstone

Sau dòng 5 và dòng 6, bảng hoạt động và nơi kiểm soát phiên bản của O1 chứa gì? Nêu sự khác nhau giữa amount trống của delete, value rỗng của tombstone và một đơn hoạt động có amount bằng 0.

### Bài 5: Ranh giới dừng

Ở thời điểm dừng sau ghi O3 và xóa O1, ghi N đã xử lý, C đã lưu và tổng bảng hoạt động. Sau khởi động, liệt kê các dòng gốc được đọc lại theo thứ tự thực hành và quyết định cho hai dòng đã có tác động.

### Bài 6: Kết quả cuối và lag

Nêu trạng thái cuối từng khóa, tổng và vector vị trí đọc kế tiếp. Trong điều kiện nào có thể kết luận lag từng phân vùng bằng 0? Lag offset có chứng minh độ trễ thời gian bằng 0 không?

### Bài 7: Cùng version khác nội dung

Tình huống tổng quát độc lập: một khóa nhận cùng version nhưng amount hoặc hành động khác với state đã biết. Có được âm thầm lấy bản đến sau không? Cần giữ bằng chứng gì trước khi quyết định tiến nguồn theo chính sách lỗi?

### Bài 8: Đọc lại từ snapshot

Lượt dựng lại độc lập phải bắt đầu bằng những hàng, marker và vị trí nào? Vì sao giữ nguyên bảng sau lần khởi động lại rồi đọc lại từ đầu không phải cùng phép thử với dựng lại từ snapshot ban đầu?

### Bài 9: Mẫu thật và trường chưa có

Mẫu Debezium thật của môi trường thử không có trường version nghiệp vụ đã được xác định. Có thể lấy offset Kafka để thay mà vẫn tuyên bố đã hiện thực đúng hợp đồng của fixture không? Bảng ánh xạ cần ghi nhận điều gì?

## 15. Tự đối chiếu phần củng cố

**Bài 1.** Khóa là O1; địa chỉ là P0:14 trong topic/log đang xét; version là 3. Mốc kiểm soát đã là deleted version 4. Offset cao hơn chỉ biểu thị vị trí ghi sau trong cùng partition, không nâng version 3 thành trạng thái mới hơn version 4.

**Bài 2.** P0 đã xử lý offset 10 và 11 nên cần đọc tiếp 12; P1 đã xử lý 20 nên cần đọc tiếp 21. Đây là vị trí tiếp theo. Một số đơn lẻ 21 không biểu diễn tiến độ riêng của P0 và P1, có thể làm bỏ hoặc đọc sai phần dữ liệu của một phân vùng.

**Bài 3.** Sau dòng 2, tổng là `100 + 75 = 175`; sau dòng 3 là `120 + 75 = 195`. Amount là giá trị thay thế. Lúc khởi động lại, O3 đã ở version 1 bằng 40, nên cùng version/cùng nội dung chỉ được bỏ tác động lặp; tổng giữ 115 trước cập nhật O2 cuối.

**Bài 4.** Sau delete, O1 không có hàng hoạt động và có marker deleted version 4. Tombstone không thay đổi hai điều này. Delete có version nghiệp vụ để áp dụng; tombstone có value rỗng và không thêm version; amount 0 của một hàng hoạt động là một giá trị nghiệp vụ khác việc không còn hàng.

**Bài 5.** N đã xử lý tới `(13, 22)`, C vẫn `(12, 21)`, tổng 115. Đọc lại các dòng 4, 5, 6, 7, 8 theo thứ tự bài. Dòng 4 là O3 trùng trạng thái, dòng 5 là delete O1 trùng version/trạng thái; cả hai không đổi tổng. Các vị trí được giải quyết vẫn tiến như bảng mục 10.

**Bài 6.** O1 giữ marker xóa 4 và không hoạt động; O2 version 3 bằng 90; O3 version 1 bằng 40. Tổng 130, vị trí tiếp theo `(15, 23)`. Chỉ kết luận lag vị trí bằng 0 nếu end position cùng quy ước lần lượt là 15 và 23, cùng loại tiến độ đang đo đã đạt các mốc đó. Không có dữ kiện để kết luận latency theo thời gian bằng 0.

**Bài 7.** Không được âm thầm lấy bản đến sau. Cần ghi khóa, version, nội dung cũ/mới hoặc tham chiếu đủ để so sánh, vị trí nguồn và quyết định lỗi. Việc dừng hoặc chuyển nhánh cần bảo vệ thông tin xung đột theo giao thức trước khi coi vị trí đã giải quyết.

**Bài 8.** Khởi tạo O1 2/100, O2 1/60, chưa có O3, cùng marker tương ứng và vị trí `(10, 20)`. Giữ đích cuối rồi đọc lại là thử tính lặp trên state đã tiến, không kiểm tra khả năng tái tạo kết quả từ trạng thái khởi đầu đã cho. Hai phép thử đều hữu ích nhưng khác nhau.

**Bài 9.** Không. Offset Kafka và version nghiệp vụ có phạm vi, ý nghĩa khác nhau. Bảng ánh xạ phải ghi rõ chưa có trường đáp ứng hợp đồng, xác định dữ kiện cần từ nguồn hoặc một thiết kế khác và không gắn nhãn một giá trị thay thế chưa được chứng minh.

## 16. Những điều cần chốt cho bộ thay đổi hai phân vùng

Khóa xác định đơn hàng, vector vị trí xác định phần log cần đọc tiếp, còn version quyết định thay đổi nào được phép tác động lên state của từng khóa. Chúng cùng cần thiết ở ranh giới snapshot và log, nhưng không thay thế nhau.

Trong tình huống `phat-lai-cdc`, việc giữ mốc xóa O1 version 4 giúp cả tombstone lẫn upsert cũ không khôi phục đơn. Việc tách vị trí đã xử lý khỏi vị trí đã lưu giải thích vì sao O3 và delete O1 được đọc lại sau dừng mà tổng vẫn giữ đúng. Ba lượt đối chiếu cùng kết thúc với O2 bằng 90, O3 bằng 40, tổng 130 và vector `(15, 23)`.

Khi chuyển sang Kafka và Debezium thực, cần dùng mẫu thông điệp đã quan sát để chứng minh từng phép ánh xạ, giữ metadata nguồn riêng và hiện thực ranh giới state/tiến độ có thể phục hồi. Đó là nền tảng để các phép biến đổi, đối soát và lưu trữ phía sau sử dụng đúng trạng thái đơn hàng.