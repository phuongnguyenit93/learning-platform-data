# Quyền vào lớp trực tuyến theo trạng thái đăng ký

> **Trọng tâm bài học:** Xác định quyền tham gia lớp trực tuyến từ lần đăng ký có hiệu lực, đúng lớp học phần, kỳ học và chính sách của cơ sở đào tạo. **Nguyên tắc cốt lõi:** Tách căn cứ quyền học với trạng thái thực thi trên LMS, đồng thời đánh giá riêng từng hành động và từng lần thi; có tên trong lớp hoặc có đường dẫn không thay thế quyết định học vụ.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, thành viên LMS và lần thi khi xác định quyền học.
- Lập ma trận quyền theo trạng thái đăng ký, hành động, mốc hiệu lực và phạm vi tài nguyên.
- Chọn đúng chương trình của khóa và phiên bản chính sách theo cơ sở, đối tượng, thời điểm áp dụng.
- Xử lý tranh suất, danh sách chờ, rút/chuyển lớp và đồng bộ sai thứ tự mà không cấp quyền ngoài căn cứ.
- Kiểm chứng quyết định quyền trong học lại, phúc khảo, công nhận tín chỉ và xét điều kiện dự thi bằng dữ liệu truy vết.

## 1. Mục tiêu và phạm vi

Một người có tài khoản trên hệ thống quản lý học tập (LMS) chưa chắc đã được học một lớp trực tuyến. Quyền học phải xuất phát từ quan hệ đăng ký hợp lệ với đúng lớp học phần, trong đúng kỳ học, theo chính sách của cơ sở đào tạo đang áp dụng. Ngược lại, một đăng ký đã được xác nhận có thể chưa sử dụng được ngay nếu việc cấp tài khoản hoặc đồng bộ danh sách lớp chưa hoàn tất.

Bài học tập trung vào phân tích các câu hỏi nghiệp vụ:

- Trạng thái đăng ký nào tạo, thay đổi hoặc chấm dứt quyền học?
- Quyền tham gia buổi học, xem bản ghi, nộp bài, xem điểm và dự thi khác nhau thế nào?
- Xử lý ra sao khi tranh suất cuối, chuyển lớp, học lại, phúc khảo hoặc công nhận tín chỉ?
- Căn cứ nào giúp giải thích một quyết định cho phép hoặc từ chối truy cập?

Không thiết kế lại quy trình tuyển sinh, học phí hay đánh giá kết quả. Những miền đó cung cấp căn cứ cho quyền học nhưng vẫn có trách nhiệm nghiệp vụ riêng. Các quy tắc cụ thể dưới đây là dữ liệu giả định phục vụ học tập, không phải quy chế chung cho mọi trường.

## 2. Các đối tượng cần phân biệt

| Đối tượng | Ý nghĩa trong nghiệp vụ | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình; không phải một phòng học trực tuyến cụ thể | `HP-CSDL`, Cơ sở dữ liệu |
| Chương trình áp dụng cho khóa | Phiên bản chương trình dùng để đánh giá yêu cầu của người học thuộc khóa đó | `CT-CNTT-K24-v1` |
| Kỳ học | Khoảng tổ chức đào tạo và quản lý đăng ký | `HK-2026-1` |
| Lớp học phần | Một lần mở học phần trong một kỳ, có chỉ tiêu, lịch, giảng viên và hình thức học | `CSDL-261-A` và `CSDL-261-B` |
| Lần đăng ký | Hồ sơ đề nghị và kết quả đăng ký của một người vào một lớp học phần, có mã riêng và lịch sử trạng thái | `DK-4101` vào lớp A |
| Không gian lớp trên LMS | Nơi cung cấp học liệu, bài tập, trao đổi hoặc công cụ lớp trực tuyến | `LMS-A-261` |
| Buổi học | Một lần tổ chức dạy học của lớp, có thời gian và địa chỉ tham gia | Buổi 03 của lớp A |
| Lần thi | Một lần dự thi được quản lý riêng, có điều kiện dự thi, ca thi và kết quả tương ứng | `THI-9001`, lần thi kết thúc học phần thứ nhất |

Một lần đăng ký có thể liên quan nhiều lần thi nếu chính sách cho phép. Học lại thường tạo lần đăng ký mới ở một lớp và kỳ thích hợp, không sửa lần đăng ký cũ thành lần học mới. Một lần gửi lại yêu cầu do mất mạng phải được nhận diện là cùng yêu cầu, không tạo thêm quyền hoặc thêm lần đăng ký ngoài ý muốn.

Không dùng riêng mã học phần để cấp quyền. Nếu cả hai lớp A và B cùng dạy `HP-CSDL`, người học đăng ký A không đương nhiên được vào B. Nếu một không gian LMS phục vụ nhiều lớp học phần, cần ánh xạ và phân nhóm rõ; quyền vào không gian chung không được làm lộ bài nộp, danh sách hoặc điểm của nhóm khác.

## 3. Một bối cảnh dùng xuyên suốt bài

Giả sử **Cơ sở đào tạo Minh Sơn** là đơn vị hư cấu, tổ chức lớp tín chỉ trực tuyến với dữ liệu sau:

| Thành phần | Dữ kiện học tập |
|---|---|
| Người học | An và Bình, cùng khóa K24 ngành Công nghệ thông tin |
| Chương trình áp dụng | `CT-CNTT-K24-v1` |
| Quy định học vụ | `HV-MS-2026.1`, áp dụng cho các đăng ký thuộc `HK-2026-1` của khóa K24 theo quyết định giả định |
| Chính sách quyền học trực tuyến | `ONLINE-MS-2026.1`, áp dụng cùng phạm vi; hiệu lực từ 01/08/2026, 00:00, múi giờ `Asia/Ho_Chi_Minh` |
| Học phần | `HP-CSDL`, yêu cầu đã đạt `HP-LT` theo chương trình K24-v1 |
| Lớp A | `CSDL-261-A`, chỉ tiêu 30, còn 1 suất đã có thể xác nhận; lịch thứ Ba 19:00–21:00 |
| Lớp B | `CSDL-261-B`, lịch thứ Năm 19:00–21:00, còn chỗ |
| Tình trạng học vụ ban đầu | An và Bình đều đã được xác nhận đạt tiên quyết, không trùng lịch, không có hạn chế quyền học đang hiệu lực |
| Quy tắc học phí giả định | Công nợ không tự động chặn lớp trong kỳ này; chỉ một quyết định hạn chế hợp lệ, có phạm vi và thời hạn, mới tác động đến quyền tương ứng |
| Danh sách chờ | Chờ suất không được học như người đã đăng ký; lời mời nhận suất có hạn và phải được xác nhận trước khi thành đăng ký chính thức |
| Quyền sau khi rút | Không tham gia buổi học mới hoặc nộp bài mới; vẫn được xem bài đã nộp, biên nhận và kết quả của chính mình theo thời hạn lưu trữ |
| Quyền khi hoàn tất | Không phát sinh quyền tham gia buổi mới; được xem học liệu/bản ghi trong 30 ngày sau khi lớp kết thúc nếu bản ghi được phép chia sẻ, còn hồ sơ kết quả theo chính sách lưu trữ |

Đây là một bộ quy tắc minh họa. Khi phân tích cho một trường thật, phải ghi mã cơ sở đào tạo, loại hình đào tạo, khóa, chương trình, văn bản, phiên bản, phạm vi và thời điểm áp dụng. Không suy ra rằng chính sách mới nhất luôn thay thế chính sách của mọi khóa hoặc hồi tố cho mọi đăng ký cũ.

## 4. Quyền học là tập quyền theo từng hành động

Một cờ `được vào lớp = có/không` không đủ diễn đạt nghiệp vụ. Ít nhất cần tách:

1. **Xem thông tin lớp:** lịch, giảng viên, thông báo và đường dẫn phù hợp với vai trò.
2. **Xem học liệu:** nội dung thuộc lớp, theo tiến độ công bố và giới hạn bản quyền.
3. **Tham gia buổi trực tiếp:** đúng lớp, buổi, vai trò và cửa sổ tham gia.
4. **Xem bản ghi:** chỉ bản ghi đã công bố, còn thời hạn và có phạm vi người xem phù hợp.
5. **Thảo luận và nộp bài:** có thể bị giới hạn bởi hạn nộp, trạng thái bài hoặc quyết định riêng.
6. **Xem hồ sơ cá nhân:** bài đã nộp, biên nhận, nhận xét và điểm của chính người học khi được công bố.
7. **Dự thi:** căn cứ vào điều kiện của từng lần thi, không chỉ tình trạng thành viên LMS.

Ví dụ, người học đã hoàn tất lớp có thể còn xem học liệu nhưng không được nộp bài mới. Người học đang chờ phúc khảo có thể xem hồ sơ của mình và nhận thông báo xử lý mà không được quay lại mọi buổi học. Người được phép vào buổi học chưa chắc đủ điều kiện dự thi.

Cũng phải phân biệt vai trò. Giảng viên, trợ giảng, cán bộ hỗ trợ và khách dự thính không dùng cùng căn cứ cấp quyền với người học đăng ký. Mỗi vai trò có quan hệ phân công hoặc phê duyệt riêng; không tạo một đăng ký học giả để cấp quyền quản trị cho cán bộ.

## 5. Nguồn căn cứ và trách nhiệm quyết định

| Miền/hệ thống | Dữ liệu có thẩm quyền trong phạm vi đã phân công | Điều không nên tự suy ra |
|---|---|---|
| Quản lý đào tạo | Lớp học phần, kỳ học, lần đăng ký, trạng thái và hiệu lực đăng ký | Người đã có tên ở LMS chắc chắn đã đăng ký hợp lệ |
| Chương trình và kết quả học tập | Chương trình áp dụng, tiên quyết, kết quả được công nhận và quyết định miễn/công nhận tín chỉ | Một điểm tạm thời hoặc một chứng chỉ tải lên là đã đủ điều kiện |
| Quản lý học phí | Khoản phải thu, đã thu, miễn giảm, đối soát, tranh chấp | Mọi khoản nợ đều đồng nghĩa đình chỉ học |
| Bộ phận có thẩm quyền học vụ | Quyết định hạn chế, khôi phục hoặc ngoại lệ theo quy chế | Giảng viên tự đổi trạng thái học vụ chỉ bằng thao tác thêm thành viên |
| LMS và công cụ buổi học | Thành viên đã đồng bộ, học liệu, bài nộp, buổi học, kết quả thực hiện tác vụ | Thành viên còn tồn tại thì được tiếp tục học sau khi rút |
| Quản lý thi | Điều kiện và trạng thái của từng lần thi | Được xem bài giảng thì được vào phòng thi |

Cơ sở đào tạo phải xác định đơn vị chịu trách nhiệm cuối cùng đối với từng loại dữ liệu. LMS thực thi quyền học; việc thêm hoặc xóa thành viên trên LMS không được âm thầm sửa hồ sơ đăng ký chính thức. Sai khác phải có quy trình đối soát và người xử lý.

## 6. Ma trận quyền theo trạng thái đăng ký

Ma trận sau chỉ áp dụng cho người học của Minh Sơn theo `ONLINE-MS-2026.1`. “Có điều kiện” nghĩa là vẫn phải xét thời gian, học liệu đã công bố, giới hạn cụ thể và các quyết định đang hiệu lực.

| Trạng thái/căn cứ | Vào buổi trực tiếp mới | Xem học liệu/bản ghi của lớp | Nộp bài mới | Xem hồ sơ của chính mình |
|---|---|---|---|---|
| Nháp/chưa gửi | Không | Không | Không | Chỉ hồ sơ đăng ký của mình nếu hệ thống hỗ trợ |
| Đã gửi/chờ kiểm tra | Không | Không | Không | Xem tiến độ xử lý đăng ký |
| Chờ hoàn tất nghĩa vụ trước ghi danh, nếu chương trình có bước này | Không | Không | Không | Xem hồ sơ và yêu cầu cần hoàn tất |
| Danh sách chờ hoặc đã được mời nhận suất nhưng chưa xác nhận | Không | Không | Không | Xem vị trí/trạng thái chờ theo chính sách |
| Đã xác nhận, còn hiệu lực | Có điều kiện | Có điều kiện | Có điều kiện | Có, theo thời điểm công bố |
| Bị từ chối/hết hạn đề nghị | Không | Không | Không | Xem lý do và lịch sử xử lý được phép hiển thị |
| Đã rút hoặc bị hủy hợp lệ | Không | Không cấp quyền học liệu mới; hồ sơ cũ tách riêng | Không, trừ ngoại lệ riêng | Giữ quyền hồ sơ cá nhân theo chính sách lưu trữ |
| Đã hoàn tất lớp | Không | Có điều kiện trong thời hạn sau lớp | Không, trừ nhiệm vụ bổ sung được phê duyệt | Có, theo chính sách lưu trữ và công bố |

**Hạn chế học vụ là một chiều riêng.** Một người vẫn có đăng ký “đã xác nhận” nhưng một quyết định có hiệu lực có thể tạm dừng quyền vào buổi học. Không nên đổi đăng ký thành “đã rút” chỉ để thực hiện hạn chế. Khi hạn chế hết hiệu lực, phải đánh giá lại quyền từ đăng ký và các căn cứ hiện tại; không mặc nhiên khôi phục quyền của một đăng ký đã bị hủy sau đó.

Nếu trường có học thử hoặc dự thính, phải có loại quyền riêng, giới hạn lớp, nội dung, thời gian, quyền nộp bài và quyền thi. Không dùng trạng thái “chờ suất” như một cách học thử ngầm.

## 7. Xác định quyền tại thời điểm thực hiện

Một quyết định truy cập cần trả lời đủ: **ai**, **thuộc cơ sở nào**, **qua lần đăng ký nào**, **đối với lớp/buổi/tài nguyên nào**, **làm hành động gì**, **tại thời điểm nào**, **theo phiên bản chính sách nào**.

Đối với một người học thông thường, luồng đánh giá có thể diễn đạt bằng nghiệp vụ như sau:

```mermaid
flowchart TD
    A["Định danh người học và cơ sở đào tạo"] --> B["Xác định tài nguyên, lớp học phần và kỳ học"]
    B --> C["Tìm lần đăng ký đúng phạm vi và hiệu lực"]
    C --> D["Chọn chính sách theo khóa, chương trình và thời điểm"]
    D --> E{"Có căn cứ cho hành động đang yêu cầu?"}
    E -->|Không| H["Từ chối và ghi căn cứ có thể giải thích"]
    E -->|Có| F{"Thỏa cửa sổ thời gian và không bị hạn chế?"}
    F -->|Không| H
    F -->|Có| G["Cho phép theo căn cứ hiện hành"]
    G --> I["Đối chiếu thực thi tại LMS và xử lý sai khác"]
    H --> J["Lưu quyết định và thông báo đúng phạm vi"]
    I --> J
```

Sơ đồ xác định quyết định nghiệp vụ; nhánh “có căn cứ” xét cả ngoại lệ được duyệt đúng phạm vi, không tự mở quyền cho người chưa có suất. LMS chưa áp dụng một quyết định cho phép là sai khác thực thi cần xử lý, không được diễn giải thành đăng ký bị từ chối. Với hành động dự thi, phải bổ sung căn cứ của lần thi tương ứng thay vì dừng ở đăng ký lớp.

Ví dụ, An có quyền xem một tài liệu của lớp A chưa có nghĩa là được xem bản ghi lớp B. Một buổi được xếp lại lịch vẫn phải tham chiếu lớp và phiên bản lịch đã công bố, không chỉ dùng địa chỉ phòng họp cũ. Bản ghi có người xuất hiện hoặc tài liệu có giới hạn sử dụng cần xét thêm điều kiện công bố tương ứng.

### 7.1. Kiểm tra lúc đăng ký và kiểm tra lúc sử dụng quyền

Khi xác nhận đăng ký, hệ thống đào tạo kiểm tra điều kiện học vụ: tiên quyết theo chương trình của khóa, chỉ tiêu, lịch trùng, giới hạn khối lượng, các chặn đăng ký và nghĩa vụ bắt buộc nếu có. Kết quả cần lưu căn cứ, thời điểm và phiên bản đã dùng.

Khi người học vào một buổi học, cần kiểm tra đăng ký còn hiệu lực, đúng lớp, quyền hiện hành và cửa sổ buổi học. Không nhất thiết tính lại toàn bộ điều kiện tiên quyết cho mỗi lần bấm vào lớp. Nếu điểm tiên quyết bị sửa sau khi đăng ký, phải xử lý qua quy trình rà soát học vụ và quyết định phù hợp, không tự xóa quyền học mà không có căn cứ được quy định.

### 7.2. Mốc hiệu lực khác mốc đồng bộ

Cần tách ít nhất ba mốc:

- **Thời điểm nghiệp vụ có hiệu lực:** đăng ký được xác nhận hoặc quyết định rút bắt đầu tác động.
- **Thời điểm hệ thống ghi nhận:** dữ liệu được lưu hoặc sự kiện được phát ra.
- **Thời điểm hệ thống đích áp dụng:** LMS hoặc công cụ buổi học đã thay đổi quyền.

Ví dụ, việc rút có hiệu lực 18:50 nhưng LMS xử lý lúc 18:52. Khoảng chênh này là vấn đề thực thi quyền, không phải bằng chứng rằng người học được phép học thêm hai phút. Quy trình phải chỉ rõ độ trễ chấp nhận được, cách thu hồi quyền đang hoạt động và ai xử lý khi vượt ngưỡng. Không có một ngưỡng mặc định đúng cho mọi trường.

Một quyền gia hạn sau lớp cũng cần mốc kết thúc rõ ràng. “30 ngày sau khi kết thúc lớp” phải được cụ thể hóa thành thời điểm hết quyền, múi giờ và quy tắc biên; không để mỗi hệ thống tự hiểu là hết ngày hay đủ 720 giờ.

## 8. Vòng đời từ xác nhận đến cấp và thu hồi quyền

### 8.1. Sau khi xác nhận đăng ký

1. Hệ thống đào tạo xác nhận lần đăng ký có hiệu lực, gắn với đúng lớp và chính sách.
2. Phát sinh yêu cầu cấp các quyền tương ứng trên LMS và công cụ liên quan.
3. Hệ thống đích phản hồi đã áp dụng hoặc báo lỗi có thể xử lý.
4. Người học thấy trạng thái rõ: đã đăng ký, quyền học đã sẵn sàng hay đang được cấp.
5. Lỗi quá thời hạn được chuyển đến bộ phận phụ trách và được đối soát.

Tình trạng cấp quyền như `đang chờ`, `đã cấp`, `lỗi cấp quyền`, `đang thu hồi`, `đã thu hồi` là trạng thái thực thi, không thay thế trạng thái đăng ký học vụ. Không chuyển đăng ký đã xác nhận về “chờ suất” chỉ vì LMS đang lỗi.

### 8.2. Khi rút, hủy hoặc thay đổi phạm vi

- Xác định thời điểm hiệu lực và nhóm hành động phải dừng.
- Thu hồi quyền tham gia buổi mới, quyền ghi hoặc quyền nộp bài theo chính sách.
- Xử lý phiên đang mở, lời mời lịch, đường dẫn tham gia và các hệ thống đích liên quan.
- Giữ bài nộp, biên nhận, điểm, nhật ký và quyền xem hồ sơ cá nhân theo chính sách riêng.
- Ghi kết quả thực thi, đối soát trường hợp chưa thu hồi được.

Thu hồi quyền không đồng nghĩa xóa dữ liệu học tập. Người học đã gửi bài trước khi rút vẫn có thể cần biên nhận để giải quyết khiếu nại. Quyền xem hồ sơ cá nhân nên tách khỏi tư cách thành viên lớp đang học.

Không thể bảo đảm thu hồi những bản học liệu người học đã tải hợp lệ xuống thiết bị. Phân tích cần phân biệt ngăn truy cập tiếp theo với xóa bản sao bên ngoài; không cam kết một thao tác xóa thành viên sẽ xóa mọi bản sao.

## 9. Các tình huống nghiệp vụ cần phân tích

### 9.1. Tranh suất cuối và danh sách chờ

An và Bình cùng đăng ký suất cuối của lớp A. Kết quả được xác nhận phải bảo đảm chỉ một người nhận suất; người còn lại chuyển sang chờ hoặc nhận kết quả hết chỗ theo chính sách. Không cấp quyền cho cả hai rồi dùng danh sách LMS để quyết định ai thực sự đăng ký thành công.

Theo quy tắc minh họa, An được xác nhận, Bình vào danh sách chờ:

- An được cấp quyền học sau khi đăng ký có hiệu lực.
- Bình chỉ có quyền xem trạng thái chờ của mình, chưa có quyền vào lớp.
- Nếu An rút, Bình được mời nhận suất; lời mời có hạn không đồng nghĩa đã ghi danh.
- Khi Bình chấp nhận, kiểm tra lại các điều kiện có thể đã đổi, như lịch trùng, điều kiện chương trình và hạn nhận suất, trước khi xác nhận chính thức.
- Lời mời hết hạn không được tạo quyền học kéo dài. Cách giữ và giải phóng suất trong thời gian mời phải được quy định rõ.

Nếu cho phép dự thính trong khi chờ, đó phải là một phê duyệt riêng, không được tạo điểm hay quyền dự thi như người đã đăng ký chính thức.

### 9.2. Chuyển lớp và trùng lịch

An được duyệt chuyển từ A sang B. Cần xác định rõ mốc kết thúc quyền tại A và mốc bắt đầu quyền tại B. Việc chuyển có thể được mô hình hóa bằng quan hệ thay thế giữa hai lần đăng ký hoặc cơ chế chuyển lớp có lưu đầy đủ lịch sử; không được chỉ sửa mã lớp làm mất dấu lớp cũ.

Trước khi xác nhận chuyển, kiểm tra chỗ ở B và lịch của An theo phiên bản lịch đang hiệu lực. Nếu lịch B đổi sau khi đã chuyển và tạo xung đột, đây là vấn đề điều chỉnh kế hoạch học cần được xử lý; không mặc nhiên cho học đồng thời cả A và B.

Bài nộp và điểm ở A không tự động sao chép sang B. Chính sách phải xác định hoạt động nào được công nhận, ai duyệt và cách bảo toàn nguồn gốc. Nếu tạm cho xem tài liệu A trong giai đoạn bàn giao, quyền đó có thời hạn và không mở lại toàn bộ quyền học tại A.

### 9.3. Học lại và nhiều lần đăng ký

An từng học `HP-CSDL` ở kỳ trước và nay được đăng ký học lại lớp A. Lần đăng ký cũ giữ trạng thái, kết quả và các lần thi cũ. Lần đăng ký mới có căn cứ, quyền học và hoạt động đánh giá của kỳ mới.

Không mở khóa lớp cũ để thay cho đăng ký học lại. Một kết quả đạt ở lần học mới cũng không mặc nhiên ghi đè điểm cũ; cách chọn kết quả tích lũy thuộc chính sách kết quả học tập. Quyền xem bản ghi lớp cũ, nếu còn, phải có căn cứ riêng.

### 9.4. Phúc khảo và sửa kết quả

Việc gửi đề nghị phúc khảo không tự tạo quyền vào lớp, nộp lại bài hoặc dự thi lại. Người học cần quyền theo dõi hồ sơ phúc khảo, xem tài liệu được phép và nhận quyết định.

Nếu kết quả phúc khảo của `HP-LT` làm thay đổi đánh giá tiên quyết cho `HP-CSDL`, phải có bước rà soát hồ sơ đăng ký bị ảnh hưởng. Trường cần quy định có cho đăng ký muộn, xử lý lớp đã đầy và bù hoạt động đã bỏ lỡ hay không. Một điểm được sửa thành đạt không tự tạo suất học hoặc bỏ qua xung đột lịch.

### 9.5. Công nhận tín chỉ

Người học được công nhận tín chỉ `HP-LT` có thể đáp ứng tiên quyết `HP-CSDL` nếu quyết định công nhận đã có hiệu lực và được ánh xạ đúng vào chương trình K24-v1. Bằng chứng đang chờ thẩm định chưa có cùng giá trị với quyết định đã được phê duyệt.

Người được công nhận chính học phần `HP-CSDL` cũng không tự có quyền vào bất kỳ lớp CSDL đang mở. Cần phân biệt tín chỉ đã tích lũy với quyền tham gia một lớp. Nếu người học muốn học thêm theo dạng dự thính, xử lý theo chính sách dự thính; nếu muốn học cải thiện, xử lý theo quy định đăng ký tương ứng.

### 9.6. Học phí, hạn chế và khôi phục

Trong ví dụ Minh Sơn, một khoản chưa thanh toán không tự chặn lớp. Nếu trường khác có chính sách chặn theo học phí, cần đặc tả rõ khoản nợ nào, hạn chót, đối tượng miễn/hoãn, trường hợp đang đối soát và phạm vi quyền bị chặn.

Một quyết định hạn chế chỉ có hiệu lực từ thời điểm và trong phạm vi đã được phê duyệt. Khi thanh toán được xác nhận, việc khôi phục còn tùy chính sách: tự động theo điều kiện hay cần quyết định giải tỏa. Không khôi phục quyền đã hết do rút lớp hoặc hoàn tất chỉ vì công nợ về không.

Thông báo cho người học phải chỉ rõ cách xử lý phù hợp, nhưng không công khai thông tin tài chính hoặc lý do kỷ luật cho cả lớp.

### 9.7. Được học nhưng không được thi

An đã được xác nhận vào lớp A và có quyền học. Đến kỳ thi, một điều kiện dự thi chưa được đáp ứng theo `HV-MS-2026.1` có thể khiến lần thi cụ thể chưa được phép tham gia, trong khi quyền xem học liệu hoặc hồ sơ vẫn tồn tại.

Phải có quyết định dự thi theo từng lần thi và cập nhật kết quả xét điều kiện khi có thay đổi. Không dùng vai trò thành viên LMS hoặc đường dẫn buổi học để vượt qua bước xét dự thi. Thi lại, thi bổ sung và học lại là những nghiệp vụ khác nhau; mỗi nghiệp vụ cần căn cứ cấp quyền của chính nó.

## 10. Đồng bộ chậm, thông điệp lặp và sự kiện đến sai thứ tự

Quyền học thường được thực thi ở nhiều nơi nên có thể khác nhau tạm thời. Các yêu cầu nghiệp vụ tối thiểu gồm:

- **Chống xử lý lặp:** cùng một lần đăng ký được gửi lại nhiều lần chỉ tạo một tư cách thành viên hợp lệ, không chiếm thêm suất hoặc sinh thêm kết quả học.
- **Nhận diện thứ tự thay đổi:** mỗi thay đổi có mã đăng ký, phiên bản hoặc dấu thứ tự có thể so sánh, thời điểm hiệu lực và mã sự kiện.
- **Không phục hồi từ dữ liệu cũ:** thông báo “đã xác nhận” đến sau thông báo “đã rút” không được cấp lại quyền của đăng ký đã rút.
- **Đối soát:** so sánh trạng thái quyền mong muốn từ nguồn có thẩm quyền với trạng thái thực tế ở các hệ thống đích; sửa sai khác và lưu dấu xử lý.
- **Tách lỗi kỹ thuật với kết quả học vụ:** chưa cấp được quyền không có nghĩa người học bị từ chối đăng ký.

Ví dụ: `DK-4101` phiên bản 3 đã xác nhận, phiên bản 4 đã rút. Nếu LMS đã nhận phiên bản 4 rồi mới nhận lại phiên bản 3, kết quả phải vẫn là đã rút. Nếu trường hợp có hiệu lực tương lai hoặc hủy một quyết định, cần đánh giá trạng thái có hiệu lực theo dữ liệu và quy tắc phiên bản, không chỉ chọn thông điệp có thời gian nhận mới nhất.

Khi nguồn học vụ không truy cập được, chính sách gián đoạn phải cho biết quyền nào được sử dụng tạm, dữ liệu căn cứ được phép cũ đến mức nào, có chấp nhận người mới hay không và ngoại lệ nào cần duyệt. Không áp dụng một quy tắc “mở hết để tránh gián đoạn” cho lớp học, bài thi và hồ sơ điểm. Nếu người học hợp lệ bị chặn sát giờ học, cần đường xử lý hỗ trợ có xác minh, thay vì yêu cầu giảng viên thêm tự do mọi tài khoản vào lớp.

## 11. Dữ liệu tối thiểu để giải thích một quyết định

Không cần gom mọi dữ liệu thành một hồ sơ khổng lồ. Cần giữ các tham chiếu đủ để truy vết:

| Nhóm | Dữ liệu cần thiết |
|---|---|
| Chủ thể | Mã cơ sở đào tạo, mã người học, tài khoản liên kết, vai trò |
| Căn cứ học vụ | Mã học phần, lớp học phần, kỳ học, lần đăng ký, khóa và chương trình áp dụng |
| Hiệu lực | Trạng thái, thời điểm bắt đầu/kết thúc, phiên bản thay đổi, quyết định liên quan |
| Chính sách | Mã và phiên bản chính sách được chọn, phạm vi áp dụng |
| Tài nguyên/hành động | Không gian LMS, buổi học, học liệu, bản ghi, bài tập hoặc lần thi; hành động yêu cầu |
| Quyết định quyền | Cho phép/từ chối, mã lý do, thời điểm đánh giá, căn cứ hạn chế/ngoại lệ nếu có |
| Thực thi | Hệ thống đích, trạng thái cấp/thu hồi, thời điểm áp dụng, lỗi và lần đối soát |

Ngoại lệ cần có người phê duyệt đúng thẩm quyền, lý do, phạm vi hành động, thời gian hết hiệu lực và tham chiếu hồ sơ. Ví dụ, cho nộp bổ sung một bài không đồng nghĩa được vào mọi lớp hoặc mọi lần thi. Phải quy định rõ ngoại lệ nào có thể được duyệt; một ngoại lệ hỗ trợ không tự sửa chỉ tiêu, thay thế đăng ký chính thức hoặc vượt hạn chế bắt buộc.

Nhật ký dùng để giải quyết tranh chấp nên đủ trả lời: lúc người học bấm vào lớp, trạng thái nào có hiệu lực, hệ thống đang biết phiên bản nào và quyết định nào đã được thực thi? Việc lưu nhật ký, truy cập và thời hạn giữ dữ liệu phải theo chính sách bảo vệ dữ liệu của cơ sở đào tạo.

## 12. Trải nghiệm và thông báo cần phản ánh đúng thực tế

| Tình huống | Thông điệp nghiệp vụ phù hợp |
|---|---|
| Đăng ký đã xác nhận, LMS chưa cấp xong | “Đăng ký của bạn đã được xác nhận. Quyền học đang được đồng bộ.” Kèm thời hạn dự kiến và cách báo hỗ trợ đã được cơ sở đào tạo quy định |
| Đang chờ suất | “Bạn đang ở danh sách chờ của lớp A, chưa có quyền tham gia học.” Hiển thị bước tiếp theo của chính người học |
| Có lời mời nhận suất | Nêu hạn chấp nhận, điều kiện cần kiểm tra lại và hậu quả nếu hết hạn |
| Rút lớp đã hiệu lực | Nêu quyền tham gia/nộp mới đã kết thúc; dẫn đến hồ sơ cá nhân còn được xem |
| Hết thời hạn xem bản ghi | Nêu thời điểm hết quyền và kênh yêu cầu hỗ trợ nếu có; không nói sai rằng đăng ký chưa từng tồn tại |
| Được học nhưng chưa đủ điều kiện dự thi | Tách rõ trạng thái học và trạng thái lần thi, nêu căn cứ được phép thông báo |

Không dùng thông báo chung “không có quyền” cho mọi trường hợp nếu đã biết lý do. Cũng không tiết lộ dữ liệu nội bộ không cần thiết, chẳng hạn danh tính người đang giữ suất cuối hoặc chi tiết hạn chế của một người học khác.

## 13. Sản phẩm mẫu: bộ quyết định quyền học Minh Sơn

### Kịch bản đầu-cuối và đầu ra đã hoàn thành

Dùng đúng dữ kiện mục 3, tại ngày tổ chức buổi A có cửa sổ tham gia đang mở ở 19:00. An và Bình cùng yêu cầu suất cuối. Trong kịch bản này, kết quả xét học vụ xác nhận An nhận suất, Bình chuyển chờ; không suy ra người thắng chỉ từ thời điểm LMS thêm thành viên. Lời mời nhận suất của Bình có hạn đến 18:55, được chấp nhận hợp lệ trước hạn; kiểm tra lại cho thấy tiên quyết vẫn đạt, không trùng lịch và suất đang được giữ cho lời mời. Các mốc dưới đây cùng múi giờ `Asia/Ho_Chi_Minh`.

Sản phẩm bàn giao là bảng kết quả quyết định đã điền và bộ tiêu chí chấp nhận phía dưới. Bảng lưu riêng căn cứ đăng ký và trạng thái thực thi để cán bộ học vụ, hỗ trợ LMS và người nghiệm thu dùng cùng một kết quả mong đợi.

| Mốc/sự kiện | Kết quả học vụ có thẩm quyền | Quyền và thực thi mong đợi | Dấu vết hoặc thông báo cần có |
|---|---|---|---|
| 18:00, tranh suất cuối được phân xử | `DK-4101` của An xác nhận phiên bản 3; Bình chờ, lớp A đủ 30 suất | Chỉ An có căn cứ quyền học A; Bình chưa được học chính thức | Lưu kết quả phân suất, lớp A, kỳ `HK-2026-1`, chương trình K24-v1 và hai chính sách tại mục 3 |
| 18:02, cấp quyền An thất bại | An vẫn đã xác nhận, không nhường suất chỉ vì LMS lỗi | Quyền theo học vụ có, thực thi đang lỗi; mở xử lý hỗ trợ theo ngưỡng của trường | “Đăng ký đã được xác nhận; quyền học đang được xử lý.” Không hứa thời gian chưa được quy định |
| 18:10, LMS áp dụng thành công | Không tạo lần đăng ký mới | An dùng được quyền tương ứng với A trong cửa sổ hợp lệ | Gắn phản hồi cấp quyền với `DK-4101`, phiên bản 3 và hệ thống đích |
| 18:40, An rút có hiệu lực; 18:41 thu hồi xong | `DK-4101` phiên bản 4 đã rút | Dừng tham gia buổi mới/nộp mới; giữ hồ sơ bài đã nộp theo mục 3 | Lưu riêng 18:40 là mốc hiệu lực và 18:41 là mốc thực thi |
| 18:42, mời Bình nhận suất | Bình đang được mời, chưa xác nhận đăng ký | Chưa cấp quyền học; suất được xử lý theo quy tắc giữ suất đã nêu | Hiển thị hạn 18:55 và điều kiện kiểm tra lại, không gọi là “đã vào lớp” |
| 18:50, Bình chấp nhận và kiểm tra lại đạt; 18:52 LMS cấp xong | `DK-4102` được xác nhận vào A; lớp vẫn không vượt 30 suất | Tạo quyền từ lần đăng ký của Bình, không chuyển thành viên An sang Bình | Lưu kết quả kiểm tra lại, thời điểm xác nhận và phản hồi áp dụng |
| 19:00, An và Bình yêu cầu vào buổi A | An đã rút; Bình đã xác nhận, không có hạn chế | Từ chối An; cho Bình tham gia khi các điều kiện buổi vẫn thỏa mãn | Hai quyết định riêng, gắn đúng người, lần đăng ký, hành động và tài nguyên |

**Nhánh ngoại lệ:** Nếu thông báo xác nhận phiên bản 3 của `DK-4101` đến lại lúc 18:45, không cấp lại quyền An vì phiên bản 4 đã có hiệu lực. Nếu Bình không chấp nhận trước hạn, lời mời không tự chuyển thành đăng ký; xử lý giải phóng suất/chọn người kế tiếp theo chính sách danh sách chờ, không dùng quyền LMS làm bằng chứng giữ suất.

**Ba điểm thiết kế và lý do lựa chọn:**

1. **Giữ suất ở nguồn đăng ký, không ở danh sách LMS:** tránh hai người cùng được xác nhận cho một suất khi phản hồi LMS chậm; kết quả phân suất phải có thể truy vết.
2. **Tách đăng ký, quyết định quyền và thực thi:** lỗi cấp quyền của An lúc 18:02 không làm An mất đăng ký; ngược lại, thành viên LMS còn tồn tại sau rút cũng không tạo quyền hợp pháp.
3. **Dùng hiệu lực và phiên bản theo từng lần đăng ký:** ngăn thông báo cũ phục hồi quyền, bảo toàn lịch sử An và tránh gán nhầm bài nộp của An vào `DK-4102` của Bình.

### Bộ tiêu chí chấp nhận đi kèm

Các tiêu chí sau sử dụng bộ dữ kiện Minh Sơn, không phải quy định mặc định của mọi hệ thống.

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| QL-01 | An có `DK-4101` đã xác nhận vào A; yêu cầu vào buổi A trong thời gian cho phép, không có hạn chế | Được vào khi quyền đã được cấp; quyết định truy vết về `DK-4101` và chính sách áp dụng |
| QL-02 | Cùng điều kiện QL-01 nhưng yêu cầu vào buổi của B | Bị từ chối nếu không có đăng ký hoặc ngoại lệ hợp lệ của B |
| QL-03 | Bình chỉ ở danh sách chờ A | Không được cấp quyền học chính thức; xem được trạng thái chờ của mình |
| QL-04 | An và Bình cùng yêu cầu suất cuối A | Chỉ một đăng ký được xác nhận cho suất đó; không cấp quyền chính thức cho người chưa có suất |
| QL-05 | Bình được mời nhận suất nhưng chưa chấp nhận hoặc lời mời đã hết hạn | Không được vào lớp dựa trên lời mời đó |
| QL-06 | Đăng ký An đã có hiệu lực nhưng đồng bộ LMS lỗi | Giữ kết quả đăng ký; hiển thị lỗi cấp quyền/đang xử lý, tạo đầu việc xử lý theo ngưỡng |
| QL-07 | An rút A có hiệu lực, sau đó nhận lại sự kiện xác nhận cũ | Không khôi phục quyền A từ sự kiện cũ; vẫn giữ hồ sơ bài nộp theo chính sách |
| QL-08 | An được chuyển A sang B có hiệu lực | Quyền A và B phản ánh mốc chuyển; không nhân đôi suất, bài nộp hoặc quyền ngoài phạm vi bàn giao |
| QL-09 | An đăng ký học lại ở kỳ mới | Quyền gắn với lần đăng ký mới; kết quả và lần thi cũ không bị ghi đè |
| QL-10 | Một kết quả tiên quyết đang phúc khảo nhưng chưa có quyết định sửa | Không coi đề nghị phúc khảo là kết quả đã đạt để tự cấp quyền |
| QL-11 | Có quyết định công nhận `HP-LT` hợp lệ cho chương trình K24-v1 | Có thể dùng làm căn cứ tiên quyết theo quy định; vẫn cần đăng ký CSDL, suất và lịch hợp lệ |
| QL-12 | An có công nợ nhưng không có quyết định hạn chế theo bộ quy tắc Minh Sơn | Không tự chặn lớp chỉ vì công nợ |
| QL-13 | Một hạn chế được giải tỏa nhưng An đã rút lớp trước đó | Không khôi phục quyền học của đăng ký đã rút |
| QL-14 | An được học nhưng lần thi cụ thể chưa đủ điều kiện | Không được vào lần thi đó; các quyền khác được đánh giá riêng |
| QL-15 | Thời hạn xem bản ghi sau khi hoàn tất đã kết thúc | Dừng quyền xem bản ghi; quyền xem kết quả cá nhân theo chính sách lưu trữ vẫn được xét riêng |
| QL-16 | Cán bộ thêm tay một thành viên vào LMS mà không có căn cứ hợp lệ | Phát hiện sai khác khi đối soát; không coi thao tác này là một đăng ký được xác nhận |

Bổ sung kiểm thử tại đúng mốc bắt đầu/kết thúc hiệu lực, thay đổi lịch, hủy buổi, gửi yêu cầu lặp, lỗi từng hệ thống đích và hai chính sách khác nhau cho hai khóa. Nếu chưa xác định kết quả mong đợi ở mốc biên thì đặc tả chưa đủ để nghiệm thu.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cấp quyền theo `HP-CSDL` cho cả A và B | Bỏ qua lớp, kỳ và lần đăng ký, làm lộ tài nguyên lớp không đăng ký | Sai: có học phần là vào mọi lớp. Đúng: gắn quyền với `DK-4101`, `CSDL-261-A`, `HK-2026-1` và hành động cụ thể |
| Đồng nhất tài khoản, thành viên LMS, đăng ký và dự thi | Một tài khoản đang hoạt động hoặc thành viên thêm tay có thể bị coi là đã đủ học vụ | Tách quan hệ định danh, đăng ký, phân quyền và lần thi; đối soát mỗi quyền về nguồn có thẩm quyền |
| Cho danh sách chờ học đầy đủ rồi mới xét suất | Tranh suất cuối có thể tạo hai người học chính thức cho một chỗ | Xác nhận suất trước khi tạo quyền; lời mời chưa chấp nhận chỉ cho xem tiến độ chờ |
| Dùng chính sách mới nhất cho mọi khóa | Mất căn cứ của chương trình cũ, có thể chặn sai tiên quyết hoặc thay đổi quyền hồi tố | Chọn theo cơ sở, khóa, chương trình, phạm vi và hiệu lực; lưu mã/phiên bản đã áp dụng cho từng quyết định |
| Tự chặn lớp vì công nợ, hoặc tự mở vì đang phúc khảo/chờ công nhận | Dữ kiện nguồn bị nhầm thành quyết định học vụ đã có hiệu lực | Theo Minh Sơn, chỉ hạn chế hợp lệ mới chặn quyền tương ứng; chỉ quyết định sửa kết quả/công nhận có hiệu lực mới dùng khi xét điều kiện |
| Xóa toàn bộ bài nộp khi rút, hoặc mở lớp cũ để học lại | Nhầm thu hồi hành động với hủy lịch sử, làm mất bằng chứng và trộn lần học | Giữ hồ sơ theo chính sách lưu trữ, tách quyền xem hồ sơ; học lại dùng lần đăng ký mới, không ghi đè lần thi/kết quả cũ |
| Sự kiện nào đến sau cũng được áp dụng | Thông báo xác nhận cũ có thể phục hồi quyền đã rút | So sánh phiên bản/hiệu lực theo cùng mã đăng ký; `DK-4101` phiên bản 3 đến sau phiên bản 4 không đảo ngược quyết định rút |
| Giải tỏa hạn chế là khôi phục tất cả quyền | Không xét người học đã rút, hoàn tất hoặc hết thời hạn tài nguyên | Đánh giá lại căn cứ hiện hành và từng hành động; giải tỏa không tự khôi phục đăng ký đã rút |
| Có đường dẫn buổi học là đủ quyền | Liên kết lưu cũ hoặc chuyển tiếp cho người khác có thể vượt quyền nếu không kiểm tra | Kiểm tra đúng người, lớp, buổi, thời gian và quyền hiện hành tại lúc tham gia; không coi URL là căn cứ học vụ |
| Thêm tay mọi tài khoản khi LMS bị lỗi | Cách hỗ trợ bỏ qua thẩm quyền, thời hạn và đối soát, kéo dài quyền ngoài phạm vi | Chỉ dùng ngoại lệ được phép, có người duyệt, hành động, thời hạn và hồ sơ; đối soát sau xử lý, không âm thầm tạo đăng ký |

## Bài thực hành

Các bài dưới đây là **những ca độc lập với sản phẩm mẫu và với nhau**, không ghép lịch sử giữa các ca dù dùng lại tên người hay mã đăng ký; dữ kiện bổ sung đều giả định phục vụ học tập. Độ khó tăng từ nhận diện phạm vi đến xử lý mốc biên, chuỗi thay đổi và tổng hợp chính sách.

### Bài 1. Phân loại căn cứ quyền

Tại một buổi A đang trong cửa sổ tham gia, không có hạn chế bổ sung: An có `DK-4101` đã xác nhận vào A, quyền LMS đã cấp; Bình chỉ đang chờ A; Chi được công nhận chính học phần `HP-CSDL` nhưng không có đăng ký A hay phê duyệt dự thính; Dũng có đăng ký hợp lệ và quyền LMS của B, không có quan hệ với A.

**Đầu ra:** Lập bảng bốn người với quyết định vào buổi A, căn cứ và một quyền khác còn được xét riêng. Không suy ra rằng tích lũy tín chỉ hoặc có quyền B tạo quyền A.

### Bài 2. Hạn nhận suất và điều kiện thay đổi

Bình đang có lời mời suất A; giả định chính sách bài này quy định chỉ chấp nhận khi `thời điểm chấp nhận < 19:10`, cùng múi giờ `Asia/Ho_Chi_Minh`. Cần kiểm tra lại lịch và điều kiện chương trình trước khi xác nhận. Xét hai ca độc lập: (a) Bình chấp nhận 19:09 nhưng lịch học hợp lệ mới được công bố làm trùng A; (b) Bình chấp nhận đúng 19:10, không trùng lịch. Chưa có ngoại lệ chuyển lịch hoặc gia hạn được duyệt.

**Đầu ra:** Với từng ca, xác định lời mời còn hạn hay không, có được xác nhận và cấp quyền học không, thông báo cho Bình và bước xử lý suất còn phải tuân theo chính sách. Không tự giả định vị trí chờ sau khi không nhận suất.

### Bài 3. Rút lớp, sự kiện cũ và độ trễ cấp quyền

Dùng dữ kiện Minh Sơn ở mục 3 và chuỗi sự kiện giả định sau. Tất cả mốc giờ cùng một ngày trong kỳ, múi giờ `Asia/Ho_Chi_Minh`:

1. 18:00: `DK-4101` của An vào A được xác nhận, phiên bản 3. Bình đang chờ suất.
2. 18:02: LMS đã cấp quyền học A cho An.
3. 18:50: An rút A có hiệu lực, `DK-4101` lên phiên bản 4.
4. 18:51: Bình nhận lời mời suất A, hạn chấp nhận 19:10; chưa chấp nhận.
5. 18:52: LMS đã thu hồi quyền học A của An.
6. 18:53: LMS nhận lại thông báo phiên bản 3 của `DK-4101`.
7. 18:55: An và Bình đều bấm vào buổi A, cửa sổ tham gia đang mở.
8. 19:00: Bình chấp nhận lời mời. Việc kiểm tra lại điều kiện đều đạt, đăng ký `DK-4102` được xác nhận; việc cấp quyền LMS chưa hoàn tất.
9. 19:01: Bình bấm vào buổi A nhưng hệ thống đích chưa có quyền.
10. 19:02: Quyền học của Bình đã được cấp thành công.

**Đầu ra:**

- Xác định quyền học chính thức và khả năng sử dụng thực tế của từng người ở 18:55, 19:01 và 19:02.
- Nêu tác động đúng của thông báo cũ đến lúc 18:53.
- Viết thông báo ngắn cho Bình lúc 19:01.
- Chỉ ra thông tin cần lưu để giải quyết khiếu nại của An nếu An nói vẫn thấy lớp trong danh sách đã lưu trên thiết bị.
- Nếu An có bài nộp trước 18:50, nêu những gì cần giữ và những hành động nào không được tự mở lại.

### Bài 4. Học lại, công nhận tín chỉ và quyền dự thi

Dũng thuộc cơ sở Minh Sơn, khóa K23, chương trình `CT-CNTT-K23-v2`; quyết định áp dụng chỉ rõ dùng `HV-MS-K23-v2` và `ONLINE-MS-K23-v2` trong kỳ này. Bộ `ONLINE-MS-2026.1` ở mục 3 chỉ áp dụng K24, dù ngày ban hành mới hơn. Theo chính sách K23 giả định: công nhận `HP-LT` có hiệu lực và ánh xạ đúng chương trình được dùng để đạt tiên quyết; quyền thi xét riêng từng lần; không chặn học vì công nợ khi chưa có quyết định hạn chế.

Dũng có quyết định công nhận `HP-LT` đã hiệu lực. Kết quả CSDL của lần thi cũ `THI-8000`, thuộc lần đăng ký cũ `DK-3000`, đang có đề nghị phúc khảo, chưa có quyết định sửa. Dũng đã được kiểm tra đạt điều kiện đăng ký học lại, có chỗ, không trùng lịch và xác nhận `DK-4200` vào A; LMS đã cấp quyền, buổi A đang trong cửa sổ hợp lệ. Một quyết định xét dự thi hiện hành xác định chưa đủ điều kiện cho `THI-9100`. Dũng còn công nợ nhưng không có quyết định hạn chế học.

**Đầu ra:** Viết bảng quyết định cho việc vào buổi A, vào `THI-9100`, thay đổi hồ sơ lần học cũ và sử dụng công nhận `HP-LT`; ghi rõ chính sách/căn cứ của mỗi dòng. Viết ba tiêu chí chấp nhận chứng minh không dùng sai phiên bản, không ghi đè lịch sử học lại và không suy quyền thi từ thành viên LMS.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 và lý do</summary>

**Bài 1.**

| Người | Vào buổi A? | Giải thích và quyền khác cần tách |
|---|---|---|
| An | Có | Đúng đăng ký A, còn hiệu lực và đã cấp quyền, buổi hợp lệ; quyền dự thi vẫn cần xét lần thi riêng |
| Bình | Không | Danh sách chờ chưa tạo tư cách học chính thức; được xem trạng thái chờ của mình theo chính sách |
| Chi | Không | Công nhận tín chỉ không phải đăng ký lớp A; được xem quyết định công nhận/hồ sơ cá nhân theo phạm vi cho phép |
| Dũng | Không | Đăng ký B không có hiệu lực cho A; quyền học B được đánh giá trong phạm vi B |

**Bài 2.** Ca (a) nhận trước hạn nhưng không đạt kiểm tra lại lịch, nên chưa được xác nhận/cấp quyền; thông báo “Chưa thể xác nhận suất A do lịch học bị trùng”, kèm hướng xử lý xung đột theo trường. Ca (b) hết hạn vì quy tắc dùng dấu `<`, nên không xác nhận từ lời mời đó dù lịch đạt; thông báo “Lời mời nhận suất A đã hết hạn”. Cả hai ca phải xử lý giữ/giải phóng suất và thứ tự chờ theo quy định, không cấp quyền trước, không tự gia hạn hoặc tự xác định Bình mất/giữ vị trí nếu đề chưa cho quy tắc.

**Bài 3.**

- **18:55:** An không còn quyền học A. Bình chưa có quyền học chính thức vì lời mời chưa được chấp nhận và chưa được xác nhận đăng ký. Cả hai không được tham gia buổi A theo các căn cứ đã nêu.
- **19:01:** An vẫn không còn quyền học A. Bình đã có căn cứ quyền học từ `DK-4102`, nhưng chưa dùng được ở hệ thống đích do chưa cấp quyền xong. Đây là lỗi/độ trễ thực thi, không phải Bình còn chờ suất.
- **19:02:** An vẫn không còn quyền học A. Bình có đăng ký hiệu lực và quyền đã được cấp, nên được tham gia nếu các điều kiện buổi học khác vẫn thỏa mãn.
- Thông báo phiên bản 3 không được đảo ngược kết quả rút ở phiên bản 4.
- Thông báo có thể là: “Đăng ký lớp A của bạn đã được xác nhận. Quyền vào buổi học đang được đồng bộ.” Chỉ nêu thời hạn xử lý hoặc đường hỗ trợ nếu đó là thông tin đã được cơ sở đào tạo quy định.
- Cần truy vết lần đăng ký, phiên bản, thời điểm hiệu lực rút, thời điểm thu hồi, tài nguyên được yêu cầu và kết quả kiểm tra quyền. Một danh sách lớp lưu cũ trên thiết bị không phải căn cứ tiếp tục học.
- Giữ bài đã nộp, biên nhận, nhận xét và điểm cần lưu. Quyền xem hồ sơ cá nhân được xét riêng; không vì giữ dữ liệu mà mở lại quyền vào buổi mới, xem mọi bản ghi hoặc nộp bài mới.

**Bài 4.**

| Nội dung | Kết quả và căn cứ |
|---|---|
| Vào buổi A | Cho phép theo `DK-4200`, `ONLINE-MS-K23-v2` và cửa sổ buổi hiện hành, vì đăng ký hợp lệ, thực thi đã cấp và không có hạn chế; công nợ đơn thuần không chặn trong ca này |
| Vào `THI-9100` | Không cho dự thi theo quyết định xét lần thi và `HV-MS-K23-v2`; thành viên LMS không thay thế điều kiện thi |
| Hồ sơ `DK-3000` / `THI-8000` | Giữ nguyên khi chưa có quyết định phúc khảo; lần học lại `DK-4200` không ghi đè lịch sử hoặc tự sửa điểm cũ |
| Dùng công nhận `HP-LT` | Được dùng để xét tiên quyết vì quyết định đã hiệu lực, ánh xạ đúng chương trình K23-v2 theo `HV-MS-K23-v2`; không vì vậy tự tạo quyền học mọi lớp CSDL |

Ba tiêu chí chấp nhận: (1) Given Dũng thuộc K23 với quyết định áp dụng nêu trên, When xét quyền, Then ghi căn cứ K23-v2, không tự chọn chính sách K24 mới hơn. (2) Given `DK-4200` là lần học lại mới, When cấp quyền A, Then giữ nguyên `DK-3000`/`THI-8000` và liên kết lịch sử thay vì ghi đè. (3) Given LMS đã cấp quyền A nhưng quyết định xét `THI-9100` chưa đủ điều kiện, When yêu cầu vào thi, Then từ chối lần thi đó và không tự thu hồi quyền học A.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một không gian LMS dùng chung cho hai lớp không có nghĩa hai nhóm được xem bài nộp của nhau?
2. Mốc hiệu lực quyết định và mốc LMS áp dụng khác nhau thế nào? Mốc nào quyết định quyền học vụ đã chấm dứt?
3. Khi điểm tiên quyết bị sửa sau khi đã xác nhận đăng ký, vì sao không nên tự tính lại rồi xóa quyền ở mỗi lần bấm vào lớp?
4. Khi nguồn đăng ký tạm không truy cập được, tại sao không dùng quy tắc “mở tất cả” cho lớp học, hồ sơ điểm và phòng thi?
5. Ngoại lệ cho nộp bổ sung một bài cần giới hạn những gì để không trở thành quyền học toàn bộ lớp?
6. Tại sao thông báo cho người chờ suất không nên nêu danh tính người đang giữ suất cuối hoặc lý do tài chính của họ?

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. Không gian LMS là nơi thực thi, còn phạm vi quyền xuất phát từ từng lớp và quan hệ hợp lệ. Cần phân nhóm và giới hạn tài nguyên, vì quyền truy cập không gian chung không cho phép đọc dữ liệu cá nhân của nhóm khác.
2. Mốc hiệu lực là khi quyết định bắt đầu tác động theo học vụ; mốc áp dụng là khi hệ thống đích thực thi xong. Quyền học vụ chấm dứt theo mốc hiệu lực, còn chênh lệch sau đó phải được ghi nhận và xử lý như sai khác thực thi.
3. Việc sửa điểm cần quy trình rà soát đăng ký bị ảnh hưởng và quyết định theo chính sách. Tự xóa ngay có thể bỏ qua thẩm quyền, ngoại lệ và quyền giải trình của người học; kiểm tra vào lớp chủ yếu xét căn cứ hiện hành đã được quyết định.
4. Mỗi hành động có rủi ro và căn cứ khác nhau. Chính sách gián đoạn phải nêu tuổi dữ liệu được chấp nhận, đối tượng, thời hạn, cách xác minh và quyền nào bị dừng, thay vì bỏ mọi kiểm soát khi thiếu dữ liệu.
5. Cần người phê duyệt có thẩm quyền, người học/lần đăng ký, bài cụ thể, hành động được làm, cửa sổ hiệu lực và lý do/hồ sơ. Giới hạn này ngăn quyền nộp bổ sung bị dùng để vào lớp khác, xem mọi bản ghi hoặc dự thi.
6. Những dữ kiện đó không cần để người học biết trạng thái chờ của mình và có thể làm lộ thông tin cá nhân. Chỉ thông báo trạng thái, hạn và bước tiếp theo của chính người nhận theo chính sách.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định tham chiếu đúng cơ sở, người học, lớp học phần, kỳ học và lần đăng ký, không chỉ mã học phần.
- [ ] Xác định được chương trình theo khóa, mã/phiên bản chính sách và thời điểm áp dụng; có ca hai khóa dùng chính sách khác nhau.
- [ ] Ma trận tách quyền buổi trực tiếp, học liệu/bản ghi, nộp mới, hồ sơ cá nhân và dự thi.
- [ ] Ca tranh suất cuối chỉ có một kết quả xác nhận cho một suất, không dùng thành viên LMS để phân suất.
- [ ] Danh sách chờ, lời mời chưa nhận và lời mời hết hạn không tự tạo quyền học; quy tắc biên có thời điểm và múi giờ.
- [ ] Xác nhận hoặc chuyển lớp kiểm tra tiên quyết, chỗ và lịch theo căn cứ hiện hành; không bỏ qua kiểm tra lại khi nhận suất.
- [ ] Rút/chuyển có mốc hiệu lực, thu hồi đúng hành động và xử lý hệ thống đích, đồng thời giữ hồ sơ cần lưu.
- [ ] Thử sự kiện lặp và xác nhận cũ đến sau rút; quyền đã thu hồi không sống lại và không tạo thêm lần đăng ký.
- [ ] Tách kết quả học vụ với cấp/thu hồi LMS; có đầu việc đối soát, người xử lý và thông báo khi sai khác.
- [ ] Học lại, phúc khảo, công nhận tín chỉ và từng lần thi giữ căn cứ riêng, không ghi đè lịch sử hoặc suy quyền ngoài phạm vi.
- [ ] Ngoại lệ/hạn chế ghi người duyệt, phạm vi, hiệu lực; giải tỏa chỉ khôi phục quyền còn căn cứ và không tự sửa trạng thái đăng ký.
- [ ] Thông báo và nhật ký đủ giải thích quyết định nhưng không lộ bài nộp, điểm, công nợ hoặc thông tin chờ của người khác.

## Kết luận

Quyền vào lớp trực tuyến là kết quả của một quan hệ học vụ có hiệu lực và một chính sách xác định, được thực thi theo từng hành động. Mô hình tốt phải phân biệt được đăng ký với việc cấp quyền, lớp học phần với không gian LMS, quyền học với quyền thi, quyền hiện tại với hồ sơ lịch sử. Khi có tranh suất, chuyển lớp, học lại hoặc thay đổi kết quả, hệ thống cần giữ đúng căn cứ, thời điểm và phiên bản để vừa bảo vệ quyền lợi người học vừa giữ tính nhất quán của quản lý đào tạo.

## Tài liệu tham khảo

- **1EdTech — OneRoster, phần Users, Classes và Enrollments.** Tra cứu cách phân biệt người dùng, lớp và quan hệ ghi danh khi trao đổi danh sách giữa hệ thống đào tạo với LMS; đây là chuẩn trao đổi, không thay thế quy chế học vụ của trường. Cổng chính thức: [1EdTech](https://www.1edtech.org/), tra tiêu đề OneRoster trong Standards.
- **1EdTech — Learning Tools Interoperability (LTI) Core và Names and Role Provisioning Services.** Tra cứu ngữ cảnh lớp, vai trò và quan hệ thành viên khi liên kết công cụ học tập; không suy quyền dự thi hoặc kết quả đăng ký học vụ chỉ từ vai trò công cụ. Cổng chính thức: [1EdTech](https://www.1edtech.org/), tra tiêu đề LTI trong Standards.
- **MoodleDocs — Enrolment, Unenrolment và Roles and permissions.** Tra cứu khác biệt giữa ghi danh, ngừng ghi danh và quyền theo vai trò khi đối chiếu cách thực thi LMS; cấu hình thực tế vẫn phải phản ánh chính sách của cơ sở đào tạo. Tài liệu chính thức: [MoodleDocs](https://docs.moodle.org/), chọn phiên bản và mục tương ứng.

