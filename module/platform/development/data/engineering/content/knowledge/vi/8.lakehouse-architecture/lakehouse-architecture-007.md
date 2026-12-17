# Phân tích chiến lược ghi cùng biểu diễn dữ liệu bị xóa

Một câu lệnh xóa có thể khiến dòng không còn xuất hiện trong trạng thái bảng hiện hành mà chưa xóa ngay các byte chứa dòng đó. Một lần cập nhật có thể tạo tệp mới, đánh dấu phiên bản cũ không còn hợp lệ hoặc ghi thêm thay đổi để reader hợp nhất. Nếu không hiểu những cách biểu diễn này, nhóm dễ đánh giá thiếu chi phí, đọc sai dữ liệu hoặc dọn tệp đang còn cần thiết.

Thiết kế ghi và xóa cần phân biệt **ý nghĩa nghiệp vụ, thao tác trên bảng, cách biểu diễn vật lý và vòng đời dữ liệu**. Các lớp này liên quan nhưng không đồng nhất.

Trong chương kiến trúc lakehouse của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt append, upsert, thay thế phạm vi và các họ chiến lược ghi vật lý.
- Giải thích Copy-on-Write và Merge-on-Read qua một ví dụ cụ thể.
- Phân biệt xóa theo vị trí, điều kiện giá trị, deletion vector và tombstone.
- Hiểu ảnh hưởng đến reader, phiên bản, compaction và dọn dữ liệu.
- Thiết kế kiểm tra chống trùng, ghi đè sai và xuất hiện lại dữ liệu đã xóa.
- Đánh giá chi phí cùng khả năng tương thích trong một chu kỳ vận hành.

Những cơ chế cụ thể thay đổi theo định dạng bảng, phiên bản, engine và cấu hình. Các sơ đồ trong bài là mô hình khái niệm, không phải cấu trúc tệp nhị phân hay lệnh áp dụng trực tiếp lên một hệ thống thực tế.

## 1. Bốn lớp ý nghĩa của một thay đổi

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Nghiệp vụ | Điều gì xảy ra với đối tượng? | Đơn bị hủy, bản ghi bị sửa, khách ngừng hoạt động |
| Thao tác bảng | Muốn trạng thái hợp lệ thay đổi thế nào? | Thêm dòng, cập nhật theo khóa, xóa khỏi bảng hiện hành |
| Biểu diễn vật lý | Dữ liệu và metadata được ghi theo cơ chế nào? | Tệp thay thế, log, delete file, bitmap |
| Vòng đời | Khi nào những phiên bản và byte cũ không còn được giữ? | Kết thúc cửa sổ đọc lịch sử và dọn theo chính sách |

Một trạng thái `CANCELLED` có thể vẫn là bản ghi cần giữ để phân tích, không phải yêu cầu xóa vật lý. Ngược lại, một yêu cầu loại dữ liệu khỏi phạm vi lưu trữ không được coi là đã hoàn tất chỉ vì một view không còn hiển thị dòng đó.

Cần xác định ý nghĩa trước khi chọn cơ chế. Chỉ có tên `DELETE` không giải thích mọi điều trên.

## 2. Thao tác logic và chiến lược ghi là hai trục

### 2.1. Thao tác logic

| Thao tác | Trách nhiệm | Điều cần kiểm tra |
| --- | --- | --- |
| Append | Thêm những dòng mới theo grain | Nhận lại có tạo trùng không? |
| Upsert hoặc merge | Thêm hoặc cập nhật theo khóa và điều kiện | Khóa, phiên bản, mâu thuẫn, nhiều nguồn khớp một đích |
| Thay thế phạm vi | Tạo lại tập dữ liệu cho một phần được xác định | Đầu vào có đủ không, phạm vi rỗng được xử lý thế nào? |
| Delete | Loại dòng hoặc quan hệ khỏi trạng thái theo hợp đồng | Phạm vi, phiên bản, consumer và vòng đời |

### 2.2. Cách ghi vật lý

Cùng một upsert hoặc delete có thể được thực hiện bằng cách ghi lại tệp cơ sở, ghi thêm biểu diễn thay đổi hoặc một tổ hợp theo khả năng của bảng và engine.

Do đó, không nên đối chiếu “merge” với “Copy-on-Write” như hai lựa chọn cùng cấp. Merge diễn đạt thao tác, còn Copy-on-Write nói về một họ cách thực hiện vật lý.

