# Lựa chọn khóa phân vùng và phạm vi cần giữ thứ tự

Khóa phân vùng quyết định những thông điệp nào cần được đưa về cùng một miền xử lý và những thông điệp nào có thể được xử lý độc lập. Lựa chọn này ảnh hưởng đồng thời đến tính đúng đắn, mức song song, phân bố tải và cách khôi phục pipeline.

Trong một nền tảng dữ liệu, một luồng có thể phục vụ cả cập nhật trạng thái đơn hàng, tổng hợp chỉ số và lưu trữ vào lakehouse. Các tác vụ đó không nhất thiết cần cùng phạm vi thứ tự. Giữ thứ tự rộng hơn nhu cầu có thể làm nghẽn toàn hệ thống; giữ quá hẹp có thể làm trạng thái hoặc tác động nghiệp vụ bị áp dụng sai.

Bài học trình bày cách đi từ bất biến nghiệp vụ đến khóa phân vùng, đánh giá tải và duy trì hợp đồng thứ tự qua producer, broker, consumer và sink. Các ví dụ sử dụng mô hình broker có log chia partition; chi tiết bảo đảm của sản phẩm và cấu hình cụ thể phải được kiểm tra khi triển khai.

## 1. Bắt đầu từ câu hỏi: thứ tự của những gì?

Yêu cầu “hệ thống phải giữ thứ tự” chưa đủ để chọn khóa. Cần xác định tập thông điệp nào có quan hệ trước–sau và hậu quả nếu chúng bị đảo.

Ví dụ:

| Tác vụ | Phạm vi thường cần xem xét | Lý do |
|---|---|---|
| Xây dựng trạng thái hiện tại của đơn hàng | Một đơn hàng trong một tenant | Cập nhật cũ không được ghi đè trạng thái mới |
| Áp dụng các bước chuyển trạng thái bắt buộc | Một thực thể có chuỗi phiên bản | Bước sau có thể cần kết quả của bước trước |
| Ghi các giao dịch độc lập vào bảng sự kiện | Danh tính từng sự kiện; thứ tự có thể không phải điều kiện tính đúng | Quan trọng là không mất và không tạo tác động trùng |
| Tổng tiền theo sản phẩm và cửa sổ | Khóa nhóm phân tích và event time | Cần đúng tập sự kiện, cửa sổ và quy tắc cập nhật |
| Ghép các sự kiện của cùng phiên hoạt động | Một phiên theo định nghĩa nguồn | Cần đưa các sự kiện liên quan về cùng miền state |
| Cập nhật một số dư có quy tắc tuần tự | Phạm vi tài khoản hoặc sổ cái được thiết kế | Nhiều cập nhật cùng tác động vào một trạng thái |

Đây là điểm bắt đầu phân tích, không phải danh sách khóa dùng mặc định. Chẳng hạn, một hệ thống số dư có thể dùng sổ giao dịch bất biến và cơ chế khác thay vì chỉ tuần tự hóa theo tài khoản.

### 1.1. Phạm vi thứ tự và loại thứ tự là hai quyết định

Phạm vi trả lời “giữa những thông điệp nào”. Loại thứ tự trả lời “dựa vào dấu mốc nào”. Có thể cần xét:

- Thứ tự nghiệp vụ do nguồn có thẩm quyền tạo ra, chẳng hạn phiên bản 41 trước 42.
- Thứ tự ghi vào một partition của broker.
- Thứ tự consumer nhận dữ liệu.
- Thứ tự xử lý hoàn tất và commit vào sink.
- Thứ tự event time hoặc một quan hệ nhân quả giữa các sự kiện.

Những thứ tự này không tự đồng nhất. Broker có thể ghi đúng thứ tự mà producer gửi, nhưng producer đã gửi phiên bản 43 trước phiên bản 42. Consumer có thể nhận 42 rồi 43 nhưng các tác vụ bất đồng bộ lại hoàn tất 43 trước 42.

Một yêu cầu đầy đủ hơn là: “Đối với mỗi `(tenant_id, order_id)`, cập nhật trạng thái ở sink không được lùi phiên bản; nếu phép chuyển trạng thái yêu cầu đủ mọi bước thì phải phát hiện khoảng trống phiên bản và xử lý trước khi áp dụng bước kế tiếp”.

### 1.2. Chọn phạm vi nhỏ nhất đủ bảo vệ bất biến

Giả sử hai đơn hàng O101 và O102 không phụ thuộc nhau. Việc xử lý O101 trước O102 hay ngược lại không ảnh hưởng bất biến trạng thái của từng đơn. Đưa cả hai vào một miền tuần tự chung không tạo thêm giá trị cho yêu cầu đó, nhưng có thể làm chúng chờ nhau.

Ngược lại, nếu trạng thái toàn đơn hàng phụ thuộc mọi dòng hàng, tách từng dòng sang các miền độc lập chỉ để tăng tốc có thể phá điều kiện cập nhật nguyên khối của đơn hàng.

Phạm vi đúng phải xuất phát từ quan hệ dữ liệu, không phải từ việc một trường đang có sẵn hoặc tên trường trông có vẻ phân bố đều.

## 2. Khóa, partition và phạm vi state

Trong một cách định tuyến thông dụng, producer hoặc thư viện client biến khóa thành một partition:

```text
partition = route(serialized_key, routing_configuration)
```

Một mô hình minh họa là `hash(key_bytes) mod partition_count`. Đây không phải công thức bắt buộc của mọi broker hoặc partitioner.

Nếu cùng khóa được mã hóa giống nhau, dùng cùng quy tắc định tuyến và cùng topology tương ứng, các bản ghi của khóa đó có thể được đưa về cùng partition. Điều này tạo điều kiện để xử lý tuần tự trong phạm vi partition.

### 2.1. Cùng khóa không có nghĩa mọi thứ đã đúng thứ tự

Định tuyến cùng partition chỉ giải quyết một phần bài toán:

1. Nguồn cần xác định quan hệ trước–sau có thẩm quyền nếu nghiệp vụ cần quan hệ đó.
2. Producer cần gửi với khóa và cấu hình nhất quán.
3. Broker cung cấp bảo đảm thứ tự trong phạm vi mà nó hỗ trợ.
4. Consumer không được làm đảo tác động khi xử lý song song hoặc retry.
5. Sink cần ngăn cập nhật cũ hoặc tác động lặp làm sai dữ liệu.

