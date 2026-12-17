# Thu thập từ cơ sở dữ liệu, tệp, API và nguồn bên ngoài

Một job kết nối được nguồn và ghi ra tệp chưa chứng minh đã thu đủ một lô. Cơ sở dữ liệu có thể thay đổi trong lúc đọc, một tệp có thể vẫn đang được tải lên, API có thể trả lại cùng bản ghi ở nhiều trang, còn đối tác có thể gửi một bản sửa cho kỳ cũ. Thiết kế thu thập phải xác định dữ liệu nào thuộc lô và bằng chứng nào cho phép công bố nó.

Trong Data Engineering, thu thập theo lô tạo đầu vào cho kho dữ liệu hoặc lakehouse và các phép biến đổi tiếp theo. Spark có thể đọc, chuẩn hóa hoặc phân phối công việc; các mô hình dbt có thể sử dụng đầu ra đã quản lý; bộ điều phối, kiểm tra chất lượng, lineage và DataOps giữ vòng đời thực thi có thể quan sát và phục hồi. Cần chọn cách đọc theo semantics nguồn, thay vì dùng chung một cơ chế sao chép cho mọi loại giao diện.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Xác định hợp đồng và phạm vi lô cho cơ sở dữ liệu, tệp và API.
- Chọn cách đọc toàn phần hoặc tăng dần theo khả năng nguồn.
- Nhận diện rủi ro snapshot không nhất quán, tệp chưa hoàn tất và phân trang biến động.
- Thiết kế tiếp nhận bền, checkpoint, retry và idempotency phù hợp.
- Quản lý dữ liệu từ đối tác hoặc nguồn ngoài bằng provenance, phiên bản và quyền sử dụng.
- Kiểm chứng đầy đủ, chất lượng và khả năng phục hồi trước khi công bố.

## 2. Một hợp đồng thu thập dùng chung

Dù nguồn khác nhau, mỗi luồng cần làm rõ:

| Thành phần | Câu hỏi |
|---|---|
| Đối tượng | Thu bảng, thực thể, sự kiện, tệp hoặc endpoint nào? |
| Grain | Một bản ghi nguồn nghĩa là gì, khóa và namespace nào? |
| Phạm vi | Snapshot, kỳ, bộ lọc, vị trí hoặc manifest nào xác định lô? |
| Biến động | Thêm, sửa, xóa, bản gửi lại và bản sửa kỳ cũ được biểu diễn thế nào? |
| Schema | Kiểu, đơn vị, mã trạng thái, encoding và thời gian nào được dùng? |
| Hoàn tất | Bằng chứng nào cho biết đã nhận đủ phạm vi? |
| Giới hạn | Tải nguồn, hạn mức, giờ được đọc, lịch sử và kích thước tối đa? |
| Phục hồi | Có thể đọc lại từ đâu, giữ bao lâu, retry có hiệu ứng gì? |
| Quyền | Được lấy trường nào, dùng cho mục đích gì, giữ bao lâu? |
| Trách nhiệm | Ai sở hữu nguồn, dữ liệu, giao diện và vận hành? |

Một số thông tin có thể chưa có ngay. Ghi rõ giả định và khoảng trống có ảnh hưởng, cùng người làm rõ. Không tự biến “nguồn hiện có vẻ như vậy” thành một cam kết lâu dài.

### 2.1. Phân biệt nạp ban đầu, vận hành và nạp bù

- **Nạp ban đầu:** lấy lịch sử hoặc trạng thái hiện có để thiết lập nền tảng.
- **Lô thường kỳ:** tiếp nhận phạm vi mới hoặc cập nhật theo lịch/điều kiện.
- **Nạp bù:** đọc lại phạm vi lịch sử do thiếu dữ liệu, lỗi hoặc thay đổi logic.

Chúng có thể dùng cùng giao diện nhưng khác tải và thời hạn. Một API đáp ứng dữ liệu mới mỗi giờ chưa chắc đọc lại được hai năm. Một export lớn dùng cho triển khai ban đầu có thể không phù hợp chạy mỗi vài phút.