Cũng không nên suy ra chạy batch thì phải dùng Copy-on-Write, còn streaming thì phải dùng Merge-on-Read. Nhịp xử lý và cách biểu diễn thay đổi là những quyết định liên quan nhưng khác nhau.

## 3. Copy-on-Write: tạo dữ liệu thay thế đã hợp nhất

Ở mức khái niệm, Copy-on-Write ghi ra những tệp cơ sở mới thể hiện trạng thái sau thay đổi cho phạm vi bị tác động. Metadata công bố phiên bản mới sẽ chỉ rõ tệp nào được đọc.

```text
Tệp cơ sở F0
    -> đọc và áp dụng thay đổi
    -> tệp cơ sở mới F1
    -> commit phiên bản tham chiếu F1 thay cho F0 trong phạm vi tương ứng
```

Điểm mạnh tiềm năng là reader đọc một trạng thái đã được hợp nhất, theo cơ chế bảng và metadata cần thiết. Chi phí có thể nằm ở lượng tệp phải đọc và ghi lại khi thay đổi ít nhưng rải rộng.

### 3.1. Tệp cũ không nhất thiết bị xóa ngay

F0 có thể không còn trong phiên bản hiện hành nhưng vẫn được một snapshot cũ hoặc hoạt động đang chạy tham chiếu. Commit F1 không tự đồng nghĩa F0 đã biến mất khỏi lưu trữ.

Đọc đúng phiên bản bảng khác với đọc mọi tệp có trong thư mục. Nếu reader gom cả F0 lẫn F1, nó có thể đếm những bản ghi cũ và mới cùng lúc.

### 3.2. Xóa trọn phạm vi có thể khác xóa một dòng

Khi điều kiện phù hợp với toàn bộ một tệp hoặc một nhóm dữ liệu được cơ chế bảng nhận diện, engine có thể chỉ cần loại tham chiếu của phạm vi thay vì tạo delete marker cho từng dòng. Khả năng cụ thể cần được kiểm chứng.

Không nên lấy chi phí của một lần xóa trọn ngày để dự báo xóa vài khóa rải trên toàn bộ lịch sử.

## 4. Merge-on-Read: giữ biểu diễn thay đổi để hợp nhất

Một họ cách làm khác là giữ dữ liệu cơ sở cùng thông tin bổ sung về những dòng bị loại, sửa hoặc thêm. Reader tạo trạng thái hợp lệ bằng cách áp dụng những thay đổi liên quan, hoặc tác vụ bảo trì hợp nhất chúng vào dữ liệu cơ sở sau đó.

```text
Tệp cơ sở
    + biểu diễn loại bỏ phiên bản cũ
    + dữ liệu mới hoặc log cập nhật
    -> reader hiểu bảng
    -> trạng thái hợp lệ
```

Cách tổ chức có thể giảm lượng ghi cơ sở ngay lúc tiếp nhận trong một số workload, nhưng không tự loại công việc. Chi phí có thể chuyển sang đọc, quản lý trạng thái, compaction hoặc rewrite.

### 4.1. Không phải mọi hệ dùng cùng cấu trúc

Một hệ có thể dùng log; hệ khác dùng delete file hoặc deletion vector. Những tên này không phải các cấu trúc nhị phân tương đương và không thể thay bằng nhau chỉ vì cùng thuộc họ trì hoãn hợp nhất.

Apache Hudi mô tả những đánh đổi giữa kiểu bảng và cách đọc tại [Table & Query Types](https://hudi.apache.org/docs/table_types/). Cần xét đúng kiểu truy vấn và cơ chế được chọn, thay vì gọi mọi cách đọc tệp cơ sở là trạng thái mới nhất.

### 4.2. Khi chi phí đọc tăng

Nếu nhiều biểu diễn thay đổi cùng liên quan đến một phạm vi, reader có thể phải đọc, tra và hợp nhất thêm. Dữ liệu cơ sở có nhiều dòng đã bị loại cũng có thể còn phải được xét tới khi chưa được tổ chức lại.

Cần theo dõi mức thay đổi đang chờ hợp nhất, phạm vi tệp bị tác động và hiệu năng reader. Một ingestion nhanh ngay sau ghi chưa chứng minh tổng chi phí thấp.

## 5. Bốn ý nghĩa thường gặp của việc đánh dấu xóa

| Biểu diễn | Nhận diện điều bị loại | Điều cần để đọc đúng |
| --- | --- | --- |
| Cờ xóa ở mức ứng dụng | Một bản ghi có thuộc tính như `is_deleted` | Giao diện và truy vấn phải áp dụng quy tắc nghiệp vụ |
| Xóa theo vị trí | Dòng ở một vị trí trong một tệp xác định | Đúng danh tính tệp, vị trí và phiên bản liên quan |
| Xóa theo giá trị | Dòng khớp những giá trị cột trong phạm vi áp dụng | Đúng trường, điều kiện, sequence và phạm vi của định dạng |
| Deletion vector | Tập vị trí bị đánh dấu trong một tệp theo cơ chế | Reader hiểu vector và metadata áp dụng |

Tombstone là từ được dùng trong nhiều hệ cho dấu hiệu loại bỏ. Nó có thể chỉ một khóa bản ghi trong log, một thao tác nguồn hoặc một tham chiếu tệp không còn sống trong metadata. Phải nói rõ đang dùng nghĩa nào.

Không coi một cột `is_deleted = true` là deletion vector. Cũng không coi một tệp bị loại khỏi snapshot hiện hành là mọi dòng trong đó đã được xóa vật lý khỏi mọi bản sao.

## 6. Position delete và equality delete

### 6.1. Theo vị trí

Một mô hình khái niệm:

```text
(file = F0, row_position = 1)
```

Nó không chỉ nói “xóa dòng thứ hai của mọi tệp”. Danh tính tệp và vị trí trong đúng phiên bản dữ liệu là một phần ý nghĩa.

Nếu compaction tạo F1 với thứ tự khác, không được lấy cùng số vị trí áp trực tiếp lên F1. Engine và cơ chế commit phải xử lý quan hệ giữa dữ liệu, thao tác xóa và tệp được thay.

### 6.2. Theo giá trị

Một mô hình khái niệm có thể là các giá trị định danh cần loại khỏi tập dữ liệu thuộc phạm vi được chỉ rõ. Reader áp dụng theo spec, không phải tự chạy một điều kiện `NOT IN` lên mọi thế hệ dữ liệu.

Ví dụ, update một đơn có thể phải loại phiên bản cũ nhưng giữ phiên bản mới cùng khóa. Nếu dấu xóa theo khóa được áp vô điều kiện lên cả dữ liệu mới, cập nhật sẽ biến thành mất bản ghi.

### 6.3. Phụ thuộc phiên bản định dạng

Iceberg spec mô tả những biểu diễn xóa khác nhau theo phiên bản. Chẳng hạn, trong phạm vi Iceberg v2 có position delete file và equality delete file; những phiên bản khác có thay đổi về biểu diễn được phép. Xem [Iceberg Specification — Delete Formats](https://iceberg.apache.org/spec/#delete-formats).

Không mang một sơ đồ v2 áp cho mọi bảng Iceberg hiện có hoặc tương lai. Cần ghi phiên bản bảng, feature và khả năng reader/writer thực tế. Bài dùng những khái niệm trên để phân tích, không chọn một spec mặc định cho hệ thống.

## 7. Deletion vector: biểu diễn vị trí bị loại

Một deletion vector có thể biểu diễn tập vị trí bị xóa bằng cấu trúc bitmap theo định dạng tương ứng. Ý tưởng minh họa:

```text
Tệp F0 có 5 dòng, đánh số 0 đến 4
Dòng bị loại: 1 và 3
Biểu diễn khái niệm: [0, 1, 0, 1, 0]
Quy ước ví dụ: 1 nghĩa là vị trí bị loại
```

Đây không phải encoding thực tế và không mô tả cấu trúc nhị phân của một dự án. Nó giúp thấy rằng dấu xóa đi cùng đúng tệp, không phải một khóa nghiệp vụ toàn cục.

Delta Lake mô tả deletion vector như một cách đánh dấu dòng mà không nhất thiết ghi lại ngay tệp Parquet; reader bảng áp dụng thông tin đó. Tính năng và client tương thích cần được kiểm tra theo [Delta Lake Deletion Vectors](https://docs.delta.io/delta-deletion-vectors/).

Một reader chỉ hiểu Parquet có thể không áp dụng vector. Đọc được schema và nội dung tệp không chứng minh đọc đúng trạng thái bảng sau xóa.

### 7.1. Update có thể cần loại cũ và thêm mới

Ở mức trạng thái, cập nhật O4 từ amount 400 thành 450 có thể được biểu diễn bằng loại phiên bản cũ và đưa phiên bản mới vào tập hợp lệ. Cơ chế thực tế tùy engine cùng cấu hình.

Không chỉ ghi dòng 450 rồi mong reader tự chọn đúng nếu hợp đồng bảng chưa có quy tắc hợp nhất tương ứng. Cũng không được xóa mọi dòng cùng khóa, kể cả phiên bản mới cần giữ.

## 8. Ví dụ xuyên suốt: một tệp, một xóa và một cập nhật

Giả sử bảng hiện hành có một dòng mỗi đơn và tệp F0 như sau. `amount` giữ một đơn vị giả định thống nhất, không gắn loại tiền cụ thể.

| Vị trí trong F0 | order_id | source_version | amount |
| --- | --- | ---: | ---: |
| 0 | O1 | 1 | 100 |
| 1 | O2 | 1 | 200 |
| 2 | O3 | 1 | 300 |
| 3 | O4 | 1 | 400 |
| 4 | O5 | 1 | 500 |

Tổng ban đầu là 1.500. Thay đổi cần áp dụng:

- Xóa O2 khỏi trạng thái hiện hành.
- Cập nhật O4 thành phiên bản 2, amount 450.

Kết quả đúng sau commit:

| order_id | source_version | amount |
| --- | ---: | ---: |
| O1 | 1 | 100 |
| O3 | 1 | 300 |
| O4 | 2 | 450 |
| O5 | 1 | 500 |

```text
Số dòng = 4
Tổng amount = 100 + 300 + 450 + 500 = 1.350
```

### 8.1. Cách nhìn Copy-on-Write

Writer tạo F1 chứa bốn dòng hợp lệ sau thay đổi, rồi công bố phiên bản bảng tham chiếu F1 thay F0 trong phạm vi này.

```text
Phiên bản trước: F0
Phiên bản sau:   F1
F0 có thể còn tồn tại cho lịch sử theo chính sách
```

Reader dùng phiên bản sau trả bốn dòng, tổng 1.350. Reader dùng phiên bản trước còn được hỗ trợ có thể thấy năm dòng, tổng 1.500.

### 8.2. Cách nhìn trì hoãn hợp nhất

Một biểu diễn khái niệm có thể gồm:

```text
F0: dữ liệu cơ sở ban đầu
D0: loại vị trí 1 và 3 của F0
U1: dòng mới O4, phiên bản 2, amount 450
Metadata commit: chỉ rõ F0, D0 và U1 được phối hợp thế nào
```

Reader đúng loại O2 và O4 cũ khỏi F0, rồi giữ O4 mới từ U1. Kết quả vẫn là bốn dòng và 1.350.

Nếu đọc F0 và U1 bằng cách gom mọi Parquet mà không hiểu D0, sẽ thấy sáu dòng và tổng `1.500 + 450 = 1.950`. Bảng không sai vì tệp cơ sở còn dòng cũ; đường đọc đã bỏ qua biểu diễn trạng thái hợp lệ.

### 8.3. Kiểm tra phải ở mức khóa và phiên bản

Tổng 1.350 là một điều kiện, nhưng chưa đủ. Cần xác nhận O2 không còn, O4 chỉ còn phiên bản 2 và O1/O3/O5 không bị tác động ngoài ý muốn.

Một lỗi có thể vô tình loại một đơn khác với cùng amount mà tổng vẫn trông hợp lý. Không dùng tổng chung làm bằng chứng duy nhất.

## 9. Chi phí phụ thuộc số tệp bị tác động

Giả sử bảng có 1 TiB dữ liệu cơ sở, chia thành tệp 256 MiB theo giả định đơn giản:

```text
1.024 GiB × 1.024 / 256 = 4.096 tệp
```

Nếu mỗi thay đổi chạm vào 20 tệp khác nhau, phạm vi các tệp đó là:

```text
20 × 256 MiB = 5 GiB
```

Một cách ghi lại tệp có thể phải tạo khoảng 5 GiB thay thế, tùy mức thay đổi, nén và writer. Tìm vị trí các dòng cũng có chi phí đọc riêng; không được mặc định writer đã biết sẵn tệp cần sửa.

Một cách ghi biểu diễn xóa có thể tạo đầu ra nhỏ hơn ngay lúc tiếp nhận nhưng vẫn phải xác định phạm vi hoặc vị trí theo cơ chế. Reader và bảo trì còn công việc về sau.

### 9.1. Các yếu tố cần đo

| Yếu tố | Tác động cần xem |
| --- | --- |
| Số dòng thay đổi | Chưa đủ để dự báo số tệp phải chạm |
| Phân bố theo khóa và thời gian | Thay đổi tập trung khác rải trên lịch sử |
| Kích thước tệp | Ảnh hưởng ghi lại, song song và chi phí mở |
| Tỷ lệ dòng bị loại trong tệp | Có thể làm tăng dữ liệu đọc không còn đóng góp |
| Số cấu trúc thay đổi liên quan | Tăng công việc tra, đọc và hợp nhất |
| Mức đồng thời | Tác động bộ nhớ, xung đột và thời gian chờ |
| Cửa sổ giữ phiên bản | Tác động dung lượng còn giữ sau rewrite |
| Nhịp bảo trì | Tác động độ mới, chi phí và phần việc đang chờ |

### 9.2. Một ví dụ read amplification

Nếu một tệp 100 MiB chỉ còn 5 MiB dữ liệu sống theo cùng cơ sở đo, nhưng reader vẫn phải đọc toàn bộ 100 MiB trong tình huống giả định, tỷ lệ là 20 lần lượng sống đó.

Đây là mô hình đơn giản, không phải byte tính phí hay hành vi mọi reader. Pruning, cột được đọc và cách encoding có thể thay đổi lượng thực tế. Nó cho thấy vì sao giữ quá nhiều dòng đã bị loại có thể làm đường đọc tốn tài nguyên dù lượng ghi đầu nhỏ.

## 10. Compaction và dọn dữ liệu là hai trách nhiệm

### 10.1. Hợp nhất hoặc rewrite

Tác vụ có thể đọc dữ liệu cùng biểu diễn xóa, tạo tệp mới chỉ chứa trạng thái hợp lệ và công bố metadata tương ứng. Điều này giúp giảm phần hợp nhất hoặc dữ liệu dư cho reader sau đó.

Trong ví dụ, F1 có thể chứa O1, O3, O4 mới và O5. Nhưng F0 vẫn có thể còn được một snapshot cũ tham chiếu.

### 10.2. Dọn phiên bản và tệp hết mục đích

Một tác vụ vòng đời xác định phiên bản, metadata hoặc tệp nào không còn được giữ theo chính sách và có thể loại vật lý bằng cơ chế phù hợp.

Không được xóa F0 chỉ vì thấy F1 đã có. Cần biết lịch sử, reader đang chạy, consumer thay đổi, bản giữ riêng và những tham chiếu khác trong phạm vi hệ thống.

### 10.3. Vì sao chỉ dọn tệp cũ có thể chưa đủ?

Một tệp cơ sở đang được phiên bản hiện hành tham chiếu vẫn có thể chứa dòng đã bị deletion vector đánh dấu. Tệp đó không phải tệp không còn dùng chỉ vì một số dòng trong nó đã bị loại logic.

Tài liệu Delta Lake phân biệt việc áp dụng thay đổi vào tệp với việc dọn những tệp cũ sau đó. Không nên mặc định một lần tối ưu sẽ xử lý mọi dấu xóa, hoặc một lệnh dọn sẽ xóa được tệp còn đang có tham chiếu hợp lệ.

Cơ chế, điều kiện và thời hạn cụ thể phải theo định dạng cùng nền tảng. Bài không đưa ra một thời hạn dọn chung hoặc khuyến nghị bỏ các kiểm tra bảo vệ.

## 11. Xóa logic, xóa theo API và loại bỏ vật lý

Cần mô tả chính xác mục tiêu:

| Mục tiêu | Bằng chứng cần xem xét |
| --- | --- |
| Không hiển thị trong một sản phẩm | Giao diện áp dụng đúng điều kiện và quyền |
| Không thuộc trạng thái bảng hiện hành | Reader hiểu bảng không trả dòng sau commit |
| Không còn trong những phiên bản được phép đọc | Phiên bản và dữ liệu liên quan đã xử lý theo chính sách |
| Loại khỏi một phạm vi lưu trữ | Tệp, metadata và bản sao thuộc phạm vi đã được xử lý |
| Không xuất hiện lại khi phát lại hoặc phục hồi | Quy trình tái xử lý và nguồn đầu vào tôn trọng quyết định tương ứng |

Hudi có những thao tác được gọi soft delete và hard delete trong API. Phải đọc ý nghĩa cụ thể của chúng, đồng thời đánh giá riêng lịch sử và các bản sao còn giữ. Xem [Hudi Write Operations](https://hudi.apache.org/docs/write_operations/).

Tên “hard delete” của một thao tác bảng không tự là bằng chứng mọi byte ở backup, raw, tệp xuất hoặc hệ thống khác đã bị loại. Mục tiêu quản trị cần có phạm vi và người chịu trách nhiệm xác định.

### 11.1. Lịch sử và change feed

Một change feed có thể giữ thông tin xóa, ảnh trước hoặc những giá trị cũ theo khả năng cùng chính sách. Điều đó hữu ích cho downstream và truy vết, nhưng cũng thuộc phạm vi lưu giữ cần quản lý.

Không coi current snapshot là toàn bộ nơi dữ liệu có thể còn tồn tại. Cần xem raw, lịch sử bảng, feed, bảng dẫn xuất, cache và bản xuất phù hợp yêu cầu đã được chấp nhận.

## 12. Dữ liệu đã xóa có thể xuất hiện lại nếu thiếu quy tắc thứ tự

Giả sử O2 phiên bản 2 là thông báo xóa, nhưng sau đó nguồn gửi lại O2 phiên bản 1. Nếu bảng hiện hành không còn O2 và lệnh ghi coi mọi khóa chưa có là insert hợp lệ, O2 có thể xuất hiện lại.

Cần thiết kế theo hợp đồng nguồn, chẳng hạn:

- Giữ hoặc tham chiếu trạng thái phiên bản đủ để từ chối thay đổi cũ trong cửa sổ cần thiết.
- Áp dụng thứ tự nguồn và mốc đọc được kiểm soát.
- Có cơ chế phát lại cùng chính sách xóa khi phục hồi.
- Xác định rõ khi nào một khóa được phép tạo mới hoặc tái sử dụng.

Không mặc định cần giữ mọi tombstone vô thời hạn. Thời hạn và thông tin được giữ phải phù hợp khả năng replay, giới hạn nguồn và chính sách quản trị. Điều cần tránh là dọn trạng thái kiểm soát mà chưa xem tác động đến việc nhận lại.

### 12.1. Snapshot nguồn không có bản ghi chưa chắc là xóa

Một tệp hoặc API thiếu O2 có thể do phân trang, lọc, giao chưa đủ hoặc thay đổi phạm vi. Chỉ suy ra xóa từ sự vắng mặt khi nguồn cung cấp ảnh chụp đầy đủ cùng hợp đồng phù hợp.

Tương tự, xóa những dòng đích không nằm trong một batch tăng dần thường là sai: batch chỉ chứa phần thay đổi, không chứa toàn bộ đối tượng còn tồn tại.

## 13. Retry, xung đột và vị trí dòng

### 13.1. Nhận lại cùng thay đổi

Có commit nguyên tử không tự làm mọi thao tác nghiệp vụ idempotent. Nếu retry append lại U1 như một dòng mới không được nhận diện, O4 có thể bị nhân.

Cần khóa, phiên bản, định danh batch hoặc giao thức ghi phù hợp. Một lần thực hiện lại phải được kiểm tra theo ngữ nghĩa: nó tiếp tục thao tác cũ, bỏ qua thay đổi đã áp dụng hay tạo một thao tác mới hợp lệ?

### 13.2. Compaction trong lúc có delete

Nếu một writer xác định vị trí xóa trong F0, còn tác vụ khác thay F0 bằng F1, không thể tự áp vị trí cũ vào tệp mới. Cần validation, retry hoặc cơ chế phối hợp của bảng để bảo vệ tính đúng.

Đừng tự giải quyết xung đột bằng cách đổi tên file trong delete record. Cùng vị trí trong hai tệp khác nhau có thể là hai đối tượng hoàn toàn khác.

### 13.3. Backfill và luồng mới

Một backfill dùng phiên bản nguồn cũ không được ghi đè trạng thái hoặc dấu xóa mới hơn ngoài hợp đồng. Cần xác định phạm vi, mốc đầu vào, quy tắc so phiên bản và cách công bố.

Khi khóa phân vùng thay đổi, có thể cần loại bản cũ khỏi nhóm cũ và ghi bản mới vào nhóm mới. Chỉ thêm ở partition mới có thể để lại hai biểu diễn của cùng thực thể.

## 14. Kiểm tra reader và tính tương thích

Một ma trận cần ghi rõ:

| Reader hoặc writer | Điều cần chứng minh |
| --- | --- |
| Writer chính | Tạo biểu diễn xóa đúng với spec, catalog và cấu hình |
| Reader SQL phục vụ BI | Loại đúng dòng đã xóa, giữ đúng phiên bản cập nhật |
| Spark hoặc notebook | Đọc qua giao diện hiểu bảng, không bỏ qua metadata |
| Consumer tăng dần | Nhận đúng loại thay đổi theo hợp đồng và tiếp tục được sau retry |
| Tác vụ bảo trì | Hợp nhất mà không làm sai các dấu xóa hoặc reader đang dùng |
| Tác vụ phục hồi | Không khôi phục sai những trạng thái đã được loại theo phạm vi yêu cầu |

Bật một feature biểu diễn xóa có thể làm client cũ không tương thích. Cần kiểm tra chính xác phiên bản engine, connector và table feature trước khi thay đổi bảng dùng chung.

Không chọn reader chỉ vì nó đọc nhanh tệp cơ sở. Nếu nó không áp dụng phần thay đổi cần thiết, tốc độ đó không đáp ứng cùng sản phẩm.

## 15. Chọn chiến lược dựa trên workload

| Đặc điểm | Câu hỏi quyết định |
| --- | --- |
| Thay đổi ít, đọc rất nhiều | Có đáng đưa công việc hợp nhất vào ghi để reader đơn giản hơn không? |
| Cập nhật thường xuyên, cần độ trễ thấp | Có thể trì hoãn phần ghi cơ sở với reader và bảo trì đủ năng lực không? |
| Thay đổi rải rộng | Tìm vị trí cùng lượng tệp bị tác động là bao nhiêu? |
| Xóa phần lớn một phạm vi | Có thể bỏ tham chiếu hoặc rewrite để giảm lượng dữ liệu dư không? |
| Nhiều engine | Mọi reader bắt buộc có hiểu biểu diễn đang chọn không? |
| Nhiều writer | Xung đột, retry và bảo trì được phối hợp thế nào? |
| Yêu cầu loại vật lý | Quy trình nào xử lý dữ liệu cơ sở, lịch sử và bản sao trong phạm vi? |
| Nhóm nhỏ | Có đủ nguồn lực theo dõi và xử lý phần việc hợp nhất đang chờ không? |

Không dùng một tỷ lệ update cố định làm quy tắc chọn cho mọi hệ. Hai bảng cùng thay đổi 1% số dòng nhưng một bảng chạm rất ít tệp, bảng kia chạm hầu hết tệp sẽ có hành vi khác.

Nên đo chu kỳ đủ gồm ghi, đọc, bảo trì, lưu giữ và retry. Nếu thử nghiệm kết thúc trước compaction, có thể chưa tính phần lớn công việc của một phương án.

## 16. Bộ kiểm tra cho ví dụ năm đơn

Với dữ liệu ở phần 8, cần kiểm tra:

1. Trước thay đổi có năm khóa O1–O5, tổng 1.500.
2. Sau thay đổi có bốn khóa O1, O3, O4, O5, tổng 1.350.
3. O4 chỉ có phiên bản hiện hành 2 với amount 450.
4. Mọi reader bắt buộc trả cùng trạng thái hợp lệ.
5. Lặp cùng thay đổi không tăng dòng hoặc amount.
6. Gửi lại phiên bản cũ không làm O2 xuất hiện lại hoặc O4 lùi phiên bản.
7. Sau hợp nhất, kết quả hiện hành không đổi.
8. Snapshot cũ còn được giữ vẫn đọc đúng theo cam kết.
9. Sau dọn theo chính sách, khả năng đọc lịch sử được giới hạn đúng và không hỏng phiên bản hiện hành.
10. Nếu yêu cầu có phạm vi loại vật lý, có bằng chứng riêng cho phạm vi đó.

Cần đối soát theo khóa cùng thuộc tính, không chỉ so tổng và số dòng. Một bộ kiểm tra mở rộng có thể thêm dữ liệu lệch, thay đổi phân vùng, nhiều writer, consumer chậm và lỗi giữa các bước.

Trong dbt, cấu hình materialization hoặc incremental phải phù hợp cơ chế đích; trong Spark, hành vi writer phụ thuộc connector và cấu hình bảng. DataOps nối chúng với kiểm tra, lineage, quan sát phần việc bảo trì và kế hoạch phục hồi.

## 17. Hồ sơ quyết định cần ghi

Một quyết định về chiến lược ghi và xóa nên có:

- Grain, khóa cùng ngữ nghĩa update/delete của nguồn.
- Thao tác logic và phạm vi tác động.
- Biểu diễn vật lý cùng feature hoặc phiên bản được dùng.
- Catalog, engine, reader và writer đã kiểm chứng.
- Cơ chế idempotency, thứ tự và cạnh tranh.
- Chỉ số đọc, ghi, hợp nhất và dung lượng lưu giữ.
- Chính sách lịch sử, dọn và khả năng replay.
- Chủ sở hữu vận hành, quy trình lỗi và điều kiện xem lại.

Một thay đổi cấu hình để giảm ghi có thể tăng công việc reader hoặc yêu cầu nâng client. Nó cần được xem như quyết định có tác động đến hệ thống, không chỉ là một tham số cục bộ.

## 18. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| DELETE nghĩa là byte đã biến mất ngay | Có thể chỉ loại khỏi trạng thái hiện hành |
| CoW xóa ngay mọi tệp cũ | Phiên bản và hoạt động khác có thể còn tham chiếu |
| MoR không cần ghi lại dữ liệu bao giờ | Có thể cần hợp nhất hoặc rewrite về sau |
| Tombstone luôn có cùng nghĩa | Có thể ở mức bản ghi, nguồn, log hoặc tệp |
| Position delete chỉ cần số dòng | Cần đúng danh tính tệp và phạm vi phiên bản |
| Equality delete là NOT IN trên mọi dữ liệu | Cần quy tắc áp dụng và sequence theo spec |
| Deletion vector là cột is_deleted | Đây là những mức biểu diễn khác nhau |
| Đọc Parquet là đọc đúng bảng sau xóa | Reader phải hiểu metadata cùng cấu trúc bổ sung |
| Compaction nghĩa là đã loại vật lý mọi dấu vết cũ | Còn phải xét lịch sử và chính sách dọn |
| Có ACID thì retry không thể nhân bản | Tính nguyên tử khác ngữ nghĩa idempotent đầu cuối |
| Bản ghi không có trong batch là đã bị xóa | Phải biết batch có đầy đủ phạm vi hay chỉ tăng dần |

## 19. Bài tập tự đánh giá

Một bảng hiện hành có các dòng A=10, B=20, C=30 và D=40 trong cùng tệp F. Nguồn yêu cầu xóa B và cập nhật C thành 35. Writer chọn một cách biểu diễn chưa ghi lại ngay tệp F. Reader BI đọc qua bảng, còn notebook đọc mọi tệp dữ liệu trực tiếp. Sau đó compaction tạo tệp mới và một tác vụ dọn dự kiến xóa mọi tệp có ngày sửa cũ.

Hãy thực hiện:

1. Xác định tập dòng và tổng đúng sau thay đổi.
2. Mô tả cách biểu diễn loại B, loại C cũ và giữ C mới mà không áp sai dấu xóa.
3. Giải thích rủi ro của reader notebook.
4. Phân biệt công việc compaction với dọn dữ liệu.
5. Nêu thông tin cần biết trước khi xóa tệp F.
6. Viết một kiểm tra retry hoặc nhận lại phiên bản cũ.

**Gợi ý tự đối chiếu:** kết quả đúng là A=10, C=35, D=40, tổng 85 và ba dòng. Dấu loại cũ phải có phạm vi đúng tệp hoặc phiên bản theo cơ chế, không làm mất C mới. Reader bỏ qua metadata có thể vẫn thấy B và C cũ, đồng thời cộng thêm C mới. Compaction tạo cách biểu diễn hợp lệ gọn hơn nhưng tệp cũ có thể còn phục vụ lịch sử hoặc tác vụ đang dùng. Không dọn chỉ dựa ngày sửa; cần tham chiếu, chính sách và cơ chế bảng. Chạy lại không tăng dòng hoặc tổng, và một thay đổi nguồn cũ không được làm B xuất hiện lại hay C trở về 30 ngoài hợp đồng đã định.