Không thể dùng một khóa tốt để sửa thứ tự nghiệp vụ đã sai ở nguồn mà không có dữ kiện về phiên bản hoặc trình tự.

### 2.2. Nhiều khóa có thể chung một partition

Số khóa nghiệp vụ thường lớn hơn số partition. Hai khóa khác nhau có thể cùng ánh xạ vào một partition, kể cả khi hàm băm làm việc đúng.

Điều này không biến chúng thành cùng một thực thể. State tổng hợp vẫn phải dùng khóa nghiệp vụ đầy đủ; không dùng riêng partition ID làm khóa trạng thái đơn hàng. Partition là đơn vị phân phối và tiến độ của log, còn khóa nghiệp vụ xác định các trạng thái cần tách biệt.

Khi hai đơn hàng cùng partition, chúng dùng chung một luồng thứ tự ghi và có thể chia sẻ nút thắt xử lý. Tuy vậy, ứng dụng không nhất thiết cần quan hệ trước–sau giữa hai đơn đó.

### 2.3. Không có thứ tự toàn cục mặc định giữa các partition

Một consumer nhận bản ghi P0 trước bản ghi P1 không có nghĩa P0 xảy ra trước về nghiệp vụ. Tốc độ mạng, lịch thực thi và backlog có thể làm thay đổi thứ tự quan sát giữa các partition.

Nếu cần một thứ tự toàn cục, phải xác định cơ chế tạo và thực thi nó cùng chi phí tương ứng. Đưa toàn bộ dữ liệu vào một partition là một cách tạo miền log tuần tự rất rộng, nhưng giới hạn khả năng song song và vẫn chưa tự sửa thứ tự gửi sai từ nguồn.

Phần lớn thiết kế cần tìm các miền độc lập để giữ thứ tự cục bộ, thay vì yêu cầu một thứ tự chung cho mọi sự kiện trong hệ thống.

## 3. Đi từ bất biến đến khóa phân vùng

Một quy trình lựa chọn có thể thực hiện theo bốn bước.

### Bước 1: Viết điều kiện tính đúng

Ví dụ:

```text
Mỗi đơn hàng có danh tính (tenant_id, order_id).
Phiên bản trạng thái tăng trong phạm vi danh tính đó.
Một cập nhật cũ không được ghi đè phiên bản mới.
Các đơn hàng khác nhau có thể xử lý độc lập.
```

Nếu có tác động đòi hỏi đủ các bước, bổ sung yêu cầu không bỏ qua phiên bản thay vì chỉ nói “lấy bản mới nhất”.

### Bước 2: Xác định khóa nghiệp vụ đầy đủ

Nếu `order_id` chỉ duy nhất trong từng tenant, khóa chỉ gồm `order_id` là thiếu namespace. Hai tenant có thể cùng có đơn O101 nhưng không được dùng chung state.

Khóa ứng viên là:

```text
(tenant_id, order_id)
```

Khóa này cũng cần xuất hiện hoặc có thể đối chiếu với payload. Nếu metadata routing nói O101 nhưng payload nói O102, hệ thống cần nhận diện xung đột thay vì cập nhật state tùy ý.

### Bước 3: Đánh giá số khóa và phân bố tải

Khóa đúng nghiệp vụ chưa chắc có tải dễ phân phối. Cần xem số lượng khóa hoạt động, lưu lượng từng khóa, kích thước bản ghi và chi phí xử lý. Một đơn hàng có lưu lượng rất lớn vẫn có thể chi phối partition chứa nó.

### Bước 4: Xác định hợp đồng định tuyến và thay đổi

Ghi rõ cách mã hóa khóa, partitioner hoặc bảng ánh xạ, cách xử lý giá trị thiếu, số partition và cách thay đổi topology. Các producer khác nhau phải thực hiện cùng hợp đồng khi cần cùng khóa về cùng miền.

Nếu hệ thống sẽ thay khóa hoặc tăng partition, kế hoạch chuyển đổi cũng thuộc thiết kế ban đầu. Không chỉ ghi tên trường khóa trong tài liệu rồi để mỗi producer tự diễn giải.

## 4. Bộ dữ liệu thực hành về phân bố tải

Một nguồn sự kiện trạng thái đơn hàng có hai tenant và sáu đơn hàng hoạt động. Tất cả lưu lượng trong bảng là **lần giao mỗi giây**, đã bao gồm lưu lượng thực sự cần đưa qua đường xử lý minh họa. Đây là giả định học tập, không phải benchmark.

Giả sử bốn partition P0–P3, mỗi partition xử lý bền vững tối đa 300 lần giao/giây trong điều kiện bài tập. Chi phí trung bình một lần giao được coi như nhau để dễ so sánh; hệ thống thực phải đo theo tải đại diện.

| Tenant | Đơn hàng | Lưu lượng/giây |
|---|---|---:|
| T1 | O101 | 360 |
| T1 | O102 | 120 |
| T1 | O103 | 80 |
| T2 | O201 | 180 |
| T2 | O202 | 100 |
| T2 | O203 | 60 |
| **Tổng** | | **900** |

Bất biến cần bảo vệ là thứ tự cập nhật theo từng `(tenant_id, order_id)`. Các đơn khác nhau độc lập trong bài tập.

### 4.1. Phương án A: phân vùng theo tenant

Giả sử bảng định tuyến đưa T1 về P0 và T2 về P1:

| Partition | Khóa nhận vào | Tải/giây | So với năng lực 300 |
|---|---|---:|---|
| P0 | T1 | 560 | Vượt 260 |
| P1 | T2 | 340 | Vượt 40 |
| P2 | Không có | 0 | Còn trống |
| P3 | Không có | 0 | Còn trống |

Thứ tự mỗi đơn hàng có thể cùng nằm trong miền tenant, nhưng phạm vi rộng hơn nhu cầu. Nhiều đơn độc lập bị buộc dùng chung hai đường xử lý, trong khi hai partition khác không có tải.

Tổng năng lực lý thuyết là 1.200 lần giao/giây, lớn hơn tổng đầu vào 900, nhưng P0 và P1 vẫn quá tải. Không được dùng năng lực tổng để kết luận hệ thống còn dư cho mọi khóa.

### 4.2. Phương án B: phân vùng theo tenant và đơn hàng

Để tính cụ thể, bài sử dụng **bảng ánh xạ giả định R1**, không khẳng định đây là kết quả của một hàm băm cụ thể:

```text
(T1, O101) -> P0
(T1, O102) -> P1
(T1, O103) -> P2
(T2, O201) -> P3
(T2, O202) -> P1
(T2, O203) -> P2
```

Tải tương ứng:

| Partition | Đơn hàng | Tải/giây | So với năng lực 300 |
|---|---|---:|---|
| P0 | T1/O101 | 360 | Vượt 60 |
| P1 | T1/O102, T2/O202 | 220 | Còn 80 |
| P2 | T1/O103, T2/O203 | 140 | Còn 160 |
| P3 | T2/O201 | 180 | Còn 120 |

Phương án B phù hợp phạm vi thứ tự và phân bố tải tốt hơn A trong dữ kiện này. Tuy nhiên, O101 một mình đã vượt năng lực của một partition. Đổi sang khóa đơn hàng không tự giải quyết khóa nóng.

Nếu tốc độ luôn giữ như giả định và không có điều tiết, backlog P0 của phương án B tăng khoảng `360 - 300 = 60` lần giao/giây. Sau mười phút, phần tăng là `60 × 600 = 36.000` lần giao. Đây là phép tính mô hình đơn giản, chưa tính biến động hay quá trình retry.

### 4.3. Vì sao tăng số partition chưa chắc giúp O101?

Nếu vẫn phải đưa toàn bộ O101 vào một miền tuần tự có năng lực 300, thêm partition cho các khóa khác không chia được 360 lần giao/giây của O101. Cần đánh giá năng lực đường xử lý của một khóa hoặc thay đổi cách phân rã phép tính.

Các hướng có thể cân nhắc gồm tối ưu state/sink, xử lý theo lô mà vẫn giữ trình tự, tăng năng lực task chứa khóa hoặc tách những phần nghiệp vụ thực sự độc lập. Nếu tăng song song bằng cách phá phạm vi thứ tự, cần chứng minh một bất biến mới tương đương chứ không chỉ quan sát rằng throughput cao hơn.

### 4.4. Phương án C: thêm số ngẫu nhiên vào khóa

Khóa `(tenant_id, order_id, random_bucket)` có thể phân tán lưu lượng O101. Đổi lại, các cập nhật của cùng đơn có thể đi về nhiều partition và hoàn tất theo thứ tự khác nhau.

Phương án này không phù hợp trực tiếp với yêu cầu tuần tự theo đơn hàng. Nó chỉ có thể dùng khi thiết kế lại phép tính, chẳng hạn tính các phần có thể hợp nhất rồi đưa kết quả về một bước điều phối phù hợp. Bước hợp nhất vẫn cần giải quyết tính đúng đắn và có thể trở thành nút thắt mới.

Không thêm salt ngẫu nhiên vào khóa trạng thái chỉ để làm biểu đồ tải trông đều hơn.
## 5. Chuẩn hóa khóa như một hợp đồng dữ liệu

### 5.1. Khóa logic và byte của khóa

Producer thường định tuyến dựa trên biểu diễn byte, không dựa trên ý định của người viết ứng dụng. Hai producer cùng hiểu khóa là T1/O101 nhưng mã hóa khác nhau có thể tạo byte khác và đi vào partition khác.

Hợp đồng cần xác định:

- Trường nào cấu thành khóa và kiểu dữ liệu của từng trường.
- Trình tự các trường, encoding và quy tắc serialization.
- Cách biểu diễn số, giá trị rỗng và trường thiếu.
- Quy tắc phân biệt hoa thường hoặc chuẩn hóa Unicode nếu miền dữ liệu có yêu cầu đó.
- Phiên bản schema của khóa và cách phối hợp nâng cấp producer.

Không tự chuyển mọi ID sang chữ thường hoặc xóa khoảng trắng nếu nguồn xem chúng là ký tự có nghĩa. Chuẩn hóa phải theo hợp đồng định danh, không phải thao tác làm sạch tùy ý.

### 5.2. Tránh nối chuỗi gây va chạm danh tính

Giả sử khóa được tạo bằng `tenant + '|' + order`. Hai cặp:

```text
("a|b", "c")
("a", "b|c")
```

đều có thể thành chuỗi `a|b|c`. Đây là lỗi biểu diễn khóa, không phải va chạm băm giữa hai khóa hợp lệ.

Có thể dùng định dạng cấu trúc có schema, escaping rõ ràng hoặc encoding có độ dài trường. Nếu dùng JSON, các producer cần thống nhất byte serialization thay vì chỉ tạo hai đối tượng có cùng ý nghĩa. Khoảng trắng hoặc quy tắc biểu diễn khác nhau cũng có thể làm byte khác.

Ví dụ hợp đồng ở mức ý tưởng:

```text
Key schema k1:
    field 1: tenant_id, non-empty string
    field 2: order_id, non-empty string
    encoding: bộ mã hóa cấu trúc đã được thống nhất

Business identity:
    (tenant_id, order_id)
```

Phiên bản encoder cần được quản lý. Chỉ đổi cách serialization cũng có thể làm nhiều khóa đổi partition dù các trường nghiệp vụ không đổi.

### 5.3. Khóa thiếu hoặc thay đổi bất thường

Nếu mọi thông điệp thiếu `order_id` được gán vào khóa `unknown`, hệ thống có thể tạo một khóa nóng lớn và trộn nhiều thực thể trong cùng state nếu không kiểm tra tiếp.

Nếu thay bằng khóa ngẫu nhiên, thông điệp của cùng đơn hàng có thể bị phân tán và mất phạm vi thứ tự. Vì vậy, cần một chính sách lỗi rõ: từ chối, cách ly hoặc bổ sung từ một nguồn có thẩm quyền trước khi vào phép xử lý phụ thuộc thứ tự.

Không lấy trường thay đổi theo thời gian, chẳng hạn trạng thái hiện tại, làm thành phần khóa nếu muốn mọi trạng thái của cùng đơn ở cùng miền. Khóa `(tenant_id, order_id, status)` sẽ chia chính chuỗi cập nhật cần xử lý cùng nhau.

Cũng nên chọn ID ít làm lộ thông tin cá nhân khi xuất hiện trong log, metric và công cụ vận hành. Khóa định tuyến không cần chứa email hay số điện thoại chỉ vì các trường đó có vẻ dễ nhận diện.

## 6. Ví dụ: broker giữ thứ tự ghi nhưng nghiệp vụ vẫn sai thứ tự

Giả sử các đơn được định tuyến theo R1 ở mục 4. Bảng sau mô tả năm lần giao, với mọi timestamp thuộc **2026-05-01 UTC**. `revision` tăng trong phạm vi một đơn hàng, theo nguồn có thẩm quyền.

| Lần giao minh họa | Partition | Offset | Khóa | Event ID | Revision | Event time |
|---|---|---:|---|---|---:|---|
| r1 | P0 | 700 | T1/O101 | ord101-v41 | 41 | 10:00:01 |
| r2 | P1 | 900 | T1/O102 | ord102-v7 | 7 | 10:00:02 |
| r3 | P0 | 701 | T1/O101 | ord101-v43 | 43 | 10:00:04 |
| r4 | P0 | 702 | T1/O101 | ord101-v42 | 42 | 10:00:03 |
| r5 | P0 | 703 | T1/O101 | ord101-v42 | 42 | 10:00:03 |

r5 là bản sao cùng nội dung nghiệp vụ của r4. Bảng chỉ đưa ra một trình tự quan sát minh họa; không tạo một bảo đảm thứ tự chung giữa offset 700 của P0 và offset 900 của P1. Offset chỉ được so sánh theo phạm vi partition tương ứng.

Trong P0, broker có thể giao đúng thứ tự offset:

```text
700 -> 701 -> 702 -> 703
```

Nhưng trình tự phiên bản quan sát của O101 là:

```text
41 -> 43 -> 42 -> 42
```

Khóa đúng đã đưa O101 về cùng partition. Nó chưa làm các phiên bản tự biến thành 41, 42, 43 và cũng chưa loại bản sao.

### 6.1. Khi mỗi thông điệp là một ảnh trạng thái đầy đủ

Nếu từng revision chứa ảnh trạng thái đầy đủ có thẩm quyền, mục tiêu có thể chỉ là giữ trạng thái mới nhất:

```text
incoming_revision > stored_revision:
    áp dụng ảnh trạng thái mới

incoming_revision == stored_revision:
    kiểm tra bản sao hoặc xung đột nội dung

incoming_revision < stored_revision:
    không cho trạng thái cũ ghi đè trạng thái mới
```

Theo hợp đồng đó, có thể giữ revision 43 khi revision 42 đến sau. Tuy nhiên, việc dùng ảnh trạng thái mới nhất phải thực sự đủ cho ứng dụng; nó không tái hiện mọi hành động trung gian đã bị bỏ qua.

Event time không nhất thiết thay được revision. Đồng hồ có thể lệch, hai cập nhật có thể cùng timestamp hoặc timestamp có ngữ nghĩa khác với thứ tự commit nguồn. Nếu nguồn đã cung cấp revision có thẩm quyền theo thực thể, hãy sử dụng đúng phạm vi của nó.

### 6.2. Khi mỗi thông điệp là một bước chuyển bắt buộc

Nếu revision 43 cần kết quả của bước 42, ứng dụng phải phát hiện khoảng trống sau 41. Có thể giữ 43 trong bộ đệm có giới hạn, chờ 42, yêu cầu bổ sung từ nguồn hoặc xây dựng lại state.

Cần có timeout, giới hạn bộ đệm và đường xử lý ngoại lệ. Chờ vô thời hạn một phiên bản không bao giờ đến sẽ giữ state và chặn khóa đó mãi mãi.

Không áp dụng quy tắc “lấy revision lớn nhất” cho mọi luồng. Nó phù hợp với một số mô hình ảnh trạng thái, nhưng có thể làm mất bước chuyển hoặc tác động bắt buộc trong mô hình khác.

### 6.3. Bản sao là một trục xử lý riêng

r4 và r5 có cùng Event ID và cùng payload nghiệp vụ. Thứ tự partition không ngăn chúng cùng xuất hiện. Khi tạo tác động, cần nhận diện sự kiện hoặc thao tác đã được áp dụng.

Nếu cùng revision nhưng payload khác nhau, đó là xung đột cần quy tắc phân giải, không được mặc định rằng bản đến sau đúng hơn. Nếu một sự kiện chỉnh sửa hợp lệ cần thay nội dung cũ, hợp đồng nên thể hiện bằng phiên bản hoặc sự kiện điều chỉnh rõ ràng.

Bộ dữ liệu này có năm lần giao nhưng bốn sự kiện logic: ba revision của O101 và một revision của O102. Số partition, thứ tự offset và số sự kiện logic là các khái niệm khác nhau.

## 7. Producer phải bảo vệ điều gì?

### 7.1. Nhiều producer có thể cùng gửi một khóa

Hai tiến trình cùng gửi O101 về P0 sẽ được broker tuyến tính hóa theo cơ chế ghi của nó. Thứ tự ghi đó không tự chứng minh tiến trình nào tạo cập nhật có thẩm quyền trước về nghiệp vụ.

Nếu nghiệp vụ cần revision tăng tuần tự, nguồn cần một cách cấp hoặc xác định revision nhất quán trong phạm vi đơn hàng. Cùng một đơn được hai nguồn tự tăng bộ đếm độc lập có thể tạo revision bằng nhau nhưng nội dung khác nhau.

Một bảng outbox gắn sự kiện với giao dịch nguồn có thể giúp tránh khoảng trống giữa cập nhật cơ sở dữ liệu và ghi nhận sự kiện cần phát. Tuy nhiên, quá trình chuyển sự kiện từ outbox sang broker vẫn phải giữ các bảo đảm thứ tự và retry cần thiết. Chỉ có outbox chưa thay thế toàn bộ hợp đồng phân vùng.

### 7.2. Batching, retry và số yêu cầu đang gửi

Producer có thể gom batch và gửi bất đồng bộ. Cấu hình retry, mức song song và cơ chế nhận diện bản ghi lặp có thể ảnh hưởng thứ tự quan sát khi xảy ra lỗi.

Vì các broker và client có bảo đảm khác nhau, cần kiểm tra đúng phạm vi: một producer hay nhiều producer, một partition hay nhiều partition, một phiên kết nối hay sau khi khởi động lại. Không giả định cơ chế chống ghi trùng ở producer tự tạo thứ tự nghiệp vụ giữa nhiều dịch vụ độc lập.

Event ID nên ổn định qua retry để bên nhận vẫn nhận diện được cùng sự kiện. Mã một lần gửi có thể thay đổi để truy vết, nhưng không nên thay danh tính nghiệp vụ của sự kiện.

### 7.3. Điều kiện có thể làm cùng khóa đi khác partition

Ngay cả khi trường khóa logic giữ nguyên, định tuyến có thể thay đổi do:

- Byte serialization của khóa khác nhau giữa producer.
- Dùng partitioner khác hoặc có chỉ định partition tường minh.
- Thay số partition trong một cơ chế băm phụ thuộc số lượng đó.
- Thay bảng ánh xạ hoặc phiên bản quy tắc routing.
- Một producer không gửi khóa trong khi producer khác có gửi.

Nên quan sát phiên bản routing và đối chiếu các producer. Nếu phát hiện cùng thực thể đang xuất hiện ở hai miền, phải tìm nguyên nhân trước khi chỉ tăng số consumer.

## 8. Consumer nhận đúng thứ tự nhưng có thể tạo tác động sai thứ tự

Một task đọc tuần tự từ partition rồi đẩy từng bản ghi vào một thread pool chung có thể làm các tác vụ hoàn tất đảo nhau. Bản ghi đơn giản xử lý xong trước bản ghi cần tra cứu chậm, dù nó được đọc sau.

### 8.1. Tuần tự trong partition

Cách đơn giản là chỉ xử lý và hoàn tất một bản ghi hoặc batch có kiểm soát tại một thời điểm trong partition. Mô hình dễ lý giải nhưng có thể gây chờ giữa các khóa độc lập cùng partition.

Nếu dùng batch, vẫn cần xác định thứ tự áp dụng trong batch, cách xử lý lỗi từng phần và điểm tiến độ có thể commit. Một batch không tự biến mọi tác động bên trong thành một giao dịch.

### 8.2. Tuần tự theo khóa trong một partition

Có thể tăng song song giữa các khóa độc lập bằng hàng đợi theo khóa:

```text
P0 reader
    -> hàng đợi O101 -> worker tuần tự cho O101
    -> hàng đợi O109 -> worker tuần tự cho O109
    -> hàng đợi O118 -> worker tuần tự cho O118
```

Thiết kế này phải bảo đảm không có hai worker đồng thời giữ cùng khóa, có giới hạn số hàng đợi/bộ đệm và có cách bàn giao khi consumer mất quyền sở hữu partition.

Khi rebalance, task cũ có thể còn tác vụ bất đồng bộ đang chạy. Cần dừng nhận thêm, hoàn tất hoặc hủy đúng cách và ngăn tác vụ cũ tiếp tục ghi sau khi task mới tiếp quản. Chỉ đổi assignment ở broker không tự hủy các lệnh ghi bên ngoài đã được khởi chạy.

### 8.3. Commit tiến độ phải tính phần chưa hoàn tất

Xét một partition có offset 100 và 101. Offset 100 chưa ghi đích xong, còn 101 đã hoàn tất. Nếu commit “offset tiếp theo = 102”, quá trình khôi phục có thể bỏ qua 100 dù tác động của nó chưa bền vững.

Theo quy ước offset tiếp theo cần đọc, frontier an toàn vẫn là 100 cho tới khi toàn bộ phần trước 101 đã hoàn tất theo hợp đồng. Khi xử lý song song, cần theo dõi đoạn hoàn tất liên tiếp hoặc dùng cơ chế checkpoint của engine gắn với state và đầu ra.

Bài học ở đây không chỉ là giữ thứ tự đọc. Tiến độ, state và tác động đích phải nhất quán khi lỗi xảy ra giữa các bước.

### 8.4. Sink là nơi cần bảo vệ lần cuối

Một sink dùng “bản ghi đến sau thắng” có thể cho revision 42 ghi đè 43 khi các lệnh ghi hoàn tất đảo nhau. Có thể cần điều kiện cập nhật theo revision, khóa duy nhất của sự kiện hoặc giao dịch gắn nhận diện với tác động.

Điều kiện revision lớn hơn phù hợp việc giữ ảnh trạng thái mới nhất, nhưng không tự thực hiện đầy đủ một chuỗi chuyển trạng thái. Với mô hình bước chuyển bắt buộc, cần kiểm tra phiên bản kỳ vọng và phân giải khoảng trống.

Khóa phân vùng giảm xung đột và tạo miền tuần tự; nó không thay thế mọi ràng buộc ở nơi dữ liệu được ghi bền vững.
## 9. Thay số partition hoặc đổi khóa là thay đổi hợp đồng định tuyến

### 9.1. Cùng khóa có thể đổi nơi đến khi topology đổi

Trong công thức minh họa `hash(key) mod N`, giả sử một khóa có giá trị băm 11:

```text
N = 4: 11 mod 4 = 3
N = 6: 11 mod 6 = 5
```

Khóa đó chuyển từ P3 sang P5. Ví dụ này độc lập với bảng ánh xạ R1, chỉ nhằm cho thấy vì sao số partition có thể ảnh hưởng routing.

Nếu revision 20 còn nằm ở partition cũ, còn revision 21 đã vào partition mới, hai đường có thể được đọc với tốc độ khác nhau. Bản mới có thể tạo tác động trước bản cũ. Tăng partition không tự tạo một hàng rào giữa hai lịch sử của cùng khóa.

Một số thiết kế routing dùng ánh xạ ổn định hoặc tầng trung gian để giảm số khóa phải chuyển. Điều đó giúp kiểm soát di chuyển, nhưng vẫn cần giao thức chuyển quyền xử lý của các khóa thực sự đổi nơi.

### 9.2. Tách thay đổi định tuyến với mở rộng consumer

Thêm consumer để nhận lại các partition đang có không nhất thiết đổi partition mà một khóa được ghi vào. Nó có thể thay chủ sở hữu xử lý, state cần nạp và các tác vụ đang chạy dở.

Thay số partition, thay partitioner hoặc thay byte khóa có thể đổi nơi ghi mới của một khóa. Hai loại thay đổi này đều cần xử lý bàn giao, nhưng không có cùng tác động lên lịch sử nguồn.

Trong mô hình một partition chỉ có một chủ sở hữu trong một consumer group tại một thời điểm, số partition giới hạn số đơn vị đọc đồng thời ở cấp assignment. Một task vẫn có thể có song song nội bộ nếu thiết kế cho phép; việc đó không tự làm một khóa tuần tự được chia đều cho nhiều task độc lập.

### 9.3. Một phương án bàn giao có hàng rào

Một kế hoạch chuyển từ routing E1 sang E2 có thể cần:

1. Xác định tập khóa hoặc phạm vi sẽ chuyển, phiên bản routing và vị trí nguồn liên quan.
2. Ngăn producer cũ tiếp tục phát theo E1 cho phạm vi đang chuyển bằng cơ chế điều phối có hiệu lực.
3. Chốt mốc dữ liệu cũ cần xử lý và hoàn tất các tác động đang chạy dở tới mốc đó.
4. Chuyển hoặc xây dựng lại state cùng phiên bản tiến độ tương ứng, nếu state phụ thuộc vị trí xử lý.
5. Kích hoạt routing và chủ sở hữu mới; sink phân biệt quyền ghi để tác vụ cũ không ghi muộn.
6. Theo dõi bản sao, khoảng trống phiên bản, khóa xuất hiện ở hai miền và kết quả sau chuyển.

Đây là khung suy nghĩ, không phải chuỗi lệnh dùng chung. Một hệ thống có thể dùng topic thế hệ mới, các bucket ổn định hoặc cơ chế rescale state của engine. Cần chọn quy trình tương thích với nguồn, broker và runtime đang sử dụng.

Nếu chỉ đổi cấu hình lần lượt ở nhiều producer, trong một khoảng thời gian cùng khóa có thể được gửi theo cả E1 và E2. Cần xác định có cho phép giai đoạn đó không và cách giữ tính đúng. Ghi hai bản sang hai nơi cũng tạo bài toán bản sao và điều phối, không tự trở thành chiến lược di chuyển an toàn.

### 9.4. Replay qua topology mới

Một replay có thể đọc từ các partition cũ rồi repartition theo khóa mới. Khi đó, phải giữ danh tính sự kiện và tham chiếu vị trí gốc, không coi offset mới là danh tính nghiệp vụ mới.

Cũng cần biết kết quả replay được tính vào state sạch hay state đang sống. Nếu vừa thay khóa vừa tiếp tục một state cũ chưa chuyển đổi, một thực thể có thể bị chia thành hai state hoặc bị tính lặp.

Dữ liệu lịch sử không tự cần giữ nguyên số partition vật lý ban đầu, nhưng những bất biến nghiệp vụ và điều kiện tái tạo trạng thái vẫn phải được bảo vệ. Mục tiêu là duy trì đúng ý nghĩa dữ liệu khi đổi cách phân phối.

## 10. Mỗi giai đoạn có thể cần một khóa khác nhau

Khóa phù hợp cho nguồn trạng thái không nhất thiết là khóa phù hợp cho mọi phép phân tích phía sau.

### 10.1. Từ đơn hàng sang tổng hợp sản phẩm

Luồng gốc có thể dùng `(tenant_id, order_id)` để cập nhật trạng thái đơn. Một nhánh phân tích doanh số theo sản phẩm lại cần nhóm theo `(tenant_id, product_id, window)`.

Có thể tạo một bước repartition hoặc shuffle tại ranh giới phép tính. Khi đó, các bản ghi liên quan đến sản phẩm được đưa tới miền tổng hợp mới. Danh tính sự kiện, event time và nguồn gốc vẫn cần giữ để khử trùng, gán cửa sổ và đối soát.

Không nên đổi khóa của luồng gốc thành sản phẩm chỉ để thuận tiện cho dashboard nếu điều đó phá phạm vi trạng thái đơn hàng. Tách nhánh hoặc thêm ranh giới phân phối giúp mỗi tác vụ có hợp đồng phù hợp.

Với các giao dịch độc lập có thể cộng, thứ tự ghi toàn cục thường không phải điều kiện chính của phép tổng. Tuy nhiên, dữ liệu lặp, điều chỉnh, cập nhật cửa sổ và loại số học vẫn phải được xử lý đúng. “Không cần thứ tự toàn cục” không có nghĩa có thể bỏ mọi điều kiện tính đúng khác.

### 10.2. Join cần đồng vị trí theo khóa ghép

Nếu đơn hàng cần ghép thông tin khách hàng theo `(tenant_id, customer_id)`, một đầu vào đang phân vùng theo đơn hàng chưa chắc đồng vị trí với luồng hồ sơ khách hàng. Phép join có thể cần phân phối lại, tra cứu một bảng tham chiếu hoặc cơ chế khác.

Sau join, nếu đầu ra lại dùng để cập nhật trạng thái đơn hàng, có thể cần đưa về khóa đơn hàng. Cần mô tả từng ranh giới và bảo đảm không dựa vào thứ tự quan sát ngẫu nhiên từ các partition đầu vào.

Đồng vị trí theo khóa ghép cũng chưa đủ cho mọi join streaming. Quan hệ thời gian, phiên bản dữ liệu tham chiếu, watermark và thời hạn state vẫn quyết định bản ghi nào được phép ghép và giữ bao lâu.

### 10.3. Partition của broker không đồng nhất với partition lưu trữ

Bảng lakehouse có thể được tổ chức theo ngày sự kiện hoặc một chiến lược bố trí dữ liệu khác. Đó là quyết định phục vụ lưu trữ và truy vấn, không tự tạo thứ tự cập nhật như partition log của broker.

Không đưa toàn bộ dữ liệu ngày hôm nay vào cùng khóa broker chỉ vì bảng đích được phân vùng theo ngày. Cũng không giả định thứ tự file hoặc thứ tự hàng được đọc từ kho dữ liệu sẽ giữ nguyên thứ tự broker.

Khi dữ liệu đi tiếp qua Spark, các mô hình SQL hoặc dbt để tạo bảng phân tích, cần giữ khóa nghiệp vụ và quy tắc chọn phiên bản trong mô hình dữ liệu. Tính duy nhất của sự kiện, phạm vi cửa sổ và phiên bản trạng thái vẫn phải có thể kiểm tra sau các bước biến đổi.

## 11. Quan sát tải và phát hiện vi phạm phạm vi thứ tự

| Nhóm quan sát | Ví dụ dữ liệu cần thu | Câu hỏi giải quyết |
|---|---|---|
| Tải từng partition | Lần giao, byte, thời gian xử lý, backlog | Có partition nóng bị che bởi số trung bình không? |
| Tải theo khóa | Top khóa theo tốc độ, byte và chi phí | Nút thắt là khóa đơn lẻ hay nhiều khóa cùng nơi? |
| Danh tính và revision | Bản sao, revision lùi, khoảng trống, xung đột | Có vấn đề thứ tự nghiệp vụ hoặc retry không? |
| Routing | Phiên bản encoder/partitioner, partition quan sát | Các producer có dùng cùng hợp đồng không? |
| Consumer | Tác vụ đang chạy, hàng đợi theo khóa, frontier commit | Hoàn tất bất đồng bộ có vượt phần chưa bền vững không? |
| Bàn giao | Rebalance, epoch sở hữu, lần ghi bị từ chối | Có tác vụ cũ tiếp tục ghi sau chuyển quyền không? |
| Sink | Xung đột phiên bản, lỗi điều kiện cập nhật, tác động lặp | Lớp cuối có bảo vệ đúng bất biến không? |

Đếm số hàng từng partition chưa đủ nếu một loại sự kiện có payload lớn hoặc cần phép join đắt hơn. Hai partition cùng 200 lần giao/giây có thể có chi phí rất khác nhau.

Cũng không nên xuất metric có một nhãn riêng cho mọi order ID không giới hạn. Có thể dùng thống kê top khóa, lấy mẫu và log truy vết có kiểm soát để tìm điểm nóng mà vẫn giữ chi phí quan sát hợp lý.

Một spike revision lùi cần được phân biệt với replay được lên kế hoạch. Nếu job replay có danh tính và đích riêng, sẽ dễ phân tích hơn việc trộn tất cả vào cùng chỉ số của luồng trực tiếp.

### 11.1. Điều tra một partition bị lag

Trước hết xác định đầu vào tăng, bản ghi lớn hơn, sink chậm, retry nhiều hay một khóa trở nên quá nóng. Sau đó xem phân bố khóa và backlog, không chỉ CPU trung bình toàn cụm.

Trong phương án B của bài, P0 quá tải do riêng O101. Chuyển một vài khóa nhỏ từ các partition khác không làm giảm 360 lần giao/giây của O101. Cần cải thiện đường xử lý của khóa đó hoặc phân rã nghiệp vụ có chứng minh.

Nếu chỉ một khóa gây nghẽn, cho phép các khóa độc lập cùng partition tiếp tục xử lý có thể giảm ảnh hưởng lan rộng. Tuy nhiên, vẫn phải giữ frontier tiến độ và khả năng khôi phục đúng; không commit vượt phần chưa hoàn tất chỉ để số lag trông nhỏ hơn.

## 12. Bản ghi quyết định thiết kế

Một quyết định phân vùng có thể được ghi ngắn gọn bằng các trường sau:

```text
Mục tiêu:
    xây dựng trạng thái đơn hàng theo revision nguồn

Phạm vi danh tính:
    tenant_id + order_id

Khóa routing:
    schema k1, mã hóa cấu trúc theo hợp đồng chung

Thứ tự có thẩm quyền:
    revision tăng trong từng danh tính đơn hàng

Xử lý sai thứ tự:
    ảnh trạng thái hoặc chuỗi chuyển trạng thái theo mô hình đã chọn

Bản sao/xung đột:
    event_id ổn định; cùng ID khác payload đi quy trình phân giải

Song song:
    độc lập giữa các đơn; không xử lý đồng thời cùng đơn ngoài giao thức cho phép

Khóa nóng:
    đo theo khóa và chi phí; có giới hạn hàng đợi và kế hoạch xử lý

Thay topology:
    routing có phiên bản, bàn giao state và quyền ghi có hàng rào

Đích:
    khóa/phiên bản phù hợp; tiến độ khôi phục gắn với tác động bền vững
```

Bản ghi này giúp producer, nhóm xử lý streaming và nhóm kho dữ liệu dùng cùng định nghĩa. Nó cũng tạo tiêu chí để kiểm chứng khi thay client, mở rộng consumer hoặc thay mô hình dữ liệu.
## 13. Bài tập tự thực hành

Dùng dữ liệu tải và ánh xạ R1 ở mục 4, cùng chuỗi revision ở mục 6. Các tình huống độc lập, không cộng dồn thay đổi giữa các câu.

### Bài 1: Chọn phạm vi thứ tự

Yêu cầu là bảo vệ trạng thái từng đơn hàng; order ID chỉ duy nhất trong tenant. So sánh ba khóa: `tenant_id`, `order_id` và `(tenant_id, order_id)`. Nêu rủi ro hoặc hạn chế của từng khóa.

### Bài 2: Tính tải và xác định nút thắt

Tính tải bốn partition theo R1. Partition nào vượt năng lực 300 lần giao/giây? Nếu tốc độ cố định, backlog của partition đó tăng bao nhiêu trong mười phút? Vì sao năng lực tổng 1.200 vẫn không đủ để kết luận không có lag?

### Bài 3: Tách khóa nóng

Một người đề xuất đưa mỗi sự kiện O101 vào một bucket ngẫu nhiên. Nếu yêu cầu là áp dụng các bước chuyển trạng thái của O101 tuần tự, đề xuất đó thiếu điều kiện gì? Nêu một hướng cần đánh giá trước khi thay khóa.

### Bài 4: Broker và thứ tự nghiệp vụ

P0 chứa revision 41, 43, 42, 42 theo thứ tự offset. Nếu mỗi revision là ảnh trạng thái đầy đủ, có thể bảo vệ trạng thái mới nhất như thế nào? Nếu mỗi revision là bước chuyển bắt buộc thì cần xử lý khác ở đâu?

### Bài 5: Mã hóa khóa

Vì sao phép nối bằng dấu `|` có thể làm cặp `("a|b", "c")` và `("a", "b|c")` trùng khóa? Chỉ đổi sang JSON ở từng producer đã đủ hay chưa?

### Bài 6: Tiến độ xử lý song song

Offset 100 còn chưa ghi bền vững, offset 101 đã hoàn tất. Theo quy ước offset tiếp theo cần đọc, có thể commit 102 không? Điểm tiến độ bảo thủ cần giữ là gì nếu mọi offset trước 100 đã hoàn tất?

### Bài 7: Đổi số partition

Một routing minh họa có `hash(key) = 11` và dùng phép chia dư. Khi tăng từ bốn lên sáu partition, khóa đi từ đâu tới đâu? Nếu bản cũ còn ở partition trước và bản mới đã vào partition sau, cần chú ý điều gì?

### Bài 8: Khóa cho các giai đoạn khác nhau

Luồng trạng thái đơn hàng dùng `(tenant_id, order_id)`. Một nhánh muốn tổng hợp theo sản phẩm và ngày event time. Có nên đổi khóa của toàn bộ luồng gốc thành sản phẩm không? Hãy nêu một thiết kế ranh giới hợp lý.

### Bài 9: Chứng minh thứ tự được bảo vệ

Một nhóm chỉ kiểm tra rằng các thông điệp cùng order ID đều vào cùng partition rồi kết luận sink không thể lùi trạng thái. Hãy nêu ba yếu tố khác cần kiểm tra trên đường từ nguồn tới sink.

## 14. Tự đối chiếu

**Bài 1.** Khóa tenant rộng hơn phạm vi cần bảo vệ và dễ tập trung nhiều đơn độc lập. Khóa chỉ có order ID thiếu namespace, có thể trùng giữa các tenant. Cặp tenant và order ID phù hợp danh tính của bài, nhưng vẫn cần hợp đồng encoding, revision, xử lý lặp và đánh giá tải.

**Bài 2.** P0 bằng 360, P1 bằng 220, P2 bằng 140, P3 bằng 180 lần giao/giây. P0 vượt 60; sau 600 giây backlog tăng khoảng 36.000 lần giao theo mô hình. Năng lực còn trống ở các partition khác không tự chuyển sang xử lý một khóa đang phải nằm trong P0.

**Bài 3.** Bucket ngẫu nhiên chia cùng miền thứ tự sang nhiều nơi. Cần chứng minh các phần độc lập hoặc có cơ chế hợp nhất/điều phối giữ được bất biến. Có thể đánh giá tối ưu đường xử lý một khóa, batching có thứ tự hoặc phân rã nghiệp vụ trước; chỉ tăng phân tán không đủ.

**Bài 4.** Với ảnh trạng thái đầy đủ, có thể giữ revision cao nhất có thẩm quyền, không cho 42 ghi đè 43, đồng thời kiểm tra bản sao và xung đột. Với chuỗi bước bắt buộc, sau 41 cần phát hiện thiếu 42, giữ hoặc phân giải 43 theo chính sách trước khi áp dụng. Không dùng quy tắc bỏ phiên bản cũ để âm thầm mất bước chuyển.

**Bài 5.** Cả hai cặp có thể thành cùng chuỗi `a|b|c`, làm mất ranh giới trường. Cần encoding cấu trúc hoặc escaping/độ dài trường rõ ràng. Dùng JSON vẫn cần thống nhất schema và byte serialization, gồm thứ tự, encoding và quy tắc biểu diễn; không chỉ thống nhất ý nghĩa đối tượng.

**Bài 6.** Không commit 102 trong tình huống đã nêu. Frontier an toàn là 100 cho đến khi phần chưa hoàn tất được ghi bền vững theo hợp đồng. Commit vượt có thể làm khôi phục bỏ qua offset 100.

**Bài 7.** Khóa chuyển từ P3 sang P5. Hai lịch sử có thể được xử lý không đồng bộ, nên bản mới hoàn tất trước bản cũ. Cần routing có phiên bản, mốc bàn giao, state tương ứng và cơ chế ngăn chủ sở hữu cũ tiếp tục ghi ngoài quyền.

**Bài 8.** Có thể giữ luồng gốc theo khóa đơn hàng, rồi tạo nhánh repartition theo tenant và sản phẩm cho phép tổng hợp. Ngày/cửa sổ được xác định từ event time theo hợp đồng. Danh tính sự kiện và nguồn gốc vẫn được giữ để khử trùng và đối soát. Partition lưu trữ của bảng phân tích là một quyết định khác.

**Bài 9.** Cần kiểm tra thứ tự/revision có thẩm quyền ở nguồn, hành vi producer khi gửi đồng thời hoặc retry, tác động của xử lý bất đồng bộ tại consumer, quy tắc bàn giao và commit, cùng điều kiện cập nhật phiên bản ở sink. Chỉ riêng định tuyến cùng partition không chứng minh toàn bộ các bước đó.

## 15. Áp dụng quyết định vào pipeline

Chọn khóa bắt đầu từ bất biến: những cập nhật nào cùng tác động lên một trạng thái và cần thứ tự nào để áp dụng đúng. Sau đó mới đánh giá cách định tuyến, tải từng khóa, mức song song và chi phí của việc giữ miền tuần tự đó.

Trong bài tập, `(tenant_id, order_id)` tạo phạm vi phù hợp hơn khóa tenant, nhưng O101 vẫn quá nóng đối với năng lực giả định. Chuỗi revision 41, 43, 42 cho thấy cùng partition không sửa thứ tự nghiệp vụ sai, còn ví dụ offset 100–101 cho thấy xử lý song song có thể làm sai tiến độ khôi phục.

Một thiết kế hoàn chỉnh cần hợp đồng khóa nhất quán từ producer, miền thứ tự được bảo vệ trong consumer, điều kiện ghi bền vững ở sink và kế hoạch chuyển đổi khi topology thay đổi. Các nhánh phân tích có thể dùng khóa khác tại ranh giới rõ ràng, đồng thời giữ danh tính và ngữ nghĩa thời gian để kết quả vẫn kiểm chứng được.