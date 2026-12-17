# Phân biệt chỗ trống thực tế và chỗ đang được giữ

> **Trọng tâm bài học:** Phân biệt chỗ chưa có đăng ký chính thức, chỗ đang được giữ và chỗ chưa cam kết trong từng lớp học phần. **Nguyên tắc cốt lõi:** Mỗi chỗ chỉ có một cam kết có hiệu lực tại một thời điểm; số chỗ chưa cam kết vẫn phải được phân bổ theo quyền ưu tiên và điều kiện học vụ của đúng chính sách.

## Mục tiêu học tập

- Tính C, E, H, V và F từ các lần đăng ký, giữ chỗ và mốc hết hạn cụ thể.
- Phân biệt giữ chỗ cá nhân, mục danh sách chờ và chỉ tiêu dành cho nhóm để tránh đếm trùng.
- Mô tả chuyển đổi giữ chỗ thành lần đăng ký, bao gồm xác nhận sát hạn và gửi lại yêu cầu.
- Kiểm chứng điều kiện học vụ theo cơ sở, kỳ học, chương trình của khóa và phiên bản chính sách khi xác nhận.
- Thiết kế tiêu chí nghiệm thu cho tranh suất cuối, lỗi thông báo và thay đổi sức chứa mà không làm mất dấu cam kết đã cấp.

## 1. Vì sao danh sách chưa đủ sĩ số nhưng vẫn không đăng ký được?

Một lớp học phần có sức chứa 40 sinh viên, mới có 38 lần đăng ký có hiệu lực. Màn hình hiển thị “còn 2 chỗ”, nhưng hai chỗ ấy đang được giữ cho hai sinh viên trong danh sách chờ. Nếu hệ thống tiếp tục cho người khác đăng ký, hai người nhận lời mời có thể xác nhận thành công khi lớp đã đủ sĩ số.

Trong nghiệp vụ danh sách chờ, phải trả lời riêng ba câu hỏi:

1. Còn bao nhiêu chỗ chưa có sinh viên đăng ký chính thức?
2. Trong số đó, bao nhiêu chỗ đã có cam kết giữ còn hiệu lực?
3. Còn bao nhiêu chỗ có thể phân bổ cho một yêu cầu mới, theo đúng chính sách?

Bài học này dùng “chỗ trống có thể phân bổ” cho câu hỏi thứ ba. Khi trao đổi với phòng đào tạo, không dùng riêng cụm “chỗ trống thực tế” nếu chưa thống nhất cách tính. Một chỗ chưa có người trong danh sách lớp vẫn có thể đang được giữ hợp lệ.

Mục tiêu là phân tích được số chỗ, vòng đời giữ chỗ và các quyết định khi nhiều sinh viên tranh suất cuối, thay vì chỉ kiểm tra số dòng trong danh sách lớp.

## 2. Xác định đúng đối tượng đang chiếm chỗ

| Khái niệm | Ý nghĩa trong bài | Quan hệ với sức chứa |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, chẳng hạn Cơ sở dữ liệu CS220 | Bản thân học phần không phải một kho chỗ dùng chung cho mọi lớp |
| Lớp học phần | Một lần mở giảng dạy học phần trong kỳ học, có lịch và sức chứa cụ thể | Là phạm vi đếm chỗ chính trong ví dụ |
| Kỳ học | Khoảng tổ chức đào tạo, chẳng hạn HK1-2026-2027 | Xác định đợt đăng ký, lịch và chính sách áp dụng |
| Lần đăng ký | Một lần sinh viên đăng ký vào lớp học phần, có trạng thái và lịch sử riêng | Chỉ các trạng thái được chính sách quy định mới chiếm chỗ |
| Lần thi | Một lần dự đánh giá của sinh viên, gắn với học phần hoặc lần đăng ký theo mô hình của cơ sở | Không tự động tạo thêm một chỗ trong lớp học phần |
| Mục danh sách chờ | Yêu cầu được xem xét khi có khả năng phân bổ chỗ | Chỉ đang chờ thì chưa chiếm chỗ |
| Lượt giữ chỗ | Cam kết tạm thời dành một chỗ cho một sinh viên hoặc yêu cầu xác định | Chiếm khả năng phân bổ trong thời hạn có hiệu lực |

Sinh viên học lại có thể có lần đăng ký cũ ở kỳ trước và lần đăng ký mới ở kỳ hiện tại. Không cộng lần đăng ký cũ vào sĩ số lớp hiện tại. Sinh viên thi lại hoặc đang phúc khảo cũng không mặc nhiên có lần đăng ký học lại.

Nếu lớp gồm cả nhóm lý thuyết và nhóm thực hành, phải xác định thêm các nguồn lực bắt buộc. Còn chỗ lý thuyết chưa đủ để cam kết nhập học nếu nhóm thực hành phù hợp đã kín. Phần tính toán chính dưới đây giả định một lớp chỉ có một nguồn sức chứa, trừ khi nêu rõ khác đi.

## 3. Bối cảnh chính sách dùng xuyên suốt

Các dữ kiện sau hoàn toàn là tình huống học tập, không phải quy định chung của các trường.

| Thành phần | Quy định giả định |
|---|---|
| Cơ sở đào tạo | Học viện Minh An, cơ sở mô phỏng |
| Phiên bản chính sách | HVMA-DKHP-2026.1, hiệu lực cho đợt đăng ký đang xét |
| Kỳ học và lớp | HK1-2026-2027, lớp CS220-01 của học phần CS220, 3 tín chỉ |
| Sức chứa được duyệt | 40 chỗ; chỉ lần đăng ký ở trạng thái ENROLLED chiếm chỗ chính thức |
| Chương trình của sinh viên ví dụ | Khóa K2024 ngành CNTT, chương trình CT-CNTT-2024.2 |
| Tiên quyết | Phải hoàn thành CS110; tín chỉ CS110 được công nhận chính thức và được chương trình chấp nhận cũng thỏa điều kiện |
| Trùng lịch | Không được xác nhận nếu trùng lịch với lần đăng ký có hiệu lực khác, trừ ngoại lệ đã được phê duyệt đúng thẩm quyền |
| Danh sách chờ | Có thứ tự ưu tiên được xác định theo chính sách; không cho đăng ký trực tiếp vượt qua lượt phân bổ của danh sách chờ |
| Giữ chỗ | Lời mời dành riêng cho một sinh viên, có hiệu lực 15 phút kể từ lúc hệ thống tạo giữ chỗ thành công |
| Hết hạn | Giữ chỗ có hiệu lực trong khoảng từ lúc tạo, bao gồm lúc tạo, đến trước thời điểm hết hạn |
| Xác nhận | Kiểm tra lại điều kiện học vụ, thời hạn và hiệu lực giữ chỗ; chuyển giữ chỗ thành đăng ký trong một thao tác nhất quán |
| Không còn đủ điều kiện | Khi có kết luận không đủ điều kiện tại bước xác nhận, hủy giữ chỗ và giải phóng chỗ trong cùng quyết định xử lý |
| Công nhận tín chỉ CS220 | Đã được công nhận chính thức thì không nhận thêm lần đăng ký CS220 trong đợt này, trừ quyết định cho phép học lại riêng |
| Phúc khảo | Yêu cầu phúc khảo chưa có kết quả chính thức không tự thay đổi việc đã hoàn thành CS110 |

Một cơ sở khác có thể giữ chỗ dài hơn, tự động đăng ký từ danh sách chờ hoặc yêu cầu hoàn thành nghĩa vụ tài chính trước khi xác nhận. Khi triển khai thực tế phải thay các giả định bằng chính sách đã được cơ sở đó phê duyệt, có phiên bản và thời điểm hiệu lực.

Giữ chỗ phải ghi lại chính sách đã dùng khi phát hành. Bước xác nhận còn cần biết chính sách nào được áp dụng tại thời điểm xác nhận và quy tắc chuyển tiếp nếu có thay đổi. Không âm thầm rút ngắn thời hạn của một lời mời đã gửi chỉ vì cấu hình mới vừa được bật.

## 4. Ba số lượng cần tách riêng

### 4.1. Công thức cho một lớp, một nguồn sức chứa

Tại một thời điểm xác định:

- **C**: sức chứa đang có hiệu lực của lớp.
- **E**: số lần đăng ký chiếm chỗ chính thức.
- **H**: số giữ chỗ còn hiệu lực, chưa chuyển thành lần đăng ký.
- **V = C − E**: số chỗ chưa có đăng ký chính thức.
- **F = C − E − H**: số chỗ chưa được cam kết, có thể đưa vào bước phân bổ tiếp theo.

Vì vậy:

> V = H + F

Các tập đếm E và H phải tách nhau. Một sinh viên vừa xác nhận thành công không được xuất hiện ở cả hai tập tại cùng trạng thái nghiệp vụ đã chốt.

Ví dụ:

| C | E | H | V | F | Diễn giải |
|---:|---:|---:|---:|---:|---|
| 40 | 38 | 0 | 2 | 2 | Có hai chỗ chưa cam kết |
| 40 | 38 | 2 | 2 | 0 | Chưa đủ danh sách chính thức, nhưng mọi chỗ còn lại đã được giữ |
| 40 | 39 | 1 | 1 | 0 | Một người đã xác nhận, người còn lại vẫn có cam kết |
| 40 | 40 | 0 | 0 | 0 | Đã đủ đăng ký chính thức |

**F là khả năng phân bổ về mặt sức chứa, chưa phải quyền đăng ký của mọi sinh viên.** Nếu có danh sách chờ, F phải được phân bổ theo thứ tự được phép. Nếu người đang xem chưa đủ tiên quyết hoặc sai nhóm được đăng ký thì F > 0 cũng không giúp người đó đăng ký được.

Trong trạng thái bình thường phải giữ các điều kiện:

- E và H không âm.
- E + H ≤ C.
- Mỗi giữ chỗ chỉ chiếm một chỗ trong phạm vi nguồn sức chứa đã xác định.
- Một giữ chỗ đã được chuyển thành đăng ký không còn tính vào H.

Nếu E + H > C sau một lần điều chỉnh sức chứa hoặc do dữ liệu sai, đó là tình trạng vượt cam kết phải xử lý. Không chỉ đổi F thành 0 để che mất phần vượt. Có thể hiển thị “không còn chỗ” cho người học, nhưng màn hình nghiệp vụ vẫn phải nêu số vượt và nguyên nhân.

### 4.2. Khi nào một giữ chỗ được tính vào H?

Một bản ghi chỉ được tính là giữ chỗ có hiệu lực khi đồng thời thỏa các điều kiện đã được thống nhất, ví dụ:

1. Đúng lớp học phần và đúng đợt phân bổ.
2. Đã được cấp thành công, không chỉ mới dự định mời.
3. Chưa bị từ chối, thu hồi, hủy hoặc chuyển thành đăng ký.
4. Thời điểm hiện tại còn trước thời điểm hết hạn.
5. Không bị vô hiệu theo quyết định nghiệp vụ đã có hiệu lực.

“Đã gửi thông báo” không đủ để chứng minh giữ chỗ. Ngược lại, gửi email thất bại không tự động làm cam kết giữ chỗ biến mất. Chính sách phải chỉ rõ việc gửi lỗi dẫn đến gửi lại, kéo dài hạn, thu hồi hay chuyển sang kênh khác.

Bộ xử lý hết hạn có thể chạy trễ. Dù trạng thái lưu còn là ACTIVE, một giữ chỗ đã qua thời điểm hết hạn không được dùng để xác nhận nữa. Trước khi cấp chỗ tiếp theo, hệ thống phải phân xử hết hạn và cấp mới một cách nhất quán, tránh để cả chủ cũ và chủ mới cùng thành công.

### 4.3. Trạng thái “đang xử lý” chưa nói lên việc có giữ chỗ

Một yêu cầu xác nhận có thể đang kiểm tra điều kiện hoặc chờ phản hồi. Tên trạng thái như PENDING không cho biết chắc chắn nó có chiếm chỗ hay không.

Cần hỏi rõ:

- Cam kết giữ chỗ bắt đầu từ sự kiện nào?
- Trong lúc chờ xử lý, chỗ đang thuộc giữ chỗ cũ, đã thành đăng ký hay chưa được cấp?
- Nếu gặp lỗi, hệ thống giữ cam kết tới hạn cũ hay hoàn tác ngay?
- Nếu có bước thanh toán, kết quả nào mới làm thay đổi quyền chiếm chỗ?

Đếm theo ý nghĩa nghiệp vụ của trạng thái, không theo tên trạng thái do từng màn hình tự đặt.

## 5. Vòng đời giữ chỗ và ảnh hưởng đến số chỗ

| Sự kiện | Thay đổi E | Thay đổi H | Thay đổi F | Ghi chú |
|---|---:|---:|---:|---|
| Thêm người vào danh sách chờ | 0 | 0 | 0 | Chưa cấp cam kết |
| Tạo một giữ chỗ từ F | 0 | +1 | −1 | Chỉ được làm nếu còn khả năng phân bổ hợp lệ |
| Xác nhận giữ chỗ thành đăng ký | +1 | −1 | 0 | Chuyển loại cam kết, không tiêu thụ thêm chỗ thứ hai |
| Người được giữ chỗ từ chối | 0 | −1 | +1 | Sau đó có thể cấp cho người tiếp theo |
| Giữ chỗ hết hạn | 0 | −1 | +1 | Không còn quyền xác nhận theo lượt cũ |
| Hủy một đăng ký đang chiếm chỗ | −1 | 0 | +1 | Chỉ áp dụng nếu quyết định hủy đã có hiệu lực |
| Tăng sức chứa thêm một chỗ | 0 | 0 | +1 | Phải là thay đổi sức chứa đã được phê duyệt |

Bảng trên mô tả từng biến đổi đơn lẻ khi C không đổi, trừ dòng cuối. Nếu hệ thống hủy đăng ký rồi lập tức giữ chỗ cho người tiếp theo, F có thể không tăng ở trạng thái cuối mà người dùng nhìn thấy.

Với chính sách của tình huống:

```mermaid
flowchart TD
    W["Mục danh sách chờ WAITING"] --> Q{"Đến lượt và còn khả năng phân bổ?"}
    Q -->|Chưa| W
    Q -->|Có, cấp thành công| O["OFFERED; giữ chỗ ACTIVE; H tăng 1"]
    O -->|Yêu cầu xác nhận| K{"Còn hạn và đủ điều kiện học vụ?"}
    K -->|Có| E["ENROLLED; giữ chỗ CONVERTED; E tăng 1, H giảm 1"]
    K -->|Kết luận không đủ điều kiện| R["Giữ chỗ RELEASED; H giảm 1"]
    O -->|Từ chối| D["DECLINED; giữ chỗ RELEASED; H giảm 1"]
    O -->|Đến hạn| X["EXPIRED; không còn tính vào H"]
    O -->|Thu hồi hợp lệ| R
    R --> N["Phân bổ lại theo chính sách"]
    D --> N
    X --> N
```

Sơ đồ biểu diễn các kết quả đã có hiệu lực, không phải các bước ghi rời rạc. Nhánh kết luận không đủ điều kiện khác với sự cố chưa kiểm chứng được dữ liệu; sự cố phải theo quy tắc xử lý đã phê duyệt, không tự đi vào nhánh giải phóng.

Trạng thái của mục danh sách chờ và trạng thái giữ chỗ là hai góc nhìn liên quan, không phải một bản ghi có thể dùng thay mọi đối tượng. Cần liên kết chúng để truy được vì sao một sinh viên đang chờ, đã nhận lời mời hay đã đăng ký.

## Sản phẩm mẫu: hai chỗ còn lại

### 6.1. Dữ kiện ban đầu

Lớp CS220-01 có C = 40 và E = 38. Chưa có giữ chỗ. Ba sinh viên đang chờ theo thứ tự A, B, C; cả ba thuộc chương trình CT-CNTT-2024.2 và tại thời điểm xét đều đủ điều kiện.

Các mốc giờ dưới đây nằm cùng một ngày mô phỏng, theo giờ hệ thống UTC+07:00.

| Thời điểm | Sự kiện đã hoàn tất | E | H | V | F |
|---|---|---:|---:|---:|---:|
| 09:00 | Trước khi phân bổ | 38 | 0 | 2 | 2 |
| 09:01 | Tạo giữ chỗ cho A và B, hạn 09:16 | 38 | 2 | 2 | 0 |
| 09:05 | A xác nhận thành công | 39 | 1 | 1 | 0 |
| 09:08 | B từ chối; chưa phân bổ lại | 39 | 0 | 1 | 1 |
| 09:08:01 | Tạo giữ chỗ cho C, hạn 09:23:01 | 39 | 1 | 1 | 0 |
| 09:12 | C xác nhận thành công | 40 | 0 | 0 | 0 |

Tại 09:05, số dòng đăng ký chính thức là 39. Một người mới D không được lấy chỗ của B chỉ vì màn hình danh sách lớp chưa đủ 40 dòng.

Tại 09:08, một chỗ đã được giải phóng. Tuy vậy, D cũng không được chen vào trước C. Theo HVMA-DKHP-2026.1, chỗ này thuộc luồng phân bổ danh sách chờ, chưa phải chỗ mở cho đăng ký tự do.

### 6.2. Hết hạn và xác nhận sát giờ

Xét riêng một nhánh độc lập từ trạng thái 09:05: B không từ chối mà để tới hạn 09:16.

- Xác nhận được phân xử khi thời điểm hệ thống còn trước 09:16 có thể hợp lệ, nếu mọi điều kiện khác đều đạt.
- Từ đúng 09:16 trở đi, giữ chỗ của B không còn hiệu lực.
- Đồng hồ đếm ngược trên thiết bị chỉ để hướng dẫn. Quyết định dùng thời gian của hệ thống có thẩm quyền.
- Một yêu cầu được gửi từ máy người học trước hạn nhưng tới hệ thống sau hạn không tự có quyền xác nhận theo quy tắc của tình huống.
- Nếu giữ chỗ đã được xác nhận trước hạn nhưng phản hồi bị thất lạc, gửi lại cùng yêu cầu phải nhận kết quả đã thành công, không bị hiểu là xác nhận mới sau hạn.

Phải xác định “được phân xử” là điểm kiểm tra và thay đổi trạng thái có hiệu lực trong cùng quyết định nhất quán. Không để một bước đọc thời gian cho phép B rồi một bước cấp chỗ khác lại cho phép C với cùng một chỗ.

Một cơ sở muốn tính theo thời điểm tiếp nhận yêu cầu phải quy định riêng cách chốt tiếp nhận, xử lý yêu cầu đang chờ và phân bổ sau hết hạn. Không trộn hai cách tính trong cùng đợt.

### 6.3. Bộ tiêu chí nghiệm thu đầu-cuối

Bảng diễn tiến ở mục 6.1 là sổ đối chiếu đầu ra. Bộ tiêu chí dưới đây hoàn chỉnh hóa quyết định cho CS220-01 theo HVMA-DKHP-2026.1; nhánh hết hạn là nhánh độc lập đã nêu ở mục 6.2.

| Mã | Given: trạng thái đầu vào | When: sự kiện | Then: kết quả nghiệp vụ cần nghiệm thu |
|---|---|---|---|
| AC1 | 09:00, E = 38, H = 0; A, B, C đủ điều kiện, theo thứ tự này | Phân bổ hai chỗ lúc 09:01 | A và B mỗi người có một giữ chỗ hạn 09:16; E = 38, H = 2, F = 0; C tiếp tục chờ |
| AC2 | A có giữ chỗ còn hạn, mọi điều kiện vẫn đạt | A xác nhận lúc 09:05 | Tạo đúng một lần đăng ký của A và chuyển đúng giữ chỗ đó thành CONVERTED cùng hiệu lực; E = 39, H = 1, F = 0 |
| AC3 | B đang có giữ chỗ; C đứng tiếp theo | B từ chối lúc 09:08, rồi cấp cho C lúc 09:08:01 | Giải phóng giữ chỗ B trước khi cấp giữ chỗ mới cho C; sau khi cấp, E = 39, H = 1, F = 0; D không được chen vào |
| AC4 | C có giữ chỗ hạn 09:23:01 và vẫn đủ điều kiện | C xác nhận lúc 09:12 | E = 40, H = 0, V = 0, F = 0; truy được lần đăng ký của C tới lượt giữ chỗ đã chuyển đổi |
| AC5 | Nhánh độc lập: B chưa từ chối từ trạng thái 09:05 | Xác nhận của B được phân xử đúng 09:16 | Từ chối dùng lượt đã hết hạn; E = 39, H = 0, F = 1 trước phân bổ lại; xét C theo thứ tự, không tạo đăng ký cho B bằng lượt cũ |
| AC6 | Một xác nhận đã thành công nhưng mất phản hồi | Nhận lại cùng yêu cầu | Trả đúng lần đăng ký đã tạo; E, H, F không đổi, không tạo giữ chỗ hay đăng ký bổ sung |

Ba lựa chọn thiết kế cần bảo vệ khi rà soát:

1. **Tách V khỏi F:** danh sách lớp cho thấy ai đã đăng ký; bảng cam kết mới giải thích vì sao chỗ chưa có người vẫn chưa thể cấp. Cách tách này ngăn D lấy chỗ đã mời B.
2. **Chuyển đổi cùng hiệu lực và nhận diện yêu cầu gửi lại:** khi A xác nhận, tổng E + H vẫn bằng 40. Không xuất hiện khoảng hở để người khác nhận lại chỗ, cũng không đếm A hai lần khi phản hồi thất lạc.
3. **Gắn hạn và điều kiện vào lượt giữ chỗ cụ thể:** AC5 không dựa vào đồng hồ thiết bị hay thời điểm quét hết hạn. Mỗi quyết định truy được chính sách, chương trình của khóa và dữ kiện học vụ, thay vì dùng một cấu hình mới nhất không có quy tắc chuyển tiếp.

## 7. Tranh suất cuối: kiểm tra trước rồi ghi sau là chưa đủ

Giả sử tại một thời điểm khác, C = 40, E = 39, H = 0. Hai yêu cầu tạo giữ chỗ cho A và B đến gần như đồng thời.

Nếu mỗi yêu cầu đều đọc F = 1 rồi tự tạo giữ chỗ, trạng thái cuối sẽ là E = 39, H = 2. Hệ thống đã cam kết 41 người cho 40 chỗ, dù chưa đủ danh sách đăng ký chính thức.

Yêu cầu nghiệp vụ cần nêu được kết quả, không chỉ yêu cầu “kiểm tra còn chỗ”:

1. Chỉ một yêu cầu được nhận chỗ cuối cùng.
2. Yêu cầu còn lại nhận kết quả hết khả năng phân bổ hoặc tiếp tục chờ theo chính sách.
3. Việc chọn người thắng tuân theo thứ tự phân bổ, không mặc nhiên là người bấm nhanh hơn.
4. Cấp giữ chỗ và trừ khả năng phân bổ phải có cùng hiệu lực.
5. Gửi lại một yêu cầu do lỗi mạng không được tạo thêm giữ chỗ.

Tương tự, khi xác nhận:

```text
Xác nhận giữ chỗ:
  Nhận diện đúng sinh viên, lớp học phần và lượt giữ chỗ.
  Nếu yêu cầu này đã thành công: trả lại kết quả đã có.
  Kiểm tra giữ chỗ chưa được dùng, chưa bị hủy và chưa hết hạn.
  Kiểm tra lại điều kiện học vụ theo đúng chương trình và chính sách.
  Chuyển giữ chỗ sang CONVERTED và tạo lần đăng ký ENROLLED cùng hiệu lực.
  Ghi nhận kết quả để gửi lại yêu cầu không phát sinh đăng ký thứ hai.
```

Người phân tích không cần ấn định một công nghệ khóa cụ thể trong tài liệu học vụ. Tuy nhiên, phải ghi rõ tính loại trừ, thời điểm có hiệu lực, cách xử lý xung đột và kết quả khi thử lại để nhóm triển khai bảo đảm đúng cam kết.

## 8. Có giữ chỗ chưa đồng nghĩa đủ điều kiện đăng ký

Giữ chỗ bảo vệ khả năng phân bổ trong một khoảng thời gian. Nó không tự bỏ qua quy định của chương trình đào tạo.

| Tình huống tại bước xác nhận | Điều cần kiểm chứng | Xử lý theo chính sách mô phỏng |
|---|---|---|
| A học CS110 theo chương trình khác | CS110 có được công nhận tương đương trong CT-CNTT-2024.2 của A không? | Chỉ xác nhận khi đã có căn cứ công nhận phù hợp |
| B đang phúc khảo CS110 do chưa đạt | Kết quả chính thức hiện có và thời điểm quyết định phúc khảo có hiệu lực | Yêu cầu phúc khảo đang chờ chưa làm B đủ tiên quyết |
| C vừa đăng ký lớp khác trùng giờ CS220-01 | Lịch thực tế có hiệu lực của cả hai lần đăng ký và ngoại lệ được phê duyệt | Nếu trùng và không có ngoại lệ, không xác nhận; giải phóng giữ chỗ |
| D đã học CS220 nhưng cần học lại | Lần đăng ký cũ, kết quả và quyền học lại theo phiên bản áp dụng | Nếu được học lại, tạo lần đăng ký mới; không sửa lần cũ thành đăng ký hiện tại |
| E đã được công nhận tín chỉ CS220 | Quyết định công nhận đã có hiệu lực và quyền đăng ký lại | Không xác nhận thêm nếu chưa có quyết định cho phép học lại riêng |
| F chỉ đăng ký thi lại CS220 | Đây là lần thi hay yêu cầu học lại thực sự? | Không lấy một chỗ lớp giảng dạy chỉ vì tạo lần thi |

Trong bảng, trường hợp sinh viên thiếu điều kiện đã rõ tại thời điểm xác nhận dẫn đến hủy giữ chỗ theo HVMA-DKHP-2026.1. Nếu dữ liệu học vụ tạm thời không truy cập được, chưa có cơ sở kết luận sinh viên không đủ điều kiện. Phải dùng quy tắc sự cố đã được phê duyệt, chẳng hạn giữ hạn cũ và cho thử lại; không tự biến lỗi kỹ thuật thành lý do loại sinh viên.

Đối với người thuộc khóa khác, phải tra chương trình áp dụng cho chính người đó. Không dùng chương trình mới nhất của ngành để kiểm tra đồng loạt mọi khóa.

## 9. Tách giữ chỗ cá nhân khỏi chỉ tiêu dành cho nhóm

Ngoài giữ chỗ theo lời mời, một cơ sở có thể dành chỉ tiêu cho từng nhóm. Ví dụ: một phần sức chứa dành cho sinh viên đúng tiến độ, một phần cho học lại. Đây là lớp quy tắc phân bổ bổ sung, không được nhập nhằng với H.

Một ví dụ độc lập:

- Lớp có 40 chỗ.
- Nhóm học lại được tối đa 5 chỗ trước mốc mở chung.
- Đã có 4 đăng ký học lại và 1 giữ chỗ học lại.
- Toàn lớp có E = 35, H = 1, nên F = 4.
- Nhóm học lại đã sử dụng đủ 5 cam kết được phép.

Một sinh viên học lại mới vẫn chưa được nhận chỗ, dù toàn lớp còn F = 4. Nếu chính sách cho phép, bốn chỗ đó có thể phân bổ cho nhóm khác.

Khi các hạn mức tách biệt và có thể quy về cùng đơn vị chỗ, số chỗ một nhóm còn được nhận bị giới hạn bởi cả sức chứa toàn lớp lẫn hạn mức của nhóm. Nếu các nhóm chồng lấn, không được cộng các “chỉ tiêu dành riêng” như các kho chỗ độc lập. Phải xác định mỗi đăng ký hoặc giữ chỗ được hạch toán vào hạn mức nào.

Cũng cần tách:

- **Giữ chỗ cá nhân:** có người nhận, lượt cấp và thời hạn cụ thể.
- **Chỉ tiêu chưa mở cho nhóm khác:** có quy tắc đối tượng và thời điểm mở, không nhất thiết có người nhận.
- **Chỗ chưa thể sử dụng do nguồn lực:** ví dụ nhóm thực hành bị tạm dừng, cần quyết định điều chỉnh khả năng mở lớp.

Chỉ tiêu nhóm chưa dùng không tự biến thành một giữ chỗ cá nhân. Tránh trừ nó hai lần, vừa trong sức chứa được phép phân bổ vừa trong H.

## 10. Dữ liệu cần lưu để giải thích số chỗ

Không cần hiển thị mọi trường cho sinh viên, nhưng phải có đủ căn cứ để truy vết quyết định.

| Nhóm dữ liệu | Nội dung tối thiểu có ích |
|---|---|
| Phạm vi phân bổ | Cơ sở đào tạo, kỳ học, đợt đăng ký, học phần, lớp học phần, nguồn sức chứa |
| Sức chứa | Giá trị, thời điểm hiệu lực, người hoặc quyết định phê duyệt thay đổi |
| Giữ chỗ | Mã giữ chỗ, sinh viên, mục danh sách chờ, số chỗ, thời điểm tạo, hạn, trạng thái, lý do giải phóng |
| Kết quả chuyển đổi | Mã lần đăng ký được tạo từ giữ chỗ; dấu vết yêu cầu đã xử lý |
| Căn cứ học vụ | Khóa, chương trình áp dụng, phiên bản chính sách, căn cứ tiên quyết, lịch và ngoại lệ |
| Đếm chỗ | C, E, H, F và thời điểm chốt cùng một góc nhìn dữ liệu |
| Thông báo | Hạn được thông báo, kênh gửi, kết quả gửi, các lần gửi lại |

Hai trường hợp cần được giải thích riêng:

**Đổi sức chứa từ 40 xuống 39 khi E = 39, H = 1.** Cơ sở đang có 40 cam kết. Không được xem đây chỉ là sửa số trên màn hình. Phải có quyết định xử lý cam kết đã cấp, chẳng hạn không chấp nhận giảm ngay, bố trí nguồn lực khác hoặc thu hồi theo quy định và thẩm quyền. Bài học không mặc định trường có quyền hủy lời mời bất kỳ.

**Gửi thông báo thất bại khi H đã tăng.** Chỗ vẫn đang giữ theo dữ kiện hiện tại. Cần nhìn thấy giữ chỗ và lỗi gửi để xử lý đúng chính sách. Không phát một lời mời mới chiếm thêm chỗ chỉ để thay cho email gửi lỗi.

## 11. Hiển thị thế nào để người học không hiểu sai?

Thay vì một con số “còn chỗ”, có thể tách ý nghĩa:

| Người xem | Thông tin phù hợp |
|---|---|
| Người đang chờ | “Lớp chưa có chỗ có thể phân bổ cho bạn; danh sách chờ tiếp tục được xử lý theo quy định.” |
| Người đang có giữ chỗ | “Bạn được giữ 1 chỗ ở CS220-01 đến 09:16, UTC+07:00. Cần xác nhận và đáp ứng điều kiện đăng ký.” |
| Người xem danh sách lớp | “39/40 đăng ký chính thức; 1 chỗ đang được giữ; 0 chỗ chưa cam kết.” |
| Cán bộ đào tạo | Thêm phiên bản chính sách, giữ chỗ sắp hết hạn, số vượt cam kết nếu có và thời điểm cập nhật |

Không công khai tên người đang được giữ chỗ cho người học khác nếu họ không có quyền xem.

Màn hình và bộ nhớ đệm có thể chậm hơn trạng thái xử lý. Cần ghi thời điểm cập nhật và trả lý do rõ khi một thao tác không thành công: đã có người được phân bổ, giữ chỗ hết hạn, không đúng đối tượng hay không đủ điều kiện. Không hứa “chắc chắn đăng ký được” chỉ vì một kết quả tìm kiếm còn hiển thị F = 1.

Cán bộ có thể cần xem cả chỗ chưa có đăng ký chính thức và chỗ chưa cam kết. Hai số này phải lấy từ cùng thời điểm chốt; nếu E của 09:05 ghép với H của 09:08, một phép trừ đúng vẫn cho ra một kết luận sai.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu |
|---|---|---|
| Dùng C − E làm số chỗ ai cũng đăng ký được | Bán lại chỗ đang cam kết cho danh sách chờ | Tách V, H, F và kiểm tra quyền phân bổ |
| Cộng mọi người trong danh sách chờ vào H | Lớp có thể bị coi là hết chỗ dù chưa mời ai | Chỉ giữ chỗ đã cấp và còn hiệu lực mới được tính |
| Tính cùng người vào E và H sau xác nhận | Báo thiếu chỗ giả | Chuyển đổi giữ chỗ và đăng ký cùng hiệu lực |
| Chỉ dựa vào tác vụ quét hết hạn | Cho phép xác nhận lượt đã hết hạn hoặc không cấp lại kịp | Quyết định theo hạn hiệu lực tại điểm xử lý, không chỉ theo nhãn lưu |
| Mở đăng ký trực tiếp ngay khi một người rút | Người ngoài vượt hàng chờ | Giải phóng rồi phân bổ theo chính sách của đợt |
| Xem có giữ chỗ là đã vượt qua mọi kiểm tra | Nhận sinh viên sai tiên quyết hoặc trùng lịch | Kiểm tra lại bằng chương trình của khóa và dữ liệu có hiệu lực |
| Dùng mọi bản ghi học phần của sinh viên để đếm sĩ số | Học lại, thi lại và lịch sử làm tăng số sai | Đếm đúng lần đăng ký đang chiếm chỗ trong đúng lớp |
| Xem thay đổi cấu hình là đủ để thu hồi cam kết | Làm mất quyền đang có mà không có quyết định hợp lệ | Quy định thẩm quyền, hiệu lực và chuyển tiếp chính sách |

## Bài thực hành

Dùng HVMA-DKHP-2026.1 và CT-CNTT-2024.2 đã mô tả. Các nhánh dưới đây độc lập, không cộng dồn kết quả giữa các nhánh.

**Bài 1 (Nhánh A): đếm chỗ**

Tại 10:00, một lớp có C = 40, E = 37. Có các bản ghi:

- H1 dành cho An, từ 09:50 đến trước 10:05, chưa được dùng.
- H2 dành cho Bình, hết hạn lúc 09:59 nhưng tác vụ quét chưa đổi nhãn ACTIVE.
- H3 dành cho Chi, đã chuyển thành một lần đăng ký nằm trong E = 37.
- H4 dành cho Dũng, từ 09:55 đến trước 10:10, chưa được dùng.
- Có thêm 7 sinh viên chỉ đang WAITING.

Tính H, V, F tại 10:00. Có thể kết luận bất kỳ sinh viên mới nào cũng được đăng ký ngay không?

**Bài 2 (Nhánh B): xác nhận và gửi lại**

Ban đầu C = 40, E = 39, H = 1. Chủ giữ chỗ xác nhận thành công, nhưng mất kết nối trước khi nhận phản hồi. Sinh viên bấm lại cùng yêu cầu. Cho biết E, H, F sau mỗi bước đã hoàn tất.

**Bài 3 (Nhánh C): hạn và trùng lịch**

Một giữ chỗ hết hạn lúc 14:15:00. Yêu cầu xác nhận được hệ thống phân xử lúc 14:14:59, nhưng sinh viên vừa có một đăng ký khác trùng lịch, không có ngoại lệ được duyệt. Quyết định có được chấp nhận chỉ vì còn hạn không? Chỗ được xử lý thế nào?

**Bài 4 (Nhánh D): tiên quyết và công nhận tín chỉ**

Một sinh viên khóa K2024 có quyết định công nhận CS110 có hiệu lực từ hôm qua, được CT-CNTT-2024.2 chấp nhận làm tiên quyết. Sinh viên chưa được công nhận CS220, có giữ chỗ còn hiệu lực và không vướng điều kiện nào khác. Một sinh viên khác mới nộp phúc khảo CS110 đang chưa đạt, chưa có kết quả mới. So sánh quyền xác nhận của hai người theo dữ kiện hiện có.

**Bài 5: thiết kế nghiệm thu tổng hợp**

Một lớp khác cùng chính sách có C = 40, E = 39, H = 0 lúc 11:00. A đứng trước B; cả hai đủ điều kiện. Hai yêu cầu phân bổ cùng đọc thấy F = 1. Sau khi cấp giữ chỗ cho A, email gửi lỗi; cán bộ đồng thời đề nghị giảm C xuống 39 nhưng chưa có quyết định xử lý cam kết đang giữ.

Viết ba tiêu chí Given–When–Then lần lượt cho tranh suất cuối, gửi lỗi và đề nghị giảm sức chứa. Nêu E, H, F tại trạng thái cuối đúng và thông tin nào cần lưu để giải thích quyết định; không tự giả định đã có thẩm quyền thu hồi giữ chỗ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1 (Nhánh A)**

H = 2, gồm H1 và H4. H2 đã hết hiệu lực; H3 không được tính lại vì đã chuyển đổi và nằm trong E. Bảy người đang chờ không tạo thêm H.

- V = 40 − 37 = 3.
- F = 40 − 37 − 2 = 1.

Có một chỗ chưa cam kết, nhưng phải xử lý hết hạn H2 nhất quán và phân bổ theo danh sách chờ. Chưa đủ căn cứ cho một người mới đăng ký trực tiếp.

**Bài 2 (Nhánh B)**

Sau xác nhận: E = 40, H = 0, F = 0. Gửi lại cùng yêu cầu phải trả kết quả đăng ký đã tạo; các số vẫn là 40, 0, 0. Nếu số đăng ký lên 41 hoặc H vẫn là 1 thì quy tắc chống tạo trùng hoặc chuyển đổi cam kết đã bị vi phạm.

**Bài 3 (Nhánh C)**

Không chấp nhận. Còn hạn chỉ thỏa điều kiện thời gian, không thỏa điều kiện lịch. Theo chính sách mô phỏng, kết luận không đủ điều kiện làm giữ chỗ được giải phóng; chỗ quay về khả năng phân bổ và được xét cho người tiếp theo. Không tự hủy lớp đang trùng lịch của sinh viên để ép CS220-01 thành công.

**Bài 4 (Nhánh D)**

Người có quyết định công nhận CS110 đáp ứng điều kiện tiên quyết và có thể xác nhận theo các giả định đã nêu. Người chỉ đang phúc khảo vẫn chưa đáp ứng tiên quyết trên kết quả chính thức hiện có. Nếu được mời trước đó, giữ chỗ không tự biến yêu cầu phúc khảo thành kết quả đạt; xử lý xác nhận và giải phóng theo phiên bản chính sách.

**Bài 5**

| Given | When | Then và lý do |
|---|---|---|
| C = 40, E = 39, H = 0; A trước B | Hai yêu cầu tranh chỗ cuối | Chỉ cấp một giữ chỗ cho A; B tiếp tục chờ. E = 39, H = 1, F = 0 vì quyền ưu tiên và cam kết phải được phân xử cùng hiệu lực |
| Giữ chỗ của A đã cấp thành công | Email gửi lỗi | Không cấp thêm giữ chỗ, không coi chỗ là trống; vẫn E = 39, H = 1, F = 0. Ghi lỗi gửi và xử lý lại thông báo theo quy tắc đã duyệt; lỗi truyền tin chưa làm mất cam kết |
| Đang có 40 cam kết, chưa có quyết định xử lý | Nhận đề nghị giảm C xuống 39 | Chưa áp dụng giảm ngay; giữ C = 40 và chuyển đề nghị để quyết định hợp lệ. Nếu chỉ sửa C thành 39 sẽ tạo F = −1 và vượt cam kết, không giải quyết quyền của A |

Cần lưu thứ tự xét A/B, kết quả phân bổ, mã giữ chỗ và hạn, phiên bản chính sách, dấu vết yêu cầu, lỗi thông báo và đề nghị thay đổi sức chứa cùng trạng thái phê duyệt. Những căn cứ đó giải thích được vì sao B chưa nhận chỗ và vì sao cấu hình chưa được giảm.

</details>

## Câu hỏi tự kiểm tra

1. Một lớp có V > 0 nhưng F = 0 nói lên điều gì? Vì sao màn hình chỉ ghi V dễ gây hiểu sai?
2. Chỉ tiêu nhóm chưa dùng khác giữ chỗ cá nhân ở điểm nào? Khi nào việc trừ cả hai làm sai số?
3. Vì sao thêm một lần thi lại hoặc một lần đăng ký học lại ở kỳ cũ không tự tăng E của lớp hiện tại?
4. Nếu nhãn lưu còn ACTIVE nhưng thời gian hệ thống đã tới hạn, vì sao không được chờ tác vụ quét rồi mới chặn xác nhận?
5. Vì sao không thể ghép E tại một thời điểm với H ở thời điểm khác để giải thích một quyết định phân bổ?
6. Giữ chỗ còn hạn nhưng dữ liệu tiên quyết tạm thời không truy cập được có tương đương kết luận không đủ điều kiện không? Cần dựa vào đâu để xử lý?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa đủ đăng ký chính thức nhưng toàn bộ phần đó đã được giữ, H = V. Hiển thị riêng V khiến người xem tưởng chỗ đang cam kết vẫn được đăng ký tự do; cần thêm H, F và thời điểm cập nhật.
2. Chỉ tiêu nhóm là giới hạn hoặc quyền phân bổ theo đối tượng, chưa nhất thiết có người nhận; giữ chỗ cá nhân có người, lượt và hạn cụ thể. Trừ chỉ tiêu đã loại khỏi nguồn sức chứa rồi lại trừ nó trong H sẽ làm giảm khả năng phân bổ hai lần.
3. E đếm lần đăng ký đang chiếm chỗ trong đúng lớp và kỳ, không đếm mọi hoạt động của cùng học phần. Lần thi và lịch sử học lại thuộc đối tượng hoặc phạm vi khác nên không tự tiêu thụ chỗ giảng dạy hiện tại.
4. Hiệu lực thời gian đã kết thúc dù nhãn cập nhật chậm. Cho xác nhận theo nhãn sẽ kéo dài quyền ngoài chính sách và có thể xung đột với việc cấp cho người tiếp theo; phải phân xử theo hạn tại điểm quyết định.
5. Hai số không cùng góc nhìn dữ liệu có thể đếm một chuyển đổi hai lần hoặc bỏ sót cam kết. Cần chốt E và H tại cùng trạng thái nghiệp vụ để bảo đảm E + H phản ánh đúng mức sử dụng sức chứa.
6. Không tương đương: chưa có dữ liệu khác với đã có kết luận không đạt. Phải theo quy tắc sự cố được phê duyệt, ghi lý do và hạn đang áp dụng; không tự hủy giữ chỗ vì lỗi kỹ thuật hay tự kéo dài hạn vô thời hạn.

</details>

## Checklist nghiệm thu

- [ ] Chốt đúng cơ sở, kỳ, đợt, lớp học phần và nguồn sức chứa cho mỗi phép đếm.
- [ ] E chỉ chứa lần đăng ký chiếm chỗ hiện hành; H loại giữ chỗ đã chuyển đổi, từ chối, thu hồi hợp lệ hoặc hết hạn.
- [ ] Hiển thị V = C − E và F = C − E − H từ cùng thời điểm chốt; phát hiện rõ E + H > C.
- [ ] Kiểm thử thêm WAITING không làm tăng H và chỉ tiêu nhóm không bị trừ hai lần.
- [ ] Kiểm thử hai yêu cầu tranh suất cuối: chỉ một cam kết được cấp, đúng thứ tự phân bổ đã duyệt.
- [ ] Kiểm thử xác nhận thành công và gửi lại: một lần đăng ký, giữ chỗ chuyển đổi đúng một lần, không đổi tổng cam kết.
- [ ] Kiểm thử ngay trước hạn, đúng hạn, quét hết hạn trễ và cấp lại để chủ cũ/chủ mới không cùng nhận một chỗ.
- [ ] Kiểm chứng tiên quyết, trùng lịch, học lại, phúc khảo và công nhận tín chỉ bằng chương trình của khóa, cơ sở và phiên bản chính sách áp dụng.
- [ ] Tách lỗi chưa tra được dữ liệu khỏi kết luận không đủ điều kiện; áp dụng quy tắc sự cố đã được duyệt.
- [ ] Kiểm thử lỗi thông báo và đề nghị giảm sức chứa khi đang có giữ chỗ; không tự mất cam kết hoặc vượt thẩm quyền.
- [ ] Truy được mã giữ chỗ, lần đăng ký tạo ra, lý do giải phóng và chính sách; người học khác không thấy danh tính người giữ chỗ.

## 14. Kết luận

Số dòng đăng ký chính thức chỉ giải thích một phần việc sử dụng sức chứa. Với mỗi lớp học phần, cần tách sức chứa được duyệt, đăng ký đang chiếm chỗ, cam kết giữ còn hiệu lực và phần chưa cam kết.

Một phân tích đúng phải giải thích được ai đang có quyền với chỗ còn lại, quyền đó bắt đầu và kết thúc khi nào, điều kiện nào phải kiểm tra lại, và vì sao hai yêu cầu không thể cùng nhận suất cuối. Mọi quyết định phải truy về đúng cơ sở đào tạo, kỳ học, chương trình của khóa và phiên bản chính sách áp dụng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách vận hành danh sách chờ, không phải quy định áp dụng cho Học viện Minh An. Thời hạn 15 phút và các xử lý trong bài chỉ thuộc HVMA-DKHP-2026.1 mô phỏng.

1. [UBC Okanagan Student Services — Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/)
   Tra luồng nhận lời mời, chấp nhận, từ chối chỗ và đăng ký các thành phần lớp; đối chiếu sự khác nhau giữa đang chờ và đã đăng ký.
2. [Oracle PeopleSoft Campus Solutions 9.2 — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html)
   Tra thứ tự xét danh sách chờ, kiểm tra điều kiện khi chuyển sang đăng ký và yêu cầu còn chỗ ở các thành phần lớp liên quan.
3. [Fordham University Academic Records — Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/)
   Tra cảnh báo lớp có thể hiển thị còn chỗ nhưng chỗ đang dành cho người kế tiếp trong danh sách chờ, giúp đối chiếu ý nghĩa thông tin sức chứa trên màn hình.