## 3. Kiến trúc tiếp nhận khái quát

```mermaid
flowchart LR
    A[Nguồn và hợp đồng] --> B[Xác định phạm vi/capture]
    B --> C[Đọc theo phần có kiểm soát]
    C --> D[Lưu bền payload và metadata]
    D --> E[Kiểm tra đầy đủ và cấu trúc]
    E --> F[Công bố đầu vào hoàn chỉnh]
    F --> G[Chuẩn hóa và biến đổi]
    G --> H[Kho dữ liệu hoặc lakehouse]
    I[Tiến độ, metric, quyền và audit] -.-> C
    I -.-> D
    I -.-> F
```

Lớp tiếp nhận có thể giữ dữ liệu gốc trong phạm vi quyền và retention cho phép. Bản ghi lỗi có đường cách ly với lý do và định danh nguồn, không bị bỏ âm thầm.

Cần phân biệt đã đọc, đã lưu bền và đã công bố. Một phần dữ liệu lưu xong chưa đồng nghĩa toàn lô đã hoàn tất; một lô hoàn tất thu thập chưa đồng nghĩa lớp nghiệp vụ đã áp đúng logic.

## 4. Thu thập từ cơ sở dữ liệu

### 4.1. Chọn phương thức đọc

| Phương thức | Khi có thể phù hợp | Điều cần kiểm chứng |
|---|---|---|
| Export hoặc snapshot nguồn | Nạp ban đầu, phạm vi hữu hạn nhất quán | Mốc snapshot, schema, độ đầy đủ và thay đổi phát sinh trong lúc xuất |
| Query toàn phần | Bảng nhỏ hoặc yêu cầu thực sự cần toàn bộ | Tải nguồn, thời gian, nhất quán và quyền |
| Query tăng dần | Nguồn có cơ chế nhận diện thay đổi đáng tin | Thêm/sửa/xóa, thứ tự commit và cursor |
| Đọc thay đổi từ nhật ký rồi gom lô | Cần thu thay đổi liên tục nhưng công bố theo lô | Semantics CDC, snapshot ban đầu, vị trí và thời hạn log |

Batch là cách tổ chức thực thi/phạm vi, không bắt buộc chỉ dùng câu `SELECT` định kỳ. Một luồng CDC có thể được tiếp nhận và công bố thành những lô hữu hạn có manifest.

### 4.2. Giữ một trạng thái nguồn nhất quán

Nếu trang đầu đọc trước một thay đổi và trang sau đọc sau thay đổi, lô có thể là hỗn hợp không tồn tại ở một thời điểm nguồn nào. Cần xác định nguồn có snapshot hoặc cơ chế xuất nhất quán phù hợp không.

Với nhiều bảng, snapshot từng bảng riêng có thể chưa bảo đảm tính nhất quán liên bảng. Ví dụ có chi tiết thanh toán mới nhưng đơn tương ứng chưa nằm trong phần đọc. Mức cần thiết phụ thuộc sản phẩm; phải ghi ranh giới được bảo đảm.

Đọc song song bằng nhiều kết nối cũng không tự dùng chung snapshot. Phải có cơ chế nguồn/client hỗ trợ và kế hoạch điều phối đúng.

### 4.3. Phân trang theo khóa

Ví dụ PostgreSQL sau minh họa đọc một snapshot hữu hạn có `order_id` là số duy nhất, không null và không đổi. Các trang phải thuộc cùng trạng thái snapshot hoặc cơ chế tương đương đã được xác nhận:

```sql
SELECT
    order_id,
    customer_id,
    order_amount,
    ordered_at
FROM orders
WHERE order_id > :last_order_id
  AND order_id <= :snapshot_high_order_id
ORDER BY order_id
LIMIT :page_size;
```

Các tên bắt đầu bằng `:` là ký hiệu tham số của công cụ, không phải cú pháp tham số chung cho mọi client PostgreSQL.

`last_order_id` chỉ được cập nhật sau khi phần đã đọc được lưu bền theo giao thức. Mốc high được xác định trong snapshot phù hợp. Đây không phải cơ chế thu mọi thay đổi tăng dần: cập nhật một đơn có ID cũ sẽ không được tìm bằng cách chỉ đọc ID lớn hơn.

Một ID tăng cũng không tự biểu diễn thứ tự commit. Không dùng riêng `MAX(id)` như mốc an toàn cho mọi giao dịch nguồn đang diễn ra nếu chưa có semantics bảo đảm.

### 4.4. Tăng dần bằng thời gian cập nhật

Nguồn có `updated_at` chưa chứng minh có thể dùng:

```sql
WHERE updated_at > :last_timestamp
```

Cần biết mọi đường sửa có cập nhật trường đó không, độ chính xác, trường hợp nhiều dòng bằng nhau, commit muộn mang timestamp cũ và cách xóa. Có thể cần vùng đọc chồng có chống trùng, khóa bổ sung, cursor nguồn hoặc CDC phù hợp.

Một cặp `(updated_at, id)` giúp xác định thứ tự giữa những dòng bằng timestamp trong một số thiết kế, nhưng không tự sửa vấn đề commit muộn hoặc cập nhật không đổi timestamp. Cần kiểm tra đúng nguồn.

### 4.5. Bảo vệ tải vận hành

Thỏa thuận cửa sổ đọc, số kết nối, kích thước phần và giới hạn song song. Ưu tiên cột/phạm vi cần thiết và đường đọc được chủ sở hữu cho phép.

Đọc từ replica có thể giảm một phần tải nhưng cần xem độ trễ sao chép, snapshot và giới hạn riêng. Không dùng những số liệu được đọc ở hai mốc không tương đương rồi kết luận nguồn/đích thiếu dữ liệu.

## 5. Thu thập từ tệp

### 5.1. Tệp phải có định danh và điều kiện hoàn tất

Một tên như `orders_2026-05-01.csv` có thể bị ghi đè bằng bản sửa. Cần capture/version, metadata hoặc checksum để phân biệt những nội dung khác nhau dùng cùng tên.

Các cách chứng minh hoàn tất có thể gồm manifest nguồn, tín hiệu giao thành công, quy trình chuyển từ vùng đang ghi sang vùng hoàn tất với semantics được hỗ trợ, hoặc giao thức xuất của bảng. Chỉ thấy tệp tồn tại chưa đủ nếu producer còn đang ghi.

Quan sát kích thước không đổi trong vài phút có thể là tín hiệu vận hành nhưng không tự bảo đảm lô hoàn chỉnh. Nguồn có thể dừng tạm rồi tiếp tục hoặc còn tệp khác chưa tới.

### 5.2. Manifest và metadata

Một manifest có thể nêu danh sách tệp, phiên bản/capture, phạm vi, schema, số lượng kỳ vọng, checksum và tổng byte. Các số đó cần có ranh giới và ý nghĩa rõ.

Checksum hỗ trợ xác minh nội dung byte với tham chiếu; nó không chứng minh nguồn có mọi đơn kỳ vọng hoặc amount đúng nghiệp vụ. So tổng số dòng cũng không phát hiện mọi thiếu/thừa khóa.

### 5.3. Parse theo hợp đồng

| Dạng tệp | Điều cần làm rõ |
|---|---|
| CSV | Encoding, delimiter, quote, escape, header, null và dòng trong trường |
| JSON/JSON Lines | Cấu trúc object, dòng độc lập, trường vắng/null và số lớn |
| Định dạng có schema | Schema/kiểu, codec, phiên bản và khả năng reader |
| Tệp nén hoặc container | Thành phần cần lấy, điều kiện hoàn tất, khả năng đọc và giới hạn tài nguyên |

Định nghĩa schema tường minh; suy luận từ tệp đầu chỉ là bước khảo sát. Một trường số trong mẫu không chứng minh nó là đại lượng số thay vì mã có 0 đầu.

### 5.4. Tệp gửi lại và bản sửa

- Cùng định danh capture và cùng nội dung có thể là giao lại.
- Cùng tên nhưng nội dung khác có thể là bản sửa, cần phiên bản và chính sách.
- Một tệp tăng dần không tự thay toàn bộ kỳ cũ.
- Một ảnh chụp đầy đủ có thể hỗ trợ đối chiếu/xóa nhưng phải có bằng chứng hoàn tất và phạm vi đúng.

Không nối tiếp mọi bản sửa vào bảng nghiệp vụ rồi cộng cả cũ lẫn mới. Chọn thay phạm vi, hợp nhất theo khóa/phiên bản hoặc mô hình điều chỉnh theo semantics đã thống nhất.

## 6. Thu thập từ API

### 6.1. Hợp đồng endpoint cần nhiều hơn URL

Cần phương thức, tham số, phạm vi quyền, schema, phiên bản, đơn vị thời gian, bộ lọc, phân trang, hạn mức, cache và lịch sử. Kiểm tra một phản hồi thành công không chứng minh mọi đối tượng hoặc trạng thái đều được trả.

Một API giao dịch phục vụ màn hình ứng dụng có thể không được thiết kế để xuất toàn bộ lịch sử. Cần xác minh phương thức bulk/export hoặc giao diện dữ liệu phù hợp nếu có trong phạm vi nguồn.

### 6.2. Offset pagination và dữ liệu biến động

Giả sử trang đầu đọc vị trí 1–100. Trước trang sau, một dòng được thêm hoặc xóa ở đầu danh sách. Offset 100 có thể trỏ tới một ranh giới khác, tạo thiếu hoặc lặp.

Sắp xếp ổn định hữu ích nhưng chưa đủ nếu tập kết quả vẫn thay đổi. Có thể cần cursor, snapshot token hoặc một phạm vi được đóng băng theo khả năng API.

### 6.3. Cursor không tự là snapshot

Cursor có thể chỉ là một vị trí phân trang, không bảo đảm dữ liệu không thay đổi. Cần biết nó có ổn định, hết hạn sau bao lâu và có dùng lại được sau lỗi không.

Nếu cursor hết hạn, quy trình phải biết khởi động lại phạm vi nào và chống trùng thế nào. Không tự nhảy sang “trang tiếp theo” bằng cách đoán nội dung token.

### 6.4. Dừng phân trang đúng điều kiện

Dùng điều kiện kết thúc mà API quy định: không còn next token, manifest đã hoàn tất hoặc cơ chế khác. Trang rỗng không luôn là bằng chứng hết dữ liệu nếu hợp đồng không nói vậy.

Lưu tham số truy vấn và cursor cần thiết, tránh lưu bí mật xác thực. Khi tiếp tục từ next link hoặc token, dùng đúng giao diện nguồn được cấu hình và hợp đồng, không tự mở rộng sang một nguồn khác không thuộc phạm vi.

### 6.5. Hạn mức và retry

Phân bổ hạn mức dùng chung, giới hạn đồng thời và theo dõi loại lỗi. Lỗi tạm có thể thử lại với khoảng đợi tăng, độ lệch phù hợp và tín hiệu thời gian thử lại khi giao diện cung cấp.

Lỗi xác thực, schema hoặc yêu cầu không hợp lệ thường cần sửa nguyên nhân thay vì lặp vô hạn. Mọi retry cần giới hạn và đường xử lý khi hết khả năng tiếp tục.

Không mặc định mọi request là không có tác động. Một API tạo export job có thể tạo thêm job khi thử lại; cần idempotency key hoặc cách tra trạng thái theo giao thức của nguồn nếu được hỗ trợ. Ngay cả đọc cùng endpoint có thể cho dữ liệu khác khi snapshot không cố định.

## 7. Nguồn bên ngoài là một phạm vi quản lý, không chỉ một giao thức

Nguồn đối tác, dữ liệu mua hoặc dữ liệu công khai có thể được giao bằng tệp, API hay giao diện cơ sở dữ liệu. Ngoài các kiểm soát kỹ thuật, cần làm rõ:

- Quyền dùng, phạm vi mục đích và quyền chia sẻ đầu ra.
- Thời hạn giữ, cách xử lý bản sửa hoặc kết thúc cung cấp.
- Chủ sở hữu, lịch giao và cơ chế hỗ trợ khi thiếu/sai.
- Phiên bản bộ dữ liệu, mốc hiệu lực và định nghĩa trường.
- Độ phủ, vùng địa lý, nhóm đối tượng và phương pháp tạo dữ liệu.
- Các giới hạn chất lượng đã công bố và thay đổi phương pháp.

Dữ liệu truy cập công khai không tự có nghĩa được phép dùng hoặc phân phối theo mọi mục đích. Trong bài không đưa một kết luận pháp lý chung; yêu cầu thực tế phải được xác nhận theo điều kiện áp dụng của nguồn và tổ chức.

Khi một bộ dữ liệu đổi phương pháp, giữ cùng tên cột chưa chắc giữ khả năng so sánh qua thời gian. Metadata và phiên bản cần giúp người sử dụng biết những ranh giới đó.

Không dùng cùng mã đối tượng ở hai nguồn để tự gộp thực thể nếu chưa có bằng chứng. Lớp tích hợp cần namespace và quy tắc liên kết phù hợp.

## 8. Tiến độ thu thập và trạng thái công bố

### 8.1. Những trạng thái nên tách

| Trạng thái khái niệm | Ý nghĩa |
|---|---|
| Planned | Phạm vi/capture được xác định |
| Capturing | Đang đọc các phần nguồn |
| Captured | Payload và metadata cần thiết đã được lưu bền |
| Validated | Các điều kiện thu thập bắt buộc đã đạt |
| Published | Đầu vào đã được công bố theo hợp đồng cho downstream |
| Failed/Quarantined | Có lỗi hoặc chưa đủ điều kiện, kèm dấu vết |

Không bắt buộc dùng đúng các tên trên. Cần có ranh giới để người vận hành biết nên đọc lại nguồn, đọc lại từ raw hay chỉ công bố lại một kết quả đã kiểm tra.

### 8.2. Khi nào cập nhật checkpoint?

Checkpoint thu thập có thể tiến sau khi phần nguồn đã được lưu bền kèm metadata đủ để phục hồi. Nếu downstream chưa xong, cần một sổ capture hoặc trạng thái riêng cho biết phần đó vẫn phải được xử lý/công bố.

Nếu dùng một mốc duy nhất với nghĩa “đã xử lý xong”, không được tiến nó chỉ sau khi đọc vào bộ nhớ. Lỗi trước lưu sẽ làm mất dữ liệu khi lần sau bắt đầu sau mốc đã tiến.

Nếu checkpoint tiến trước công bố nhưng không có danh sách phần đã lưu còn chờ xử lý, dữ liệu cũng có thể bị bỏ quên. Thiết kế cần chứng minh đường phục hồi cho từng điểm lỗi.

### 8.3. Không đòi hỏi giao dịch phân tán khi có cách phục hồi phù hợp

Có thể giữ capture bền, định danh ổn định và xử lý lại theo sổ tiến độ để điều hòa các bước. Điều quan trọng là không mất phạm vi và không tạo thêm tác động khi thử lại, theo bảo đảm đã nêu.

Ghi thành công ở một nơi và xác nhận nguồn ở nơi khác không tự là một giao dịch. Cần hiểu trường hợp nguồn gửi lại sau khi bên đích đã ghi, và cơ chế chống trùng hoặc ghi idempotent tương ứng.

## 9. Kiểm tra trước khi công bố lô

| Nhóm | Kiểm tra cần cân nhắc |
|---|---|
| Hoàn tất | Đủ tệp/trang/phạm vi theo tín hiệu nguồn |
| Toàn vẹn | Byte/checksum phù hợp tham chiếu và ranh giới |
| Cấu trúc | Schema, encoding, phiên bản và trường bắt buộc |
| Khóa | Namespace, null, bản sao và grain |
| Thay đổi | Phiên bản, thao tác xóa, bản sửa và thứ tự nguồn |
| Thời gian | Múi giờ, kỳ nghiệp vụ, mốc nguồn và thời điểm nhận |
| Đầy đủ | Đối soát cùng phạm vi với tập khóa hoặc cơ chế tham chiếu |
| Quyền | Trường và phạm vi được phép thu thập, lưu giữ |
| Phục hồi | Tiếp tục/retry không mất hoặc nhân dữ liệu ngoài thiết kế |

Không có đối soát đáng tin thì không tự công bố “đầy đủ 100%”. Có thể công bố những kiểm tra đã đạt và giới hạn, hoặc không công bố nếu đầy đủ là điều kiện bắt buộc.

Một số lượng cảnh báo lớn không thay thế kiểm tra quan trọng. Chọn kiểm soát theo lỗi có thể xảy ra và hậu quả với sản phẩm.

## 10. Tải nguồn, năng lực và điều phối

### 10.1. Song song có giới hạn

Nhiều reader có thể giảm thời gian khi nguồn, mạng và đích cho phép. Nhưng có thể tăng kết nối, request và áp lực I/O, hoặc làm snapshot không còn nhất quán nếu mở các phiên không phối hợp.

Tính cả byte và số bản ghi. Nhiều bản ghi nhỏ có chi phí theo request; ít bản ghi lớn có thể chạm giới hạn bộ nhớ hoặc băng thông.

### 10.2. Tần suất không đồng nghĩa độ trễ

Chạy mỗi 5 phút chưa bảo đảm dữ liệu trong 5 phút nếu nguồn xuất chậm, job kéo dài hoặc downstream chờ thêm lịch khác. Cần đo từ mốc nghiệp vụ/nguồn được chọn tới đầu ra người dùng.

Bộ điều phối nên dựa vào điều kiện nguồn sẵn sàng khi phù hợp, không chỉ giờ trên lịch. Nếu tệp chưa hoàn tất hoặc cursor còn lỗi, một task kết thúc không được xem là bằng chứng lô đã đạt.

### 10.3. dbt, Spark và DataOps

Spark có thể hỗ trợ đọc song song, parse và ghi lớp tiếp nhận/chuẩn hóa. Connector cần được kiểm tra về snapshot, phân trang và kiểu dữ liệu; tên một connector không bảo đảm mọi trường hợp tăng dần đúng.

dbt có thể sử dụng bảng được công bố để xây mô hình nghiệp vụ, kiểm tra và tài liệu. Dùng trực tiếp một bảng staging đang ghi dở có thể làm downstream đọc phạm vi chưa hoàn chỉnh nếu không có cơ chế bảo vệ.

DataOps giữ mã, cấu hình nguồn, schema, tham số, kiểm tra và runbook có phiên bản. Lineage nên nối đầu ra tới capture/snapshot hoặc phạm vi nguồn, không chỉ tên một endpoint luôn trả dữ liệu thay đổi.

## 11. Ví dụ vận hành nhiều nguồn

### 11.1. Dữ kiện một kỳ học tập

Ba nguồn dưới đây phục vụ ba loại đối tượng khác nhau; **không cộng số dòng giữa các nguồn thành một số thực thể chung**.

| Nguồn | Đối tượng | Phạm vi và dữ kiện |
|---|---|---|
| Cơ sở dữ liệu | Đơn hàng | Snapshot S42 xác nhận 1.200 khóa đơn; hai phần đọc 700 và 500 khóa, không chồng lấn |
| Tệp đối tác | Danh mục sản phẩm | Manifest P8 yêu cầu A có 300 dòng và B có 200 dòng; A đã tới, B chưa tới |
| API | Hồ sơ khách | 5 trang đã đi hết cursor, mỗi trang 100 bản ghi; 15 lần xuất hiện là bản gửi lại của các hồ sơ đã có trong cùng capture |

API có snapshot token trong tình huống này, khóa hồ sơ duy nhất theo nguồn và các bản gửi lại có cùng payload. Tập kết quả kỳ vọng không có số tham chiếu độc lập ngoài những gì đã nhận. API được phân bổ 60 request/phút; chưa xét lỗi hoặc thời gian phản hồi trong phép tính danh nghĩa.

### 11.2. Đánh giá từng nguồn

- Snapshot đơn có 1.200 khóa đã đọc và đối chiếu đúng S42 theo dữ kiện. Còn cần kiểm tra cấu trúc/giá trị và lưu bền/công bố theo quy trình.
- Danh mục mới có 300/500 dòng theo manifest, nhưng quan trọng là thiếu hẳn tệp B. Chưa đạt điều kiện hoàn tất của P8.
- API có 500 lần xuất hiện, sau loại 15 lần gửi lại còn 485 hồ sơ duy nhất trong capture. Đi hết cursor xác nhận kết thúc theo giao thức đã cho, chưa tự là một bằng chứng độc lập rằng nguồn có đúng 485 khách ở mọi phạm vi nghiệp vụ.

Số lượng 500 của API không bằng số khách duy nhất. Số 1.200 đơn không được cộng với 485 khách để gọi là 1.685 đơn hoặc khách.

### 11.3. Hạn mức không phải thời gian hoàn tất được bảo đảm

Nếu một lần export API khác cần 600 request thành công ở cùng phân bổ 60 request/phút, lượng công việc tương đương 10 phút hạn mức. Đây là phép tính riêng, không thay số 5 trang của capture ở bảng trên.

Thời gian thực còn phụ thuộc cách áp hạn mức, độ trễ, đồng thời, retry và lịch cấp export. Không dùng 10 phút làm cam kết chỉ từ phép chia.

## 12. Xử lý lỗi và phục hồi

Các điểm lỗi cần thử gồm:

1. Đọc xong một trang nhưng chưa lưu bền.
2. Đã lưu bền nhưng chưa xác nhận checkpoint.
3. Đủ phần nhưng chưa công bố manifest/trạng thái hoàn tất.
4. Cursor hết hạn trong khi capture còn dở.
5. Tệp bản sửa tới khi bản cũ đã được downstream sử dụng.
6. Schema nguồn đổi giữa các phần của cùng lần đọc.
7. Nguồn hoặc đích chậm làm vượt cửa sổ lưu giữ/đọc lại.

Với mỗi điểm, xác định dữ liệu nằm ở đâu, phần nào phải đọc lại, định danh nào ngăn trùng và người đọc thấy trạng thái gì. Lỗi tạm có retry; lỗi hợp đồng có đường xử lý riêng với chủ sở hữu.

Không coi chạy lại job thành công là đủ. Cần kiểm tra khóa, phiên bản, phạm vi và giá trị sau phục hồi. Nếu lấy lại dữ liệu từ nguồn hiện tại thay cho snapshot cũ, đó có thể là một lần thu thập khác, không phải tái hiện cùng đầu vào.

## 13. Bài tập thực hành

### 13.1. Đề bài

Dùng S42, P8 và API ở phần 11. Xét thêm các tình huống độc lập:

- Khi đọc đơn, phần 700 đã lưu bền nhưng tiến độ chưa được xác nhận; lần thử lại có thể đọc lại phần đó.
- Sau khi công bố một lô, đối tác gửi lại tệp A cùng capture và cùng nội dung.
- Một kỹ sư muốn thay mọi `event_time` bằng giờ job hiện tại khi replay.

Hãy:

1. Tính số khóa đơn đã đọc, số dòng sản phẩm đang có so manifest và số hồ sơ khách duy nhất quan sát được.
2. Nguồn nào chưa đủ điều kiện hoàn tất từ dữ kiện? Có thể cộng các số thành một tổng thực thể chung không?
3. Cần xử lý gì nếu 700 đơn được đọc lại sau lỗi?
4. Tệp A gửi lại có nên trở thành sản phẩm mới trong bảng nghiệp vụ không?
5. Vì sao thay event time bằng giờ replay làm thay đổi nghĩa dữ liệu?
6. Liệt kê ít nhất năm metadata để truy từ bảng đích về capture nguồn.
7. Nêu một rủi ro snapshot DB, một rủi ro tệp và một rủi ro phân trang API cần kiểm chứng.

### 13.2. Phần tự đối chiếu

**Câu 1:** Đơn là `700 + 500 = 1.200` khóa theo các phần không chồng lấn. Danh mục hiện 300 dòng so manifest tổng 500 và thiếu B. API có `5 × 100 = 500` lần xuất hiện; trừ 15 lần gửi lại được 485 hồ sơ duy nhất trong capture.

**Câu 2:** P8 chưa hoàn tất vì thiếu B. Các nguồn khác cần đạt thêm các điều kiện lưu bền, cấu trúc/chất lượng và công bố tương ứng; số đếm riêng không chứng minh mọi kiểm soát đã đạt. Không cộng đơn, dòng danh mục và hồ sơ khách thành một số cùng loại.

**Câu 3:** Nhận diện cùng phạm vi/khóa/capture để không ghi thêm 700 đơn nghiệp vụ. Có thể dùng sổ phần đã lưu bền hoặc ghi idempotent theo thiết kế. Phải phục hồi tiến độ phù hợp, không bỏ qua phần chưa được lưu và không đếm bản đọc lại thành đơn mới.

**Câu 4:** Không. Cùng capture và nội dung là giao lại theo giả định. Metadata lần nhận có thể được lưu riêng; bảng nghiệp vụ không tạo sản phẩm mới chỉ vì retry. Nếu nội dung khác cần phân loại bản sửa và áp chính sách phiên bản, không giả định cùng trường hợp.

**Câu 5:** Event time là thời điểm nghiệp vụ theo hợp đồng. Giờ replay là mốc xử lý kỹ thuật, có thể làm bản ghi bị gán sang ngày/kỳ khác. Có thể ghi riêng `reprocessed_at` nhưng giữ mốc gốc cần thiết.

**Câu 6:** Nguồn/namespace, capture id, snapshot/cursor/phạm vi, danh sách tệp/manifest, schema version, checksum có ranh giới, thời điểm nhận, phiên bản logic, checkpoint và trạng thái công bố. Không ghi bí mật xác thực vào metadata phục vụ thông thường.

**Câu 7:** DB: nhiều kết nối không dùng cùng snapshot hoặc cập nhật cũ bị bỏ bởi mốc ID. Tệp: tệp còn ghi hoặc thiếu một phần trong manifest. API: cursor không ổn định/hết hạn hoặc offset biến động. Cần thử tình huống cụ thể và kết quả dữ liệu, không chỉ kết nối thành công.

## 14. Câu hỏi tự kiểm tra

- Vì sao batch ingestion có thể dùng CDC nhưng vẫn có lô hữu hạn?
- Phân trang theo ID trong snapshot khác thu mọi cập nhật tăng dần như thế nào?
- Một checksum khớp và manifest hoàn tất hỗ trợ những bằng chứng khác nhau nào?
- Khi checkpoint thu thập tiến trước công bố, cơ chế nào ngăn phần đã lưu bị bỏ quên?
- Nguồn ngoài có thể đổi phương pháp mà vẫn giữ schema như thế nào, và downstream cần biết gì?
- Điều gì phải còn tồn tại để đọc lại cùng phạm vi nguồn sau một sự cố dài?

Thu thập đáng tin bắt đầu từ phạm vi có thể mô tả và bằng chứng hoàn tất theo đúng nguồn. Khi snapshot, manifest, cursor, tiến độ và cơ chế ghi được thiết kế cùng nhau, Data Engineer có thể đưa dữ liệu từ nhiều giao diện về nền tảng với khả năng truy vết, thử lại và vận hành rõ ràng.