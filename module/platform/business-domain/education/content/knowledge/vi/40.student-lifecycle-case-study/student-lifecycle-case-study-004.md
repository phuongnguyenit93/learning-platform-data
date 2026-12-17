# Mở CSDL-261-01 với 40 chỗ, 39 sinh viên đã xác nhận

> **Trọng tâm bài học:** Xác định khả năng tiếp nhận của CSDL-261-01 từ chỉ tiêu, đăng ký đang có hiệu lực và lời mời giữ chỗ trong đúng kỳ 2026-1. **Nguyên tắc cốt lõi:** Mỗi quyết định cấp hoặc trả chỗ phải giữ tổng xác nhận và chỗ giữ không vượt 40, đồng thời không biến việc gửi yêu cầu hay được mời thành quyền học đã xác nhận.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, lần đăng ký và quyền học phát sinh khi xác nhận.
- Tính chỗ có thể cấp mới từ 40 chỗ, 39 xác nhận và các lời mời còn hiệu lực.
- Kiểm chứng điều kiện theo CT2024 và CT2025 tại từng mốc, không thay bằng một quy tắc cho mọi khóa.
- Lập diễn biến 501, 502, việc rút lúc 10:00 và hạn giữ 30 phút mà không làm mất ưu tiên danh sách chờ.
- Thiết kế tiêu chí nghiệm thu cho nộp lặp, hiệu lực công nhận, trùng lịch và nhận lời mời đúng ranh giới hết hạn.

## 1. Bài toán cần giải quyết

Một lớp học phần có chỉ tiêu 40 không có nghĩa là hệ thống được nhận thêm 40 người. Khi đã có 39 sinh viên xác nhận, bài toán vận hành là mở đúng lớp, công bố đúng điều kiện và bảo vệ **một chỗ còn lại** trong suốt đăng ký, rút đăng ký và mời từ danh sách chờ.

Bài này đặt trong nghiệp vụ quản lý đào tạo tại **Trường Minh Sơn**, dùng bộ quy định **giả lập HV-2026.1**, kỳ **2026-1**, múi giờ **UTC+7**. Đây là dữ liệu học tập, không phải quy định chung của các trường. Các quy tắc dưới đây chỉ có ý nghĩa trong phạm vi cơ sở đào tạo, kỳ và phiên bản đã nêu.

Mục tiêu của việc mở lớp không chỉ là tạo một mã lớp trên màn hình. Cần bảo đảm:

- Người học nhìn thấy đúng lớp học phần của kỳ đang đăng ký.
- Điều kiện được đối chiếu theo chương trình áp dụng cho khóa của từng sinh viên.
- Số người được xác nhận và số chỗ đang được giữ không vượt chỉ tiêu.
- Sinh viên không được hứa một chỗ mà hệ thống đồng thời cấp cho người khác.
- Cán bộ đào tạo giải thích được vì sao một đăng ký được xác nhận, phải chờ hoặc bị từ chối.

Phạm vi bài là cấu hình mở lớp và kiểm chứng khả năng nhận suất cuối. Không tính học phí, xử lý điểm hay xét tốt nghiệp trong tình huống này.

## 2. Dữ kiện và ranh giới đối tượng

### 2.1. Hồ sơ tình huống `hoc-phan-csdl`

| Thành phần | Dữ kiện dùng trong bài |
|---|---|
| Cơ sở và quy định | Trường Minh Sơn, HV-2026.1 giả lập |
| Kỳ học | 2026-1, UTC+7 |
| Lớp học phần | CSDL-261-01 |
| Chỉ tiêu | 40 chỗ |
| Số sinh viên đã xác nhận ban đầu | 39 |
| Sinh viên thứ nhất | SV0241, chương trình CT2024; phải đạt HP101 |
| Sinh viên thứ hai | SV0242, chương trình CT2025; chấp nhận HP101 tương đương đã duyệt |
| Công nợ của hai sinh viên | Cả hai không nợ |

Phần thực hành chính dùng **nhánh A**: cả hai sinh viên đủ điều kiện, không trùng lịch; thứ tự hợp lệ là 501 của SV0241 rồi 502 của SV0242. Không mang thời điểm công nhận tín chỉ hay xung đột lịch của nhánh khác vào nhánh A. Mỗi ca độc lập phải khởi tạo lại ở **39 người đã xác nhận**.

### 2.2. Không dùng một tên cho nhiều đối tượng

| Đối tượng | Vai trò trong tình huống | Điều không được suy diễn |
|---|---|---|
| Học phần | Nội dung đào tạo Cơ sở dữ liệu trong chương trình | Không phải một nhóm người học cụ thể; không tự gán mã học phần chỉ từ tên lớp |
| Lớp học phần | CSDL-261-01, một lần tổ chức học phần trong kỳ 2026-1 | Sức chứa 40 thuộc lớp này, không phải mọi lớp CSDL cộng lại |
| Kỳ học | 2026-1 | Không tự hiểu là một ngày hoặc là toàn bộ năm học 2026 |
| Chương trình áp dụng | CT2024 cho SV0241, CT2025 cho SV0242 | Không lấy chương trình mới hơn áp cho mọi sinh viên |
| Lần đăng ký | Yêu cầu 501, yêu cầu 502 và kết quả xử lý tương ứng | Mã yêu cầu không đồng nghĩa với việc đã có chỗ |
| Lần thi | Một lần đánh giá kết quả học tập theo quy định thi | Việc mở lớp hoặc xác nhận đăng ký không tự tạo hay tiêu một lần thi |

Quan hệ quan trọng là **sinh viên → chương trình áp dụng → điều kiện của học phần → lớp học phần được chọn**. Chỉ đối chiếu tên học phần mà bỏ qua chương trình sẽ dễ từ chối nhầm hồ sơ công nhận tương đương hoặc nhận nhầm sinh viên chưa đạt tiên quyết.

## 3. “Mở lớp” phải giữ nguyên sự thật đã có

Đề bài đã có 39 sinh viên xác nhận. Vì vậy không được diễn giải việc mở CSDL-261-01 là xóa danh sách và bắt đầu lại từ 0. Có thể đang mở tiếp đợt đăng ký hoặc chuẩn bị tiếp nhận yêu cầu mới trên lớp đã có dữ liệu; đề không xác định quy trình phê duyệt trước đó.

Kết quả cần đạt ở mốc bắt đầu là một lớp có đúng định danh và có khả năng xét thêm **tối đa một xác nhận mới**, nếu không có chỗ nào khác đang được giữ. Trước khi cho phép nhận yêu cầu, người phụ trách cần đối chiếu các nhóm thông tin sau:

| Nhóm kiểm tra | Bằng chứng nghiệp vụ cần có | Hệ quả nếu chưa rõ |
|---|---|---|
| Định danh lớp | Lớp CSDL-261-01 gắn đúng học phần, cơ sở, kỳ 2026-1 | Không mở nhầm lớp của kỳ hoặc cơ sở khác |
| Quyền mở đăng ký | Trạng thái phê duyệt và khoảng thời gian nhận đăng ký theo HV-2026.1 | Không tự coi lớp đã được phép nhận chỉ vì có mã lớp |
| Sức chứa | Chỉ tiêu 40 và danh sách 39 xác nhận là nhất quán | Phải xử lý lệch số liệu trước khi quảng bá còn chỗ |
| Lịch tổ chức | Đủ các buổi lý thuyết, thực hành và thời gian có hiệu lực | Chưa đủ lịch thì chưa thể kết luận sinh viên không trùng |
| Đối tượng được xét | Chương trình, khóa và điều kiện học phần áp dụng cho từng sinh viên | Không thay một luật chung cho mọi khóa |
| Cách phân bổ chỗ | Thứ tự hợp lệ, danh sách chờ, giữ chỗ khi mời, giải phóng chỗ | Không hứa nhận tất cả yêu cầu đã gửi |

Đề không cung cấp ngày mở/đóng đăng ký, giảng viên, phòng học hay thẩm quyền tăng chỉ tiêu. Không tự điền những thông tin này thành sự thật của Trường Minh Sơn. Khi triển khai thực tế, đó là dữ liệu phải được cơ sở đào tạo xác nhận. Trong bài tập, giả định lớp đã được phép tiếp nhận yêu cầu để kiểm chứng suất cuối theo nhánh A.

Nếu lịch có phần thực hành đi kèm, phải biết người học đăng ký cả gói hay chọn nhóm riêng và chỉ tiêu nào ràng buộc cả gói. Con số 40 trong đề là chỉ tiêu của CSDL-261-01; không tự coi mỗi thành phần lịch có thêm 40 suất độc lập.

## 4. Biểu diễn một chỗ còn lại một cách nhất quán

### 4.1. Ba số lượng không được trộn lẫn

Với tình huống này, có thể dùng mô hình kiểm soát sau:

```text
Chỗ có thể cấp mới
  = Chỉ tiêu
  - Số đăng ký đã xác nhận còn hiệu lực
  - Số chỗ đang giữ bằng lời mời còn hiệu lực

Bất biến:
  Số xác nhận còn hiệu lực + số chỗ giữ còn hiệu lực <= 40
```

Ở mốc bắt đầu của nhánh A, chưa có lời mời giữ chỗ: `40 - 39 - 0 = 1`. Nếu hệ thống thực tế có các lời mời còn hiệu lực từ trước, không được bỏ chúng khỏi phép tính. Không dùng kết quả âm rồi chỉ sửa hiển thị thành 0, vì số âm phản ánh một sai lệch cần xử lý.

**Danh sách chờ không phải danh sách xác nhận.** Một người đang chờ không tiêu chỗ chỉ vì có tên trong hàng đợi. Khi người đó được mời và đề cho phép giữ chỗ 30 phút, chỗ giữ mới làm giảm khả năng cấp cho người khác. Một người không được đồng thời chiếm một xác nhận và một chỗ giữ cho cùng lần đăng ký.

### 4.2. Trạng thái cần phân biệt

| Trạng thái lần đăng ký | Đã có quyền học từ xác nhận? | Có trừ khỏi suất có thể cấp mới? |
|---|---|---|
| Đã nộp, chưa có kết quả | Chưa | Không tự động; phải theo cơ chế phân bổ đã được chốt |
| Đã xác nhận | Có, trong phạm vi hiệu lực đăng ký | Có, tính vào số xác nhận |
| Đang chờ | Chưa | Không |
| Được mời, chỗ giữ còn hiệu lực | Chưa coi là xác nhận học | Có, tính vào chỗ giữ |
| Đã rút | Không còn quyền từ đăng ký đã rút | Không |
| Lời mời hết hạn hoặc đã bị hủy | Không | Không |

Đây là mô hình để phân tích yêu cầu, không bắt buộc tên trạng thái kỹ thuật. Nếu sản phẩm dùng tên khác, ý nghĩa nghiệp vụ và phép đếm vẫn phải khớp.

Không nên chỉ lưu một ô “còn chỗ” có thể sửa tay, tách rời danh sách người học. Người vận hành cần đối soát được con số tổng với từng đăng ký và từng lời mời đang giữ chỗ.

### 4.3. Sơ đồ kiểm chứng nhánh A

Sơ đồ dùng riêng nhánh A, bắt đầu lại từ 39 xác nhận, chưa có chỗ giữ. Nhánh nhận trước hạn và nhánh hết hạn là hai cách thử thay thế, không chạy nối tiếp trên cùng dữ liệu đã bị thay đổi.

```mermaid
flowchart TD
    A["Bắt đầu: 39 xác nhận, 0 chỗ giữ, còn 1"] --> B["Xét 501 của SV0241 theo CT2024"]
    B --> C["Đủ điều kiện: xác nhận 501, lớp đủ 40"]
    C --> D["Xét 502 của SV0242 theo CT2025"]
    D --> E["Đủ điều kiện nhưng hết chỗ: 502 chờ"]
    E --> F["10:00: 501 rút, thu hồi quyền học tương ứng"]
    F --> G["Mời người chờ đầu 502, giữ 1 chỗ đến 10:30"]
    G --> H{"Nhận trước 10:30 và lời mời còn hiệu lực?"}
    H -->|Có| I["Kiểm chứng lại tiên quyết, lịch và công nợ"]
    I --> J{"Vẫn đủ mọi điều kiện?"}
    J -->|Có| K["Chuyển chỗ giữ sang xác nhận: 40 và 0"]
    J -->|Không| L["Không xác nhận; xử lý lời mời theo chính sách"]
    H -->|Không, lời mời hết hạn| M["Giải phóng chỗ giữ: 39 và 0, còn 1"]
```

Sơ đồ không trao quyền tự động đăng ký lớp khác hoặc tăng chỉ tiêu. Nó cũng không xác lập rằng dữ kiện “cả hai đủ điều kiện” ở mốc đầu sẽ luôn đúng ở mốc nhận lời mời.

## 5. Điều kiện nhận suất không chỉ là còn chỗ

### 5.1. Đọc điều kiện theo đúng chương trình

- Với **SV0241 / CT2024**, cần đối chiếu kết quả đạt **HP101** theo chương trình áp dụng. Không suy từ việc đã đăng ký HP101 trước đó rằng sinh viên đã đạt.
- Với **SV0242 / CT2025**, cần đối chiếu hồ sơ **HP101 tương đương đã duyệt**, phạm vi công nhận và hiệu lực tại thời điểm được xét. Không đòi phải học lại HP101 nếu chương trình áp dụng chấp nhận công nhận này.
- Trong nhánh A, dữ kiện “cả hai đủ điều kiện” xác lập hai kiểm tra trên đã đạt; không tự bịa điểm HP101 hay số quyết định công nhận.
- Cả hai không nợ trong dữ kiện ban đầu. Kết quả kiểm tra tại một mốc không phải cam kết rằng tình trạng đó không bao giờ thay đổi.

Phiếu xét nên ghi nhận sinh viên, lớp, chương trình, phiên bản quy định, bằng chứng tiên quyết/công nhận, kết quả kiểm tra lịch, kết quả kiểm tra công nợ và mốc xét. Chỉ nói “không đủ điều kiện” là chưa đủ để cán bộ giải thích hoặc sửa một hồ sơ bị từ chối nhầm.

### 5.2. Bảo vệ suất cuối khi hai yêu cầu cùng tới

Nhánh A đã cho thứ tự hợp lệ **501 trước 502**. Không suy thứ tự này từ màn hình tải nhanh hơn, từ thời điểm người dùng bấm nút trên máy cá nhân hay từ tên sinh viên.

Quyết định “còn chỗ” và việc ghi nhận xác nhận phải được bảo vệ như một thao tác phân bổ thống nhất. Nếu hai lần xử lý đều đọc 39 rồi cùng cấp chỗ thứ 40, lớp sẽ thành 41. Hai sinh viên đủ điều kiện không tạo ra hai chỗ trống.

Kết quả đúng của nhánh A:

1. Xét 501 của SV0241: đủ điều kiện, không trùng lịch, còn một chỗ; xác nhận chỗ thứ 40.
2. Xét 502 của SV0242 sau đó: đủ điều kiện nhưng không còn chỗ; đưa vào danh sách chờ theo nhánh A.
3. Giải thích cho SV0242 rằng đây là kết quả thiếu chỗ, không phải lỗi tiên quyết hay công nhận tương đương.

Việc người dùng gửi lại cùng một yêu cầu do mạng chậm không được tạo thêm một xác nhận hoặc một vị trí chờ trùng. Cần phân biệt gửi lại cùng yêu cầu với một lần đăng ký mới được phép theo quy định.

### 5.3. Khi người đã nhận chỗ rút đăng ký

Tại **10:00 UTC+7**, yêu cầu 501 rút. Hệ thống bỏ hiệu lực xác nhận của SV0241, đồng thời thu hồi quyền học phát sinh từ đăng ký đó. Không chỉ giảm bộ đếm mà vẫn để sinh viên nằm trong danh sách học có hiệu lực.

Theo nhánh A, mời người chờ đầu là SV0242 và giữ chỗ **30 phút**. Nếu lời mời được cấp ngay lúc 10:00, hạn của lời mời là **10:30 UTC+7**. Trong thời gian giữ chỗ, một người nộp mới không được lấy suất này chỉ vì số xác nhận hiện là 39.

SV0242 có thể nhận **trước 10:30** nếu vẫn đủ điều kiện. Cần kiểm tra lại những dữ kiện có thể thay đổi, gồm điều kiện học vụ, công nợ, lịch học và hiệu lực lời mời. Nhánh A không có trùng lịch, nhưng điều đó không cho phép bỏ bước kiểm tra ở mốc nhận lời mời.

Nếu nhận hợp lệ, chuyển chỗ giữ sang xác nhận trong cùng một quyết định nghiệp vụ: số giữ giảm 1, số xác nhận tăng 1. Nếu hết hạn, giải phóng chỗ giữ; việc mời người tiếp theo phải theo hàng đợi và chính sách của cơ sở, không tự xác nhận hộ một sinh viên.

Đề dùng điều kiện “trước 10:30”, nên nhận tại đúng 10:30 không thỏa điều kiện đó. Khi triển khai cần chốt mốc ghi nhận yêu cầu và cách phân xử xử lý đồng thời với hết hạn, nhưng không được kéo dài hạn một cách ngầm định.

## 6. Sản phẩm mẫu: phiếu mở lớp và diễn biến suất cuối

### 6.1. Dữ kiện và đầu ra cần kiểm chứng

Bạn phụ trách kiểm tra hồ sơ mở tiếp nhận đăng ký của CSDL-261-01 tại Trường Minh Sơn. Sử dụng đúng HV-2026.1 giả lập, kỳ 2026-1 và UTC+7. Chỉ tiêu 40, đã có 39 người xác nhận, chưa có chỗ giữ ở mốc bắt đầu.

SV0241 áp dụng CT2024, phải đạt HP101; SV0242 áp dụng CT2025, có HP101 tương đương đã duyệt. Trong nhánh A cả hai đủ điều kiện, không trùng lịch, không nợ. Thứ tự hợp lệ là 501 của SV0241 rồi 502 của SV0242. Sau đó 501 rút lúc 10:00; người chờ đầu được mời ngay và giữ chỗ 30 phút.

Hãy hoàn thành bốn đầu ra, chưa xem phần tự đối chiếu:

1. Phiếu mở lớp: ghi định danh, phạm vi chính sách, chỉ tiêu, xác nhận ban đầu, chỗ có thể cấp và các thông tin mở lớp chưa được đề cung cấp.
2. Bảng diễn biến với các cột: sự kiện, số xác nhận, số chỗ giữ, số chỗ có thể cấp mới, trạng thái 501 và 502.
3. Giải thích vì sao hai sinh viên đủ điều kiện nhưng chỉ một người được xác nhận ngay; vì sao khi số xác nhận trở lại 39 sau lúc rút, người mới vẫn có thể chưa đăng ký được.
4. Viết điều kiện chấp nhận cho việc SV0242 nhận lời mời lúc 10:20 và cho việc chỉ nhận tại 10:30. Không cộng hai cách thử này thành hai lần nhận chỗ.

### 6.2. Bộ đầu ra hoàn chỉnh

<details>
<summary>Xem phiếu mở lớp, bảng diễn biến và điều kiện chấp nhận</summary>

#### A. Phiếu mở lớp tối thiểu

```text
Cơ sở: Trường Minh Sơn
Phiên bản chính sách: HV-2026.1, giả lập
Kỳ: 2026-1
Lớp học phần: CSDL-261-01
Múi giờ các mốc: UTC+7
Chỉ tiêu: 40
Xác nhận ban đầu còn hiệu lực: 39
Chỗ giữ ban đầu: 0
Chỗ có thể cấp mới ban đầu: 1
Điều kiện cá nhân: xét đúng CT2024 / CT2025 của từng sinh viên
Chưa có dữ kiện cụ thể: ngày mở/đóng đăng ký, giảng viên,
phòng học, hồ sơ phê duyệt và cơ chế tăng chỉ tiêu.
```

Một đáp án coi cả hai sinh viên cùng áp dụng CT2025 hoặc ghi còn 40 chỗ là sai ngay tại phiếu mở lớp.

#### B. Bảng diễn biến kỳ vọng

| Mốc/sự kiện | Xác nhận | Chỗ giữ | Có thể cấp mới | 501 / SV0241 | 502 / SV0242 |
|---|---:|---:|---:|---|---|
| Bắt đầu | 39 | 0 | 1 | Chưa xử lý | Chưa xử lý |
| Xử lý 501 | 40 | 0 | 0 | Đã xác nhận | Chưa xử lý |
| Xử lý 502 | 40 | 0 | 0 | Đã xác nhận | Đang chờ |
| 10:00, rút 501 và mời ngay người chờ đầu | 39 | 1 | 0 | Đã rút | Được mời, giữ tới 10:30 |
| Nhánh thử 1: 502 nhận hợp lệ lúc 10:20 | 40 | 0 | 0 | Đã rút | Đã xác nhận |
| Nhánh thử 2 thay cho nhánh thử 1: lời mời hết hạn 10:30, chưa phân bổ tiếp | 39 | 0 | 1 | Đã rút | Lời mời hết hạn, chưa xác nhận |

Hai hàng cuối là **hai kết quả thay thế**, không phải hai sự kiện nối tiếp. Ở nhánh thử 2, dữ kiện không xác định vị trí chờ còn lại hay người tiếp theo, nên không tự ghi rằng 502 bị xóa khỏi hàng đợi hoặc rằng một sinh viên khác đã được nhận.

Bảng gộp rút và mời ở mốc 10:00 để biểu diễn kết quả nghiệp vụ của nhánh A. Trong hệ thống có xử lý nhiều bước, khoảng giữa hai bước cũng phải bảo vệ ưu tiên phân bổ cho danh sách chờ; không được để người mới chen vào chỉ vì tạm thấy 39 xác nhận và 0 chỗ giữ.

#### C. Điều kiện chấp nhận minh họa

```text
Ca 1 — Cấp suất cuối
Cho lớp có 39 xác nhận, 0 chỗ giữ, chỉ tiêu 40;
và 501, 502 đều đủ điều kiện, thứ tự hợp lệ là 501 rồi 502;
khi xử lý cả hai;
thì chỉ 501 được xác nhận, 502 vào danh sách chờ;
và tổng xác nhận là 40, không bao giờ thành 41.

Ca 2 — Giữ suất cho người được mời
Cho 501 đã rút lúc 10:00 và 502 được mời ngay, hạn 10:30;
khi có người khác nộp trong thời gian lời mời còn hiệu lực;
thì không cấp cho người đó chỗ đang giữ cho 502.

Ca 3 — Nhận trước hạn
Cho lời mời của 502 còn hiệu lực và 502 vẫn đủ điều kiện;
khi nhận lúc 10:20;
thì chuyển chỗ giữ thành xác nhận, số xác nhận trở lại 40,
chỗ giữ trở về 0, không tạo hai bản ghi xác nhận cho 502.

Ca 4 — Không nhận tại hạn
Cho lời mời hết hạn lúc 10:30 và 502 chưa nhận trước đó;
khi 502 chỉ nhận tại 10:30;
thì không xác nhận bằng lời mời đã hết hạn.
```

Mỗi ca thử phải thiết lập lại đúng tiền đề của nó. Không lấy lớp đã có 40 người từ ca trước rồi vẫn gọi đó là mốc ban đầu 39 người của một ca độc lập.

</details>

### 6.3. Vì sao tổ chức đầu ra theo cách này?

Bộ phiếu ở mục 6.2 đi từ xác nhận bối cảnh mở lớp đến hai quyết định phân bổ, trả chỗ, giữ suất và nhận hoặc hết hạn. Đầu ra cần bàn giao gồm phiếu định danh, bảng trạng thái theo sự kiện và bộ điều kiện chấp nhận; không chỉ giao một ô “còn chỗ”. Người kiểm tra còn phải ghi mốc xét, phiên bản danh sách 39 xác nhận, bằng chứng tiên quyết/công nhận, lịch và công nợ mà mỗi quyết định đã dùng. Tên phiên bản cụ thể chưa có trong đề thì để yêu cầu cung cấp, không tạo một xác nhận phê duyệt giả.

Ba lựa chọn thiết kế cần giải thích:

1. **Giữ số xác nhận, chỗ giữ và chỗ có thể cấp thành ba thông tin riêng.** Ở 10:00, lớp có 39 xác nhận nhưng khả năng cấp mới vẫn bằng 0 do một suất đang giữ. Chỉ hiển thị 39/40 sẽ khiến người nộp mới bị hứa nhầm suất.
2. **Ràng buộc quyết định với lần đăng ký và chương trình áp dụng.** 501/CT2024 và 502/CT2025 có căn cứ tiên quyết khác nhau. Lưu đúng bằng chứng tránh vừa từ chối sai công nhận HP101 của SV0242, vừa nhận lại 501 đã rút do một thông báo cũ.
3. **Tách lời mời khỏi xác nhận và kiểm tra lại tại lúc nhận.** Giữ chỗ bảo vệ ưu tiên, không bảo đảm người học còn đủ điều kiện. Việc chuyển giữ sang xác nhận phải giảm một bên và tăng một bên, không để cùng 502 chiếm hai đơn vị.

**Nhánh biên đã có đủ dữ kiện:** Nếu SV0242 chỉ nhận tại đúng 10:30, lời mời không còn thỏa điều kiện “trước 10:30”; không xác nhận bằng lời mời ấy và chỗ giữ được giải phóng. Không tự kết luận đã mời người khác hoặc tự xóa tên khỏi mọi danh sách chờ vì đề chưa cho quy tắc tiếp theo.

**Nhánh C là ca thay thế, không ghép vào nhánh A:** Khi lịch thực hành thứ Ba 08:00–10:00 trùng 09:00–11:00, không xác nhận CSDL-261-01. Lớp 02 còn hai chỗ vào thứ Tư chỉ là phương án cần xác minh điều kiện và xin đồng ý; không chuyển tự động. Với dữ kiện này, người phân tích phải ghi rõ điểm dừng xử lý thay vì bịa một lần xác nhận thành công.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả cụ thể | Yêu cầu phòng ngừa |
|---|---|---|
| Tạo lại lớp vì tưởng “mở” là bắt đầu mới | Mất hoặc nhân đôi 39 xác nhận hiện có | Giữ đúng định danh và đối soát dữ liệu trước khi mở nhận |
| Kiểm tra còn chỗ tách rời cấp chỗ | Hai yêu cầu cùng nhận suất thứ 40 | Bảo vệ thao tác phân bổ, kiểm tra lại bất biến |
| Đếm người đang chờ như người đã xác nhận | Lớp bị báo đầy hoặc vượt chỗ sai | Tách xác nhận, hàng đợi và chỗ giữ |
| Chỉ xem lịch lý thuyết | Nhận người trùng lịch thực hành | Xét đầy đủ thành phần lịch phải tham gia |
| Dùng điều kiện tiên quyết của một chương trình cho mọi khóa | Sai kết quả với CT2024 hoặc CT2025 | Gắn kết quả xét với chương trình áp dụng và HV-2026.1 |
| Từ chối công nhận tương đương đã được chấp nhận | SV0242 bị loại dù đủ điều kiện trong nhánh A | Kiểm tra quyết định công nhận và phạm vi hiệu lực |
| Cho người mới lấy suất vừa rút trước khi xử lý người chờ | Phá thứ tự ưu tiên đã công bố | Bảo vệ quyền phân bổ từ danh sách chờ |
| Giữ chỗ vô thời hạn sau lời mời | Chỉ tiêu còn nhưng không ai nhận được | Lưu hạn, xử lý hết hạn và đối soát chỗ giữ |
| Đánh dấu đã rút nhưng vẫn giữ quyền học | Danh sách lớp và quyền truy cập lệch nhau | Đồng bộ hiệu lực đăng ký với quyền học phát sinh |

Tăng chỉ tiêu lên 41 không phải cách xử lý lỗi tranh suất. Đó là thay đổi năng lực tổ chức lớp, cần đúng thẩm quyền và điều kiện của cơ sở đào tạo; đề không cho phép thay đổi này.

## Bài thực hành

Bốn bài là bốn bộ thử độc lập của Trường Minh Sơn, HV-2026.1 giả lập, kỳ 2026-1, UTC+7. Mỗi bộ bắt đầu lại với 39 xác nhận của CSDL-261-01, không lấy kết quả bộ trước làm đầu vào bộ sau. Dữ kiện của A, B và C không được cộng dồn; chưa có bằng chứng về một điều kiện thì nêu việc cần xác minh thay vì tự cho đạt.

### Bài 1. Đối chiếu khả năng tiếp nhận ban đầu

Dùng phần đầu ca A: CSDL-261-01 có chỉ tiêu 40, 39 xác nhận còn hiệu lực và chưa có lời mời giữ chỗ; SV0241/CT2024 và SV0242/CT2025 đều đủ điều kiện, không trùng lịch, không nợ. Chưa xử lý 501 hoặc 502.

Yêu cầu: lập một hàng kết quả gồm chỉ tiêu, xác nhận, chỗ giữ, chỗ có thể cấp mới và số xác nhận mới tối đa; xác định 39 người đang có quyền học và hai người mới ở giai đoạn nào. Nêu ít nhất ba nhóm dữ liệu mở lớp mà bộ đề chưa cho giá trị cụ thể, không tự điền ngày mở/đóng hoặc người phê duyệt.

### Bài 2. Có chỗ nhưng công nhận HP101 chưa hiệu lực

Dùng riêng ca B: CSDL-261-01 bắt đầu với 39 xác nhận, chưa có chỗ giữ. SV0242 thuộc CT2025 nộp lúc 08:55; HP101 chỉ được công nhận từ 09:00. Hồ sơ chưa đủ điều kiện không được chiếm chỗ hoặc tự vào danh sách chờ; ca cho phép nộp lại lúc 09:01. Không tự mang kết quả “không trùng lịch” của A sang B.

Yêu cầu: ghi kết quả xử lý lúc 08:55 và ba số lượng của lớp ngay sau lần xử lý này; chỉ ra căn cứ tiên quyết có thể dùng khi nộp lại 09:01 cùng các kiểm tra còn cần trước cấp suất. Phân biệt lần nộp mới với gửi lại thông báo của lần 08:55, và giải thích tại sao không được xác nhận hồi tố.

### Bài 3. Lời mời không giải quyết trùng lịch

Dùng riêng ca C, không tiếp nối A hoặc B. Tại lúc mời SV0242, lịch thực hành CSDL-261-01 thứ Ba 08:00–10:00 trùng môn khác 09:00–11:00; lớp 02 còn hai chỗ vào thứ Tư theo dữ liệu được cung cấp. Bộ thử vẫn khởi tạo lớp 01 với 39 xác nhận; không giả định đã xử lý 501 hoặc đã có đồng ý chuyển.

Yêu cầu: xác định khoảng trùng và quyết định được phép làm với lớp 01; lập bảng tối thiểu ba kiểm tra trước khi đề xuất nhận lớp 02. Ghi rõ bằng chứng đồng ý, dữ liệu còn thiếu và lý do không thể kết luận đã có xác nhận lớp 02 chỉ từ con số còn hai chỗ.

### Bài 4. Thiết kế nghiệm thu rút, mời và nộp lặp

Dùng riêng ca A đầy đủ: ban đầu 39 xác nhận, không có chỗ giữ; 501/SV0241 trước 502/SV0242, cả hai đủ điều kiện, không trùng lịch, không nợ. 501 rút lúc 10:00, người chờ đầu được mời ngay và giữ 30 phút. Hệ thống có thể nhận lại cùng thông báo nộp 501, cùng thông báo rút 501 và cùng thông báo nhận lời mời 502; đây là lặp cùng sự kiện, không phải yêu cầu đăng ký mới.

Yêu cầu: viết ít nhất bốn tiêu chí Given–When–Then và bảng số lượng kỳ vọng, phủ cấp suất cuối, rút/mời không tạo khe chen suất, gửi lặp và hai nhánh thay thế nhận lúc 10:20 hoặc chỉ nhận tại 10:30. Với nhánh nhận 10:20, giả định kiểm tra lại vẫn đạt; không dùng nhánh này làm tiền đề cho nhánh 10:30. Nêu căn cứ cần lưu để cán bộ giải thích từng lần đổi trạng thái.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** Hàng kết quả là chỉ tiêu 40, xác nhận 39, giữ 0, có thể cấp 1 và tối đa một xác nhận mới, vì 40 − 39 − 0 = 1. 39 xác nhận hiện có đang tạo quyền học; 501 và 502 chưa xử lý nên chưa có quyền học từ hai yêu cầu này, dù cả hai đủ điều kiện. Các nhóm còn thiếu gồm khoảng mở/đóng đăng ký, lịch/phòng và giảng viên cụ thể, bằng chứng/thẩm quyền cho mở tiếp nhận hoặc tăng chỉ tiêu. Không biến giả định được phép thử của bài thành hồ sơ phê duyệt thật.

2. **Bài 2:** Lúc 08:55, kết quả công nhận chưa có hiệu lực, nên không xác nhận và không đưa vào chờ; số lượng vẫn 39 xác nhận, 0 giữ, còn 1. Việc công nhận từ 09:00 chỉ giúp lần nộp lại 09:01 có căn cứ tiên quyết hợp lệ theo CT2025; vẫn cần đối chiếu lịch đầy đủ, công nợ, hiệu lực lớp/cửa sổ nhận và chỗ thực có ở mốc mới. Lần nộp 09:01 được đánh giá như lần được phép nộp mới, không sửa lần 08:55 thành đã đủ. Một bản gửi lặp của lần 08:55 không được tạo suất giữ hoặc vị trí chờ; quyết định ban đầu phải giải thích được bằng hiệu lực tại lần đó.

3. **Bài 3:** Hai khoảng giao nhau từ 09:00 đến 10:00 thứ Ba, nên không xác nhận lớp 01 theo lịch đã cho. Trước đề xuất lớp 02 phải: (a) kiểm tra lịch thứ Tư đầy đủ với mọi thành phần học sinh viên phải tham gia; (b) kiểm tra lớp 02 còn chỗ thực, đang tiếp nhận và áp dụng đúng chương trình/điều kiện của SV0242; (c) ghi sự đồng ý đúng lớp, lịch và phạm vi chuyển theo quy trình của cơ sở. Còn phải xác minh công nợ và trạng thái hồ sơ tại lúc tiếp nhận phù hợp. Không tự điền giờ thứ Tư, thời điểm lời mời hoặc nội dung đồng ý khi chưa có dữ kiện. Hai chỗ trống không chứng minh lịch phù hợp, không thay cho đồng ý và không phải bằng chứng đã cấp suất.

4. **Bài 4:** Có thể nghiệm thu bằng các tiêu chí sau:
   - **Given** chỉ tiêu 40, số lượng 39/0, hai yêu cầu hợp lệ theo thứ tự 501 rồi 502, **When** xử lý hai yêu cầu, **Then** 501 xác nhận, 502 chờ, số lượng 40/0, còn 0; gửi lặp cùng yêu cầu không làm tổng thành 41 hoặc thêm vị trí chờ.
   - **Given** 501 đã xác nhận và 502 đứng đầu chờ, **When** 501 rút hợp lệ lúc 10:00, **Then** thu hồi quyền học của 501, bảo vệ quyền phân bổ cho người chờ và mời 502; kết quả gộp là 39 xác nhận/1 giữ/còn 0. Xử lý lại cùng sự kiện rút không giảm còn 38, không phát sinh lời mời thứ hai và không cho người mới chen vào.
   - **Given** lời mời 502 còn hiệu lực, **When** 502 nhận lúc 10:20 và được kiểm tra lại là đủ điều kiện, **Then** chuyển đúng một chỗ giữ thành một xác nhận, đạt 40/0/còn 0; xử lý lại cùng thông báo không tạo thêm xác nhận.
   - **Given** bộ thử thay thế đã đặt lại tiền đề 39/1 với hạn 10:30, **When** 502 chỉ nhận tại 10:30, **Then** không xác nhận bằng lời mời đã hết hạn; sau giải phóng là 39/0/còn 1, chưa tự phân bổ tiếp cho bất kỳ ai.

   Bảng kỳ vọng phải giữ các hàng: bắt đầu 39/0/1; sau 501 là 40/0/0; sau 502 vẫn 40/0/0; sau rút và mời là 39/1/0; nhánh nhận 10:20 là 40/0/0; nhánh hết hạn thay thế là 39/0/1. Lưu định danh lớp/kỳ, HV-2026.1, CT2024/CT2025, thứ tự tiếp nhận, yêu cầu gốc và quan hệ thông báo lặp, bằng chứng kiểm tra từng mốc, xác nhận rút, lời mời/hạn và quyền học có hiệu lực. Không xóa lịch sử 501 hoặc dùng lại một lời mời đã hết hạn để làm khớp số đếm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao 39 xác nhận trên chỉ tiêu 40 chưa đủ để công bố còn một suất có thể cấp mới?
2. Khi nào danh sách chờ bắt đầu tác động đến phép tính khả năng cấp suất, và tác động qua đối tượng nào?
3. Vì sao cùng yêu cầu HP101 nhưng cách kiểm chứng SV0241 và SV0242 có thể khác nhau?
4. Người đã được mời có chắc chắn được xác nhận nếu nhận trong thời hạn không? Nêu lý do.
5. Việc xác nhận đăng ký có tự chứng minh sinh viên đã đạt học phần hoặc đã dùng một lần thi không?
6. Vì sao không thể cộng hai kết quả nhận lúc 10:20 và hết hạn lúc 10:30 thành diễn biến nối tiếp của một lần thử?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Có thể tồn tại lời mời giữ chỗ còn hiệu lực. Cần đối chiếu cả số xác nhận và số giữ với chỉ tiêu; 39 xác nhận cộng 1 giữ làm khả năng cấp mới bằng 0, không phải 1.
2. Bản thân vị trí chờ chưa chiếm suất. Khi cơ chế của ca tạo lời mời giữ chỗ còn hiệu lực, chính chỗ giữ phải được tính, còn người nhận vẫn chưa có quyền học từ xác nhận.
3. CT2024 đòi đạt HP101; CT2025 chấp nhận kết quả tương đương đã phê duyệt. Cần dùng bằng chứng và hiệu lực phù hợp chương trình của từng người, không buộc cả hai học lại hoặc chấp nhận một đơn còn chờ.
4. Không. Phải kiểm tra lại điều kiện học vụ, lịch, công nợ và hiệu lực lời mời. Thời hạn còn đúng chỉ là một điều kiện, không làm các điều kiện khác tự đạt.
5. Không. Xác nhận lần đăng ký xác lập quyền học trong phạm vi hiệu lực của nó; kết quả học phần và lần thi là các đối tượng học vụ khác, có bằng chứng và quy trình riêng.
6. Nhận hợp lệ 10:20 đã chuyển chỗ giữ thành xác nhận. Nhánh chỉ nhận 10:30 lại giả định chưa nhận trước hạn, nên phải khởi tạo riêng; ghép hai tiền đề mâu thuẫn sẽ làm số lượng và trạng thái sai.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Phiếu mở lớp nhận diện đúng Trường Minh Sơn, CSDL-261-01, kỳ 2026-1 và HV-2026.1 giả lập.
- [ ] 39 xác nhận ban đầu được giữ và đối soát theo danh sách, không tạo lại lớp từ 0.
- [ ] Chỉ tiêu 40, xác nhận còn hiệu lực, chỗ giữ và khả năng cấp mới là các số riêng nhưng khớp nhau.
- [ ] Kết quả cá nhân gắn đúng CT2024/CT2025 và bằng chứng tiên quyết/công nhận có hiệu lực.
- [ ] Lịch bắt buộc gồm cả thực hành được kiểm tra, không bỏ phần thứ Ba trùng 09:00–10:00 trong ca C.
- [ ] Thứ tự 501 trước 502 được áp dụng cho ca A, không lấy tốc độ giao diện thay thứ tự hợp lệ.
- [ ] Cấp suất cuối bảo đảm xác nhận cộng giữ không vượt 40, kể cả khi xử lý đồng thời hoặc gửi lặp.
- [ ] Rút 501 trả chỗ đồng thời thu hồi quyền học tương ứng; bản gửi lặp không trả thêm một suất.
- [ ] Ưu tiên người chờ được bảo vệ trong khoảng rút/mời, không mở khe cho người mới chen suất.
- [ ] Lời mời có hạn 30 phút, nhận đúng 10:30 không được xử lý như nhận trước hạn.
- [ ] Chuyển sang lớp 02 chỉ được xem xét sau xác minh lại và có đồng ý, không tự dùng hai chỗ trống làm căn cứ chuyển.
- [ ] Mỗi ca thử được đặt lại đúng tiền đề và lưu đủ dấu vết, phần dữ liệu chưa có không bị thay bằng giả định ngầm.

## 8. Kết luận nghiệp vụ

CSDL-261-01 bắt đầu với **40 chỗ, 39 xác nhận và một suất có thể cấp** trong nhánh A. Mở lớp đúng nghĩa là giữ đúng phạm vi tổ chức, áp dụng điều kiện theo từng chương trình và công bố khả năng tiếp nhận đáng tin cậy.

Với thứ tự đã cho, 501 nhận chỗ thứ 40, 502 chờ. Khi 501 rút lúc 10:00, suất được giữ cho người chờ đầu đến 10:30; chỉ khi 502 nhận trước hạn và vẫn đủ điều kiện mới chuyển thành xác nhận. Toàn bộ diễn biến phải bảo toàn giới hạn 40 và giải thích được ai đang có quyền học, ai đang được giữ chỗ, ai chỉ đang chờ.

## Tài liệu tham khảo

Các số lượng, chương trình, thứ tự tiếp nhận và mốc của bài lấy từ tình huống giả lập hoc-phan-csdl, không được coi là quy định học vụ chung. Khi triển khai thật, phải kiểm tra văn bản sửa đổi, điều khoản chuyển tiếp và quy chế của cơ sở áp dụng cho đúng khóa, kỳ và thời điểm.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và trách nhiệm cụ thể hóa quy định của cơ sở trước khi xác nhận điều kiện tổ chức học, đăng ký và xử lý kết quả; không suy ra quy tắc 40 chỗ hoặc 30 phút từ văn bản này. [Hồ sơ trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **1EdTech, OneRoster v1.1 Final Specification, mô hình Class, Course và Enrollments.** Tra cách phân biệt học phần, lớp và liên kết ghi danh khi bàn giao dữ liệu lớp; OneRoster hướng đến K–12, chỉ dùng tham khảo mô hình đối tượng, không thay chính sách đăng ký đại học Việt Nam hay áp đặt danh sách chờ của bài. [Đặc tả chính thức phiên bản 1.1](https://www.imsglobal.org/oneroster-v11-final-specification).
3. **W3C, PROV-DM: The PROV Data Model.** Tra các khái niệm thực thể, hoạt động, tác nhân chịu trách nhiệm và quan hệ nguồn gốc để thiết kế dấu vết mỗi lần cấp, trả hoặc giữ suất; không dùng mô hình dấu vết như bằng chứng tự phê duyệt đăng ký. [Khuyến nghị W3C](https://www.w3.org/TR/prov-dm/).
