# Xử lý gửi lại yêu cầu khi chưa nhận được kết quả

> **Trọng tâm bài học:** Phân tích cách khôi phục kết quả đăng ký học phần khi sinh viên chưa nhận được phản hồi, đồng thời bảo vệ suất, danh sách chờ và học phí khỏi tác động lặp. **Nguyên tắc cốt lõi:** Chưa nhận được kết quả không có nghĩa là đăng ký thất bại; gửi lại cùng ý định phải dùng cùng khóa, không tạo lần đăng ký mới hay xét lại một kết quả đã hoàn tất.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt gửi lại một yêu cầu với một lần đăng ký mới, học lại và thi lại.
- Xác định khi nào phải tra cứu, khi nào được gửi lại và khi nào phải mở thao tác mới.
- Mô tả quy tắc chống tạo tác động lặp khi tranh suất cuối, vào danh sách chờ và cập nhật học phí.
- Kiểm chứng điều kiện theo chương trình của khóa và phiên bản chính sách học vụ của cơ sở đào tạo.
- Viết các tình huống nghiệm thu cho mất phản hồi, yêu cầu đồng thời và kết quả chưa rõ.

## 1. Vì sao đây là một vấn đề nghiệp vụ đào tạo?

Trong đợt đăng ký học phần, sinh viên bấm **Đăng ký** lớp học phần rồi màn hình chờ quá lâu. Sinh viên bấm lại, tải lại trang hoặc mở điện thoại để thử lần nữa. Hệ thống có thể đã giữ suất và ghi nhận đăng ký, nhưng phản hồi chưa đến được thiết bị.

Nếu mỗi lần bấm được coi là một đăng ký mới, hệ thống có thể chiếm nhiều suất, tạo nhiều dòng học phí hoặc đưa một sinh viên vào danh sách chờ nhiều lần. Ngược lại, nếu mặc định mọi lần hết thời gian chờ đều thất bại, sinh viên có thể bỏ một suất đã đăng ký thành công để đăng ký sang lớp khác.

Bài toán cần giải quyết là:

> Một ý định đăng ký có thể được truyền nhiều lần, nhưng chỉ tạo tối đa một kết quả nghiệp vụ đã cam kết. Khi chưa xác định được kết quả, hệ thống phải giúp người học tra cứu và tiếp tục đúng yêu cầu cũ.

“Chưa nhận được kết quả” không đồng nghĩa với “chưa đăng ký” hay “đăng ký thất bại”. Đây là nguyên tắc xuyên suốt khi phân tích luồng tuyển sinh đã chuyển sang nhập học, xây dựng chương trình, mở lớp và đăng ký học phần. Kết quả đăng ký còn được dùng cho xếp lịch, tổ chức thi, học phí và xét hoàn thành chương trình, nên sai lệch ở bước này không chỉ là lỗi hiển thị.

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong bài | Gửi lại có làm phát sinh đối tượng mới không? |
|---|---|---|
| Học phần | Đơn vị kiến thức có mã và số tín chỉ, ví dụ CSDL201 | Không |
| Lớp học phần | Một lần mở học phần trong kỳ, có mã lớp, lịch và sức chứa | Không |
| Kỳ học | Khoảng tổ chức đào tạo và đăng ký theo lịch học vụ | Không |
| Lần đăng ký | Bản ghi nghiệp vụ về việc sinh viên đăng ký một lớp học phần, có trạng thái và lịch sử | Không được tạo thêm chỉ vì truyền lại cùng yêu cầu |
| Lượt truyền yêu cầu | Một lần thiết bị gửi dữ liệu qua mạng | Có thể có nhiều lượt cho cùng một ý định |
| Lần thi | Một lần dự thi/đánh giá theo kế hoạch thi và chính sách tương ứng | Không; gửi lại đăng ký không phải thi lại |
| Lần học lại | Một lần học theo quy định học lại, thường gắn với lần đăng ký khác | Chỉ phát sinh từ một ý định nghiệp vụ mới hợp lệ, không từ việc bấm lại |

Trong bài, một yêu cầu đăng ký bị từ chối có nhật ký xử lý, nhưng không vì thế mà trở thành một đăng ký có hiệu lực. Nếu cơ sở đào tạo lưu cả các lần đăng ký bị từ chối trong cùng bảng, cần phân biệt rõ trạng thái đó với việc đã chiếm suất.

Ví dụ: sinh viên đã đăng ký CSDL201 ở kỳ trước nhưng không đạt. Việc đăng ký lại ở kỳ mới có thể là **học lại** theo chính sách. Ba lần gửi cùng yêu cầu đăng ký lớp CSDL201-L02 ở kỳ mới vẫn chỉ là ba lượt truyền của **một** ý định học lại. Chúng không được tạo ba lần đăng ký hay ba lần thi.

## 3. Bối cảnh minh họa và giới hạn áp dụng

Toàn bộ dữ kiện dưới đây là **giả định học tập**, không phải quy chế chung của các trường.

| Thành phần | Dữ kiện minh họa |
|---|---|
| Cơ sở đào tạo | Cơ sở A |
| Sinh viên | SV042, khóa K2025 |
| Chương trình áp dụng | CNTT-K2025, phiên bản 2 |
| Kỳ học | HK1-2027 |
| Đợt đăng ký | DK-HK1-2027-D1 |
| Chính sách đăng ký | A-DKHP, phiên bản 3, áp dụng cho đợt này |
| Học phần cần đăng ký | CSDL201, 3 tín chỉ |
| Lớp học phần | CSDL201-L02 |
| Điều kiện tiên quyết | CTDL101 đạt từ 5,0 hoặc có quyết định công nhận tương đương đã có hiệu lực |
| Trần tín chỉ | 20 tín chỉ có hiệu lực trong kỳ; danh sách chờ không tính vào tổng này |
| Trùng lịch | Không cho hai lớp có các buổi học thực tế giao nhau; xét cả khoảng ngày học |
| Suất cuối | L02 chỉ còn một suất tại thời điểm bắt đầu tình huống |
| Danh sách chờ | Một vị trí đang hoạt động cho một sinh viên tại một lớp; vào chờ chưa phải đăng ký thành công |
| Mốc xét hạn | Yêu cầu phải được máy chủ tiếp nhận bền vững trước hạn; việc kiểm tra và cấp suất vẫn phải hoàn tất theo quy tắc của đợt |
| Kết thúc xử lý | Mọi yêu cầu đã tiếp nhận trước hạn phải được xác định kết quả trước khi chốt danh sách lớp |
| Thời gian giữ dấu chống lặp | Đến 30 ngày sau khi kết thúc đợt; hết thời gian này không tự coi yêu cầu cũ là yêu cầu mới |

Với giả định mốc xét hạn này, gói tin đến thiết bị trung gian nhưng chưa được hệ thống đăng ký tiếp nhận bền vững **không** đủ bằng chứng đúng hạn. Tiếp nhận đúng hạn cũng không phải lời hứa giữ suất.

Các cơ sở có thể chọn quy tắc khác, chẳng hạn chỉ công nhận giao dịch hoàn tất trước giờ khóa sổ. Người phân tích phải ghi rõ cơ sở, đợt áp dụng, phiên bản và mốc thời gian có thẩm quyền, không suy từ đồng hồ trên điện thoại sinh viên.

Trước khi xử lý yêu cầu, hệ thống phải xác định chương trình thực sự áp dụng cho SV042. Không dùng chương trình mới nhất của ngành thay cho CNTT-K2025 phiên bản 2 chỉ vì tên học phần giống nhau.

## 4. Tách trạng thái yêu cầu khỏi trạng thái đăng ký

Có hai vòng đời liên quan nhưng không đồng nhất.

### 4.1. Trạng thái xử lý yêu cầu

| Trạng thái | Hệ thống biết điều gì? | Cách xử lý khi sinh viên quay lại |
|---|---|---|
| Chưa rõ từ phía thiết bị | Thiết bị chưa có phản hồi đáng tin cậy | Tra cứu bằng mã yêu cầu hoặc gửi lại đúng mã đó |
| Đã tiếp nhận | Hệ thống đã lưu yêu cầu, chưa có kết quả cuối | Hiển thị đang xử lý; không tạo yêu cầu mới |
| Đang xử lý | Yêu cầu đang được kiểm tra/cấp suất | Trả cùng trạng thái và mã tra cứu |
| Hoàn tất thành công | Đã cam kết đăng ký có hiệu lực | Trả kết quả gốc cùng mã lần đăng ký |
| Hoàn tất vào danh sách chờ | Đã tạo vị trí chờ, chưa cấp suất | Trả mã danh sách chờ và trạng thái chờ |
| Hoàn tất bị từ chối | Có lý do nghiệp vụ xác định | Trả lại kết quả từ chối đã ghi nhận |
| Cần đối soát | Có sự cố khiến chưa đủ bằng chứng kết luận | Giữ mã yêu cầu, đối soát trước khi cho mở ý định thay thế |

“Đang xử lý” không được kéo dài vô hạn. Cơ sở phải quy định thời hạn chuyển đối soát và trách nhiệm xử lý trước khi chốt lớp. Thời hạn đó không tự động biến một kết quả chưa rõ thành thất bại.

### 4.2. Trạng thái nghiệp vụ

Một lần đăng ký có thể đi qua các trạng thái như có hiệu lực, đã rút hoặc bị hủy theo quyết định. Một mục danh sách chờ có thể đang chờ, đã được cấp suất, hết hạn hoặc đã rời danh sách.

Ví dụ, yêu cầu R01 đã hoàn tất thành công lúc 09:00. Sau đó sinh viên chủ động rút lớp bằng yêu cầu R02. Đến 09:10, một lượt gửi lại R01 đến muộn:

- R01 vẫn có kết quả lịch sử là đăng ký thành công.
- Lần đăng ký hiện tại đã rút.
- Gửi lại R01 không được khôi phục lớp hay lấy lại suất.
- Màn hình cần thể hiện “Yêu cầu đã thành công trước đó; đăng ký hiện đã rút”, thay vì chỉ hiện một thông báo thành công cũ dễ gây nhầm.

Tương tự, một yêu cầu vào danh sách chờ đã hoàn tất không nhất thiết giữ nguyên vị trí chờ mãi mãi. Khi có biến động, tra cứu phải phân biệt kết quả gốc của yêu cầu với tình trạng hiện tại của mục chờ.

## 5. Khóa chống lặp gắn với ý định, không gắn với lần gửi

Một cơ chế thường dùng là **khóa chống lặp**: mã ổn định nhận diện một ý định thao tác. Thiết bị tạo hoặc nhận mã này trước lượt gửi đầu tiên và dùng lại nó khi mất phản hồi.

Ví dụ khóa `REG-SV042-8F31` đại diện cho ý định đăng ký CSDL201-L02 trong HK1-2027, không phải cho mọi lần đăng ký CSDL201 trong suốt quá trình học.

### 5.1. Những dữ kiện phải được liên kết

| Nhóm | Dữ kiện cần liên kết với yêu cầu |
|---|---|
| Phạm vi | Cơ sở đào tạo, người thực hiện đã xác thực, sinh viên được thao tác và loại hành động |
| Ý định | Khóa chống lặp và mã yêu cầu do hệ thống cấp |
| Nội dung nghiệp vụ | Kỳ học, đợt đăng ký, lớp học phần, loại đăng ký nếu có và lựa chọn vào danh sách chờ |
| Ngữ cảnh kiểm tra | Chương trình của khóa, phiên bản chính sách và bằng chứng điều kiện tại thời điểm kiểm tra có thẩm quyền |
| Kết quả | Trạng thái xử lý, mã lần đăng ký hoặc mã mục chờ, lý do từ chối và thời điểm cam kết |
| Truy vết | Các lượt gửi, thời điểm tiếp nhận và liên kết tác động học phí liên quan |

Không tin cậy mã sinh viên hoặc phiên bản chính sách do thiết bị tự khai như bằng chứng quyền thao tác. Máy chủ xác định quyền, chương trình và chính sách áp dụng.

Các trường nghiệp vụ có ý nghĩa cần được chuẩn hóa để so sánh. Thay đổi mã lớp hoặc lựa chọn danh sách chờ là thay đổi ý định. Một mã theo dõi kết nối hoặc thời gian gửi lại không làm thay đổi ý định.

### 5.2. Quy tắc xử lý khóa

1. **Cùng khóa, cùng nội dung:** trả lại kết quả đã lưu hoặc trạng thái đang xử lý; không cấp thêm suất.
2. **Cùng khóa, khác nội dung:** từ chối vì xung đột nội dung; không sửa kết quả cũ.
3. **Khác khóa nhưng cùng đăng ký đang có hiệu lực:** kiểm tra bất biến nghiệp vụ để không tạo hai đăng ký trùng.
4. **Khóa cũ sau khi rút lớp:** trả lịch sử cũ; đăng ký lại cần ý định mới và phải qua điều kiện hiện hành.
5. **Khóa đã vượt thời gian lưu:** tra cứu lịch sử/đối soát theo chính sách; không âm thầm thực hiện lại như lần đầu.

Khóa không phải mật khẩu và không thay thế việc xác thực. Mỗi lần tra cứu hoặc gửi lại đều phải kiểm tra quyền truy cập để không lộ thông tin đăng ký của sinh viên khác.

### 5.3. Vì sao không chỉ dùng bộ sinh viên + học phần?

Bộ đó có thể giúp phát hiện trùng ở một phạm vi nhất định, nhưng quá rộng để đại diện cho ý định:

- Học phần có thể được học lại ở kỳ sau.
- Sinh viên có thể rút rồi đăng ký lại đúng lớp trong thời gian cho phép.
- Có thao tác đổi lớp thay cho đăng ký mới.
- Một chương trình có thể cho phép các cấu hình học đặc biệt mà chính sách phải chỉ rõ.

Vì vậy cần cả mã nhận diện yêu cầu lẫn ràng buộc nghiệp vụ có phạm vi rõ. Với Cơ sở A trong ví dụ, không được có đồng thời hai đăng ký có hiệu lực cho cùng một học phần của cùng sinh viên trong cùng kỳ. Đây là chính sách minh họa của A, không phải quy tắc phổ quát.

## 6. Luồng xử lý khi kết quả chưa đến

Sơ đồ sau mô tả quyết định nghiệp vụ khi tiếp nhận hoặc gửi lại. Nhánh chưa có dấu nhận diện chỉ được xử lý sau khi tra nguồn có thẩm quyền; một kết quả tra cứu tạm thời không thấy không đủ để đi vào nhánh này.

```mermaid
flowchart TD
    A["Nhận yêu cầu với khóa ổn định"] --> B["Xác thực quyền và tra dấu nhận diện"]
    B --> C{"Kết quả đối chiếu khóa và nội dung?"}
    C -->|"Cùng khóa, khác nội dung"| D["Chặn xung đột, giữ nguyên yêu cầu gốc"]
    C -->|"Đã có, cùng nội dung"| E{"Yêu cầu đã có kết quả cuối?"}
    E -->|"Có"| F["Trả kết quả gốc và trạng thái hiện tại"]
    E -->|"Chưa"| G["Trả đang xử lý hoặc chuyển đối soát"]
    C -->|"Chưa có tại nguồn có thẩm quyền"| H["Tiếp nhận bền vững một yêu cầu"]
    H --> I["Xét học vụ, lịch, tín chỉ và suất theo chính sách"]
    I --> J["Cam kết một kết quả: đăng ký, vào chờ hoặc từ chối"]
    J --> F
    F --> K{"Thiết bị đã nhận kết quả?"}
    K -->|"Chưa"| L["Tra cứu hoặc gửi lại cùng khóa và nội dung"]
    L --> B
    K -->|"Đã nhận"| M["Hiển thị đúng kết quả và liên kết nghiệp vụ"]
```

Sơ đồ không thay cơ chế kiểm soát đồng thời: nhiều lượt cùng khóa vẫn chỉ có một chủ thể xử lý, còn nhiều khóa khác nhau vẫn phải tuân thủ cùng các bất biến suất, lịch và tín chỉ.

### Bước 1: Lưu mã trước khi gửi

Giao diện lưu khóa của ý định hiện tại đủ bền để phục hồi khi tải lại trang. Sinh viên có thể xem mã tra cứu nhưng không phải tự ghi nhớ một chuỗi kỹ thuật.

Khóa nút đăng ký trong lúc chờ chỉ giúp trải nghiệm. Nó không ngăn được hai tab, hai thiết bị hay gói tin gửi lại tự động.

### Bước 2: Tiếp nhận và ghi nhận quyền sở hữu xử lý

Máy chủ xác thực, kiểm tra cấu trúc yêu cầu rồi ghi nhận khóa trong phạm vi quy định. Nếu hai lượt cùng khóa đến đồng thời, chỉ một lượt được quyền tạo kết quả nghiệp vụ. Lượt còn lại đọc cùng trạng thái thay vì cùng đi cấp suất.

Việc thiết bị nhận thông báo “đã tiếp nhận” phải tương ứng với dấu vết có thể phục hồi trên máy chủ, không chỉ với việc một tiến trình đang giữ dữ liệu tạm thời.

### Bước 3: Kiểm tra và cam kết một kết quả

Hệ thống kiểm tra điều kiện học vụ và sức chứa tại thời điểm có thẩm quyền. Khi thành công, việc chiếm suất, tạo đăng ký và gắn kết quả với khóa phải thống nhất theo một giao dịch hoặc cơ chế tương đương có thể phục hồi.

Không được có trạng thái cuối “thành công” nhưng chưa tồn tại đăng ký tương ứng. Cũng không được ghi đăng ký thành công mà mất hoàn toàn khả năng liên kết về yêu cầu, khiến lượt gửi lại thực hiện lần nữa.

### Bước 4: Nếu mất phản hồi, tra cứu hoặc gửi lại đúng ý định

Thiết bị thực hiện một trong hai cách được giao thức hỗ trợ:

- Tra cứu mã yêu cầu để nhận trạng thái và kết quả.
- Gửi lại nguyên nội dung nghiệp vụ với cùng khóa chống lặp.

Thông báo “không tìm thấy” từ một bản sao dữ liệu chậm cập nhật hoặc một tầng tra cứu chưa đầy đủ chưa chứng minh yêu cầu chưa được thực hiện. Hệ thống cần tra nguồn có thẩm quyền hoặc tiếp nhận lại cùng khóa, không hướng dẫn sinh viên tự tạo khóa mới.

### Bước 5: Chỉ mở ý định mới sau khi trạng thái cũ đã rõ

Nếu yêu cầu bị từ chối vì chưa có quyết định công nhận tín chỉ, sau khi quyết định có hiệu lực sinh viên có thể chủ động tạo yêu cầu mới. Gửi lại khóa cũ vẫn trả kết quả từ chối cũ; không âm thầm xét lại dưới dữ kiện mới.

Nếu muốn đổi sang lớp khác khi yêu cầu cũ còn đang xử lý, giao diện phải giải thích rủi ro hai ý định cùng thành công. Cơ sở cần có luồng hủy yêu cầu hoặc đổi lớp được kiểm soát. Mất phản hồi không phải lý do để tự động hủy hay tự động rút lớp.

## 7. Duy trì tính đúng khi điều kiện đào tạo thay đổi

Khóa chống lặp giải quyết việc nhận diện yêu cầu, không miễn kiểm tra điều kiện học vụ.

| Điều kiện | Cách kiểm tra trong bối cảnh ví dụ | Điều không được suy diễn từ việc gửi lại |
|---|---|---|
| Tiên quyết | Dựa vào CNTT-K2025 phiên bản 2 và kết quả/miễn tương đương đã có hiệu lực | Không lấy chương trình của khóa khác để xét |
| Công nhận tín chỉ | Chỉ dùng quyết định được phê duyệt và đang có hiệu lực theo chính sách A | Hồ sơ đang chờ duyệt chưa tự động thỏa điều kiện |
| Phúc khảo | Dùng kết quả có thẩm quyền theo quy định A; đơn phúc khảo chưa phải điểm mới | Không giả định điểm chắc chắn tăng |
| Học lại | Kiểm tra quyền học lại, loại đăng ký và quy định tính kết quả của A | Không xem gửi lại do lỗi mạng là một lần học lại |
| Trùng lịch | So các buổi/ngày thực tế với đăng ký đang có hiệu lực | Lịch từng hợp lệ khi mở màn hình chưa bảo đảm còn hợp lệ lúc cam kết |
| Trần tín chỉ | Cộng theo các lần đăng ký có hiệu lực trong kỳ | Không cộng một ý định nhiều lần vì gửi lại |
| Sức chứa | Kiểm tra và cấp suất có kiểm soát đồng thời | “Còn 1 suất” trên màn hình chưa phải đã giữ suất |
| Hạn đăng ký | Dùng dấu tiếp nhận và quy tắc của A-DKHP phiên bản 3 | Gửi lại không kéo dài hạn hay tạo ưu tiên mới |

Nếu yêu cầu chưa hoàn tất, việc gửi lại chỉ tiếp tục xử lý yêu cầu cũ. Không tạo một bộ điều kiện mới cho mỗi lượt truyền. Với ví dụ này, phiên bản chính sách đã được gắn khi tiếp nhận; bằng chứng động như đăng ký hiện có, điểm có hiệu lực và số suất phải được xác minh lại ở bước quyết định/cam kết theo chính sách đó.

Nếu có quyết định đổi chính sách trong khi yêu cầu đang xử lý, cơ sở phải quy định chuyển tiếp cho yêu cầu đang chờ. Không tự chọn phiên bản mới nhất chỉ vì lượt gửi lại đến sau.

Với yêu cầu đã hoàn tất, trả lại kết quả lịch sử không đồng nghĩa thực hiện lại mọi kiểm tra. Nếu cần hủy đăng ký do quyết định học vụ về sau, đó là một nghiệp vụ khác có căn cứ và lịch sử riêng.

## 8. Tranh suất cuối và đăng ký đồng thời

### 8.1. Hai sinh viên cùng tranh một suất

Giả sử SV042 gửi R01, mất phản hồi rồi gửi lại R01. Đồng thời SV088 gửi S01 vào CSDL201-L02.

Kết quả hợp lệ theo chính sách A:

- Chỉ một sinh viên có đăng ký có hiệu lực nhờ suất còn lại.
- Nếu SV042 được suất, mọi lượt R01 trả cùng mã đăng ký.
- Nếu SV088 được suất, R01 trả hết chỗ hoặc vào danh sách chờ theo lựa chọn và chính sách đã công bố.
- Thứ tự không được xác định bằng số lần bấm, đồng hồ thiết bị hay việc ai nhận phản hồi trước.

Cơ sở phải công bố nguyên tắc phân bổ: chẳng hạn thứ tự giao dịch được chấp nhận tại bước cấp suất, hoặc cơ chế ưu tiên khác. Quy tắc chống lặp không tự xác định ai xứng đáng được suất.

### 8.2. Một sinh viên gửi hai ý định khác nhau

SV042 có 17 tín chỉ và đồng thời đăng ký hai học phần khác nhau, mỗi học phần 3 tín chỉ. Cả hai yêu cầu đều có khóa hợp lệ và không trùng nhau.

Nếu mỗi yêu cầu chỉ đọc tổng 17 rồi tự cam kết, sinh viên có thể thành 23 tín chỉ, vượt trần 20. Vì vậy phải bảo vệ bất biến **tổng tín chỉ của sinh viên trong kỳ**, không chỉ khóa của từng yêu cầu.

Tương tự, hai lớp ban đầu đều không trùng với lịch đã có nhưng lại trùng nhau. Cần kiểm soát trạng thái lịch của sinh viên tại điểm cam kết để không cho cả hai cùng thành công sai quy định.

Đây là hai lớp bảo vệ khác nhau:

- Chống lặp ngăn một ý định sinh tác động nhiều lần.
- Kiểm soát đồng thời bảo vệ suất, tín chỉ và lịch trước nhiều ý định hợp lệ cùng lúc.

## 9. Danh sách chờ không phải một lần đăng ký thành công

Nếu R01 có lựa chọn vào danh sách chờ khi hết suất, kết quả có thể là:

> Đã vào danh sách chờ CSDL201-L02. Bạn chưa được xác nhận vào lớp.

Khi gửi lại R01:

- Không tạo thêm mục chờ.
- Không đẩy sinh viên xuống cuối hàng.
- Không tăng ưu tiên vì số lần gửi.
- Không phát sinh học phí như một đăng ký có hiệu lực trong mô hình A.
- Không cấp suất chỉ vì hiện tại vừa có người rút lớp.

Việc cấp suất từ danh sách chờ là bước riêng theo chính sách A. Trước khi chuyển thành đăng ký có hiệu lực, hệ thống phải kiểm tra lại điều kiện còn áp dụng: lịch hiện tại, tổng tín chỉ, quyền đăng ký và hạn nhận suất nếu có.

Nếu mục chờ đã được cấp suất sau khi R01 hoàn tất, tra cứu R01 cần trả:

- Kết quả gốc: vào danh sách chờ.
- Trạng thái hiện tại: đã được cấp suất.
- Mã đăng ký mới liên quan.

Như vậy giao diện vừa không thay lịch sử yêu cầu, vừa không hiển thị một kết quả chờ đã lỗi thời.

## 10. Lỗi một phần: không để học phí quyết định sai kết quả đăng ký

Đăng ký có thể liên quan đến nhiều phân hệ. Không phải mọi phân hệ đều phải hoàn tất trong cùng một thời điểm, nhưng trạng thái phải rõ.

| Sự cố | Kết luận đúng | Hành động cần có |
|---|---|---|
| Đã cam kết đăng ký nhưng mất phản hồi | Đăng ký đã thành công | Gửi lại cùng khóa trả mã đăng ký cũ |
| Đăng ký chưa cam kết và giao dịch bị hoàn tác | Chưa có đăng ký có hiệu lực | Tiếp tục/hoàn tất xử lý cùng yêu cầu theo giao thức |
| Đã đăng ký, sự kiện sang học phí chưa giao được | Đăng ký thành công; cập nhật học phí đang chờ | Giao lại sự kiện có mã nhận diện, không đăng ký lại |
| Học phí nhận cùng sự kiện hai lần | Chỉ một tác động tính phí cho cùng đăng ký và loại khoản thu | Chống xử lý lặp tại phân hệ học phí |
| Thông báo xác nhận gửi thất bại | Không chứng minh đăng ký thất bại | Cho tra cứu; gửi lại thông báo có kiểm soát |
| Không rõ có đăng ký do tiến trình dừng giữa chừng | Kết quả chưa xác định | Phục hồi/đối soát bằng khóa và dữ liệu đã cam kết |

Một cách triển khai là lưu đăng ký và bản ghi sự kiện cần giao trong cùng giao dịch, rồi chuyển sự kiện sang học phí sau. Tuy nhiên yêu cầu nghiệp vụ không phụ thuộc tên kỹ thuật: phải có bằng chứng bền vững để giao lại và để bên nhận bỏ qua bản sao.

Nếu cơ sở khác bắt buộc thanh toán trước khi giữ suất, phải mô hình hóa riêng giữ chỗ, thời hạn giữ và thanh toán. Không lấy quy tắc của A để suy ra “cứ ghi nợ là đã được vào lớp”, cũng không coi một thông báo thanh toán thành công là bằng chứng đủ về đăng ký.

Khi xử lý sự cố, không tự tạo khoản thu mới, tự hoàn tiền hoặc tự rút lớp để “làm sạch” yêu cầu chưa rõ. Các hành động đó cần nghiệp vụ và quyền thực hiện riêng.

## 11. Hợp đồng dữ liệu minh họa

Đây là ví dụ trao đổi dữ liệu, không phải yêu cầu phải dùng một công nghệ cụ thể.

### 11.1. Yêu cầu đầu và mọi lượt gửi lại của nó

```json
{
  "idempotencyKey": "REG-SV042-8F31",
  "action": "REGISTER_SECTION",
  "termId": "HK1-2027",
  "registrationPeriodId": "DK-HK1-2027-D1",
  "sectionId": "CSDL201-L02",
  "joinWaitlistIfFull": true
}
```

Cơ sở đào tạo và sinh viên được xác định từ phạm vi thao tác đã được máy chủ kiểm tra. Không tự tin cậy quyền thao tác chỉ vì nội dung có một mã sinh viên.

### 11.2. Phản hồi khi đã ghi nhận nhưng chưa có kết quả cuối

```json
{
  "requestId": "R01",
  "processingStatus": "PROCESSING",
  "outcome": null,
  "lookupReference": "R01",
  "retryAfterSeconds": 3
}
```

Số 3 chỉ là hướng dẫn kỹ thuật trong ví dụ, không phải cam kết rằng xử lý chắc chắn xong sau 3 giây.

### 11.3. Phản hồi khi đã hoàn tất

```json
{
  "requestId": "R01",
  "processingStatus": "COMPLETED",
  "originalOutcome": "ENROLLED",
  "registrationId": "DK1042",
  "currentRegistrationStatus": "ACTIVE",
  "curriculumVersion": "CNTT-K2025-v2",
  "policyVersion": "A-DKHP-v3"
}
```

Nếu DK1042 đã rút sau đó, trường trạng thái hiện tại phải phản ánh việc đã rút; kết quả gốc vẫn là `ENROLLED`. Gửi lại R01 không đổi trạng thái DK1042 về `ACTIVE`.

### 11.4. Xung đột cần chặn

Nếu cùng `REG-SV042-8F31` nhưng `sectionId` đổi thành L03, hệ thống trả lỗi dạng `IDEMPOTENCY_PAYLOAD_CONFLICT`. Thông báo nên nói rõ yêu cầu cũ đang gắn với L02 và hướng dẫn kiểm tra kết quả trước khi đổi lớp. Không dùng nội dung mới để ghi đè R01.

Một mã lỗi mạng hoặc lỗi máy chủ đơn lẻ không đủ kết luận có thể tạo khóa mới. Giao thức phải công bố cách tra cứu và gửi lại an toàn cho những lỗi có kết quả chưa xác định.

## Sản phẩm mẫu: hồ sơ nghiệm thu gửi lại R01

### Dữ kiện và diễn tiến đầu-cuối

Dùng đúng Cơ sở A, SV042 khóa K2025, CNTT-K2025 phiên bản 2 và A-DKHP phiên bản 3 ở mục 3. Bổ sung dữ kiện riêng cho ca này: SV042 đang có 17 tín chỉ có hiệu lực, CTDL101 đạt 6,0, CSDL201-L02 không trùng lịch và còn đúng một suất. R01 dùng khóa `REG-SV042-8F31`, chọn vào danh sách chờ nếu hết chỗ, được tiếp nhận bền vững trước hạn. Học phí trong ca này ghi nhận sau đăng ký, không phải điều kiện giữ suất.

| Bước | Sự kiện quan sát được | Kết quả phải lưu hoặc hiển thị |
|---|---|---|
| 1 | SV042 gửi R01 đăng ký CSDL201-L02 trong HK1-2027 | Liên kết khóa với một nội dung và một mã yêu cầu R01 trong phạm vi Cơ sở A/SV042/hành động đăng ký |
| 2 | Hệ thống xét tiên quyết, 17 + 3 = 20 tín chỉ và lịch tại điểm cam kết | Lưu bằng chứng áp dụng CNTT-K2025-v2 và A-DKHP-v3; chỉ một lượt được quyền cấp suất |
| 3 | R01 chiếm suất cuối và tạo DK1042 có hiệu lực | R01 hoàn tất với kết quả gốc ENROLLED; DK1042, suất và liên kết kết quả thống nhất; có dấu vết cập nhật học phí cần giao |
| 4 | Phản hồi bị mất; sinh viên gửi lại R01 hai lần | Không có DK thứ hai, không thêm suất; cả hai lượt liên kết DK1042 và kết quả gốc |
| 5 | Sự kiện cập nhật học phí được giao hai lần do sự cố truyền | Phân hệ học phí chỉ ghi nhận một tác động cho DK1042 và cùng loại khoản thu; không coi bản sao là nghĩa vụ mới |
| 6 | SV042 mở trang tra cứu | Hiển thị R01 đã thành công, DK1042 hiện có hiệu lực, tổng tín chỉ 20; không hiển thị đang chờ |

### Bộ tiêu chí chấp nhận bàn giao

Đây là sản phẩm nghiệm thu hoàn chỉnh của ca, không chỉ là thông báo giao diện. Số lần giao sự kiện không được dùng thay bằng chứng về tác động học phí đã ghi nhận.

| Mã | Given: dữ kiện đã có | When: thao tác hoặc sự cố | Then: kết quả cần kiểm chứng |
|---|---|---|---|
| AC01 | R01 đã cam kết DK1042, phản hồi bị mất | Gửi lại cùng khóa và nội dung hai lần | Một đăng ký DK1042 có hiệu lực; một suất bị chiếm; tổng tín chỉ là 20; các lượt trả cùng kết quả gốc |
| AC02 | R01 hoàn tất và học phí đã nhận sự kiện tương ứng DK1042 | Cùng sự kiện được giao lại | Chỉ một tác động học phí cho cùng đăng ký và loại khoản thu; R01 không bị chạy lại |
| AC03 | R01 đã gắn với CSDL201-L02 | Gửi lại cùng khóa nhưng đổi lớp sang L03 | Trả xung đột nội dung; giữ nguyên R01 và DK1042, không chiếm suất L03 |
| AC04 | R01 đã thành công, sau đó R02 rút DK1042 hợp lệ | Một lượt R01 đến muộn | Kết quả gốc vẫn ENROLLED nhưng DK1042 hiện đã rút; không tái cấp suất hoặc khôi phục học phí chỉ vì gửi lại |
| AC05 | Trong một nhánh độc lập, SV088 đã chiếm suất cuối trước điểm cam kết của R01; SV042 vẫn đủ điều kiện học vụ | R01 được xét với lựa chọn vào chờ | Tạo đúng một mục chờ của SV042, không tạo DK1042; gửi lại không tạo thêm mục chờ, không đẩy thứ tự và không tính học phí như đăng ký có hiệu lực |

**Ba điểm phân tích thiết kế:**

1. **Tách mã yêu cầu khỏi mã lần đăng ký:** R01 xác định ý định, còn DK1042 là kết quả nghiệp vụ. Nhờ đó hai lượt truyền thêm vẫn trỏ về cùng một lần đăng ký, không làm tăng số tín chỉ hay số suất.
2. **Giữ lịch sử nhưng tra trạng thái hiện tại:** AC04 không sửa kết quả gốc để giả vờ R01 chưa từng thành công. Việc hiển thị trạng thái đã rút giúp sinh viên không nhầm thông báo lịch sử thành quyền đang ở trong lớp.
3. **Tách chống lặp khỏi kiểm tra học vụ và phân bổ suất:** Dấu nhận diện không miễn tiên quyết, trần tín chỉ hoặc quyền ưu tiên. AC05 được xét tại điểm cấp suất, theo chính sách A, không theo số lần gửi hay thời gian trình duyệt báo chờ.

AC03 là ngoại lệ thay đổi nội dung phải chặn; AC04 và AC05 là các nhánh nghiệm thu độc lập, không cộng dồn vào dòng diễn tiến chính. Hồ sơ đối soát cần mã yêu cầu, đăng ký/mục chờ, chính sách, bằng chứng học vụ và tác động liên quan, không chứa mật khẩu hoặc token đăng nhập.

## 12. Giao diện và cách gửi lại có kiểm soát

### 12.1. Thông báo nên dùng

| Tình huống | Thông báo minh họa |
|---|---|
| Quá thời gian chờ ở thiết bị | “Chưa nhận được kết quả. Đừng đăng ký lại bằng yêu cầu mới. Hệ thống đang kiểm tra mã R01.” |
| Đã tiếp nhận | “Yêu cầu R01 đang được xử lý. Chưa xác nhận có suất.” |
| Đã thành công | “Đã đăng ký CSDL201-L02. Mã đăng ký DK1042.” |
| Vào chờ | “Đã vào danh sách chờ. Bạn chưa được xác nhận vào lớp.” |
| Chưa có kết luận sau sự cố | “Kết quả R01 đang được đối soát. Bạn có thể xem lại bằng mã này.” |
| Cùng khóa khác lớp | “Yêu cầu này đang gắn với L02. Hãy kiểm tra kết quả trước khi chọn thao tác đổi lớp.” |

Không dùng “Đăng ký thất bại, hãy thử lớp khác” chỉ vì hết thời gian chờ. Không hiển thị “Thành công” cho mọi phản hồi đã tiếp nhận.

### 12.2. Chính sách tự động gửi lại

Thiết bị có thể gửi lại với khoảng chờ tăng dần, có độ lệch ngẫu nhiên để tránh nhiều sinh viên gửi lại đồng thời. Cần:

- Giữ nguyên khóa và nội dung nghiệp vụ.
- Tôn trọng hướng dẫn thời gian chờ của máy chủ.
- Giới hạn số lượt tự động trong một phiên.
- Sau giới hạn, tiếp tục cho tra cứu thay vì kết luận thất bại.
- Không tự động gửi lại lỗi nghiệp vụ đã có kết quả cuối như không đạt tiên quyết.
- Không duy trì thao tác vô hạn sau khi người dùng chuyển ngữ cảnh hoặc kết thúc phiên.

Hết phiên đăng nhập không làm mất đăng ký đã cam kết. Khi đăng nhập lại, sinh viên phải được xem kết quả trong phạm vi quyền hiện tại. Việc phục hồi khóa trên một thiết bị không thay thế kiểm soát trùng nghiệp vụ khi người học dùng thiết bị khác với khóa khác.

## 13. Các bất biến để nghiệm thu

Một đặc tả xử lý gửi lại cần kiểm chứng ít nhất các bất biến sau:

1. Mỗi khóa trong phạm vi xác định chỉ có một nội dung nghiệp vụ và một kết quả gốc cuối cùng.
2. Nhiều lượt cùng khóa không tạo thêm đăng ký, mục chờ hoặc khoản học phí tương ứng.
3. Số đăng ký chiếm suất không vượt sức chứa theo cấu hình và ngoại lệ đã được phê duyệt của lớp.
4. Tập đăng ký có hiệu lực của sinh viên không vi phạm trần tín chỉ và trùng lịch của chính sách áp dụng.
5. Điều kiện tiên quyết dùng đúng chương trình của khóa và dữ kiện học vụ có hiệu lực.
6. Kết quả đã hoàn tất không được thực hiện lại chỉ vì chính sách, điểm hoặc số suất thay đổi.
7. Rút lớp, đổi lớp, rời danh sách chờ và đăng ký lại là các ý định có kiểm soát riêng.
8. Mọi trạng thái chưa rõ đều có mã truy vết và đường phục hồi; không tự đổi thành thất bại vì im lặng.
9. Phản hồi lịch sử không che khuất trạng thái hiện tại đã thay đổi của đăng ký.
10. Việc tiếp nhận lại không mở rộng hạn đăng ký hoặc tạo ưu tiên ngoài chính sách.

### Ma trận tình huống nghiệm thu

| Ca | Dữ kiện và thao tác | Kết quả phải kiểm tra |
|---|---|---|
| T01 | R01 đã cam kết, phản hồi bị mất, gửi lại 5 lần | Một DK1042; một suất bị chiếm; mọi lượt trả cùng liên kết kết quả |
| T02 | Hai lượt R01 đến đồng thời khi chưa có bản ghi khóa | Một lượt sở hữu xử lý; không cùng cấp hai suất |
| T03 | R01 và S01 tranh suất cuối | Chỉ một người được suất; người còn lại nhận kết quả đúng chính sách |
| T04 | Cùng khóa R01 nhưng đổi L02 sang L03 | Xung đột nội dung; không sửa yêu cầu cũ |
| T05 | Hai tab tạo hai khóa khác nhau cho cùng học phần/kỳ | Không tạo hai đăng ký có hiệu lực trái chính sách A |
| T06 | SV042 có 17 tín chỉ, hai yêu cầu 3 tín chỉ đồng thời | Tổng cuối không vượt 20; yêu cầu không được chấp nhận có lý do rõ |
| T07 | Hai yêu cầu khác học phần nhưng hai lớp trùng buổi học | Không cùng thành công trái chính sách trùng lịch |
| T08 | R01 đã vào chờ, gửi lại sau khi vị trí chờ thay đổi | Một mục chờ; giữ lịch sử gốc và trả tình trạng hiện tại |
| T09 | R01 vào chờ rồi được cấp suất; lượt gửi lại đến sau | Liên kết được đăng ký đã cấp, không tạo thêm mục chờ |
| T10 | R01 thành công, R02 rút lớp, R01 đến muộn | Đăng ký vẫn đã rút; không tái chiếm suất |
| T11 | Điểm chưa đạt đang phúc khảo; R01 bị từ chối; sau đó điểm được sửa | Gửi lại R01 trả từ chối cũ; yêu cầu mới được xét bằng điểm có hiệu lực |
| T12 | Quyết định công nhận tín chỉ vừa có hiệu lực nhưng bản sao dữ liệu chưa cập nhật | Dùng nguồn có thẩm quyền theo chính sách; không đoán từ bản sao cũ |
| T13 | Đăng ký thành công, sự kiện học phí giao hai lần | Một tác động học phí tương ứng; đăng ký không bị lặp |
| T14 | Tra cứu tạm thời báo không tìm thấy trong lúc yêu cầu đang được xử lý | Không khuyên tạo ý định mới; tiếp tục đúng khóa và nguồn tra cứu phù hợp |
| T15 | Gửi lại sau giờ đóng đợt, yêu cầu gốc đã tiếp nhận bền vững trước hạn | Xử lý theo mốc hạn và quy tắc chuyển tiếp đã công bố, không lấy giờ gửi lại làm giờ mới |
| T16 | Sinh viên tự nhận đã bấm trước hạn nhưng máy chủ chỉ nhận sau hạn | Không suy ra đúng hạn từ đồng hồ thiết bị; xử lý khiếu nại theo bằng chứng của A |
| T17 | Gửi lại khóa ngoài thời gian lưu trực tuyến | Đối soát lịch sử; không âm thầm cấp suất lần nữa |
| T18 | Tiến trình dừng giữa lúc cấp suất và ghi kết quả | Phục hồi về trạng thái nhất quán; không có suất mồ côi hoặc kết quả thành công thiếu đăng ký |

## 14. Truy vết và đối soát phục vụ đào tạo

Khi sinh viên phản ánh “em đã bấm nhưng không biết có vào lớp không”, cán bộ cần tra được:

- Mã yêu cầu và các lượt truyền thuộc cùng ý định.
- Cơ sở, sinh viên, kỳ học, lớp học phần và chương trình áp dụng.
- Phiên bản chính sách, thời điểm tiếp nhận có thẩm quyền và thời điểm cam kết.
- Bằng chứng xét tiên quyết, công nhận tín chỉ và tổng tín chỉ tại thời điểm quyết định.
- Kết quả cấp suất hoặc mục chờ, cùng lịch sử thay đổi về sau.
- Liên kết đến tác động học phí, không phải bản sao dữ liệu thanh toán nhạy cảm không cần thiết.

Chỉ ghi dữ liệu cần cho kiểm tra và phân quyền truy cập nhật ký. Không ghi mật khẩu, token đăng nhập hoặc toàn bộ thông tin tài chính vào nhật ký gửi lại.

Một số tín hiệu vận hành đáng theo dõi:

| Tín hiệu | Ý nghĩa |
|---|---|
| Nhiều lượt truyền nhưng số kết quả nghiệp vụ ổn định | Cơ chế chống lặp có thể đang bảo vệ tốt trong lúc mạng chậm |
| Tăng yêu cầu cùng khóa khác nội dung | Có thể lỗi giao diện tái sử dụng khóa hoặc người dùng đổi lựa chọn chưa đúng luồng |
| Nhiều yêu cầu xử lý quá hạn | Cần phục hồi/đối soát trước chốt lớp |
| Chênh số suất với số đăng ký có hiệu lực | Cảnh báo bất nhất cấp suất |
| Học phí lặp cho cùng đăng ký và loại khoản thu | Cảnh báo bên nhận sự kiện chưa chống lặp đúng |
| Tăng tra cứu không thấy ngay sau tiếp nhận | Cần kiểm tra độ đầy đủ và độ trễ của nguồn tra cứu |

Mục tiêu của đối soát là khôi phục sự thật đã xảy ra, không tùy ý cấp thêm suất để giải quyết một màn hình báo lỗi. Nếu cần ngoại lệ, phải có người có thẩm quyền, căn cứ chính sách và dấu vết quyết định.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hết thời gian chờ là báo thất bại và tự tạo khóa mới | Nhầm trạng thái thiết bị với kết quả máy chủ; R01 có thể đã chiếm suất nên yêu cầu mới tạo ý định cạnh tranh không cần thiết | Sai: lỗi mạng → đăng ký mới. Đúng: giữ khóa R01, tra nguồn có thẩm quyền hoặc gửi lại cùng nội dung; chưa rõ thì chuyển đối soát |
| Dùng lại một khóa cho L02 rồi ghi đè sang L03 | Khóa bị gắn với phiên giao diện thay vì một ý định; lịch sử không còn cho biết lớp nào đã được yêu cầu | Đối chiếu nội dung nghiệp vụ đã chuẩn hóa; cùng khóa khác lớp phải báo xung đột, làm rõ R01 rồi dùng luồng đổi lớp riêng |
| Chỉ khóa nút bấm hoặc chỉ kiểm tra trùng khóa | Hai tab có thể tạo hai khóa; hai học phần khác nhau có thể cùng vượt trần 20 tín chỉ hoặc trùng lịch | Giữ chống lặp theo yêu cầu, đồng thời nghiệm thu bất biến một học phần/kỳ của A, tổng tín chỉ và lịch tại điểm cam kết |
| Gửi lại yêu cầu bị từ chối sau khi điểm phúc khảo hoặc quyết định công nhận thay đổi rồi tự chuyển sang thành công | Nhầm gửi lại với xét lại nghiệp vụ; làm mất căn cứ giải thích kết quả cũ | Giữ kết quả từ chối của khóa cũ; ý định mới dùng khóa mới và xét bằng kết quả có thẩm quyền, chương trình của khóa, cơ sở và chính sách phù hợp |
| R20 từng vào chờ nên mọi lần tra cứu đều ghi đang chờ | Chỉ đọc kết quả gốc, bỏ qua việc W20 đã được cấp suất; sinh viên không biết mình đang có đăng ký thật | Trả cả kết quả gốc WAITLISTED, trạng thái hiện tại đã được cấp suất và liên kết DK2020; không tạo lại mục chờ |
| Gửi lại R01 sau khi đã rút làm DK1042 có hiệu lực trở lại | Phát lại hành động thay vì đọc kết quả; lấy lại suất ngoài luồng đăng ký lại được phép | Không tái thực hiện kết quả đã cam kết; hiển thị kết quả gốc kèm trạng thái đã rút, đăng ký lại phải là ý định được kiểm tra riêng |
| Mỗi lần gửi lại hoặc giao lại sự kiện đều sinh một khoản học phí | Lấy lượt truyền làm đơn vị ghi nhận nghĩa vụ; sinh viên bị tính lặp dù chỉ có một lần đăng ký | Liên kết tác động với mã đăng ký, loại khoản thu và mã sự kiện theo quy tắc của phân hệ học phí; giao bản sao không tạo nghĩa vụ mới, điều chỉnh sau rút theo nghiệp vụ riêng |

## Bài thực hành

Dùng đúng bối cảnh Cơ sở A ở mục 3. Xét các ca **độc lập**, không cộng dồn dữ kiện giữa các ca.

### Bài 1 (Ca A): mất phản hồi sau thành công

SV042 đang có 17 tín chỉ, đã đạt CTDL101 với 6,0 và không trùng lịch. R01 đăng ký CSDL201-L02, chiếm suất cuối và cam kết thành DK1042. Phản hồi không đến được trình duyệt. Sinh viên gửi lại cùng khóa hai lần.

1. Có bao nhiêu đăng ký có hiệu lực mới, bao nhiêu tín chỉ cuối và bao nhiêu suất bị chiếm?
2. Hai lượt gửi lại phải trả gì?
3. Có được tạo thêm một dòng học phí vì có ba lượt gửi không?

**Đầu ra:** Một bảng kết quả gồm số đăng ký mới, tổng tín chỉ, số suất bị chiếm, phản hồi gửi lại và số tác động học phí cho cùng đăng ký/loại khoản thu; giải thích cách suy ra từng giá trị.

### Bài 2 (Ca B): từ chối rồi có quyết định công nhận tín chỉ

SV042 đang có 14 tín chỉ và chưa đạt CTDL101. R10 bị từ chối do chưa đủ tiên quyết. Ngày sau, quyết định công nhận tương đương CTDL101 có hiệu lực; L02 vẫn còn một suất và đợt đăng ký vẫn mở.

1. Gửi lại R10 có được xét lại để tự thành công không?
2. Nếu sinh viên muốn đăng ký sau quyết định mới, cần thao tác nào?
3. Cần giữ bằng chứng nào để giải thích hai kết quả khác nhau?

**Đầu ra:** Hai dòng quyết định cho gửi lại R10 và ý định mới, kèm danh sách bằng chứng phải lưu. Chỉ kết luận ý định mới đủ điều kiện được xét; không giả định suất đã được giữ từ lần từ chối.

### Bài 3 (Ca C): đã vào chờ rồi được cấp suất

R20 hoàn tất với kết quả vào danh sách chờ W20. Sau đó có một suất trống; quy trình cấp suất đã kiểm tra lại điều kiện và chuyển W20 thành đăng ký DK2020. Một lượt gửi lại R20 đến sau.

1. Kết quả gốc và trạng thái hiện tại là gì?
2. Có tạo lại W20 hoặc cấp thêm suất không?
3. Màn hình chỉ ghi “đang chờ” có đúng không?

**Đầu ra:** Mẫu nội dung tra cứu gồm mã yêu cầu, kết quả gốc, tình trạng hiện tại, đăng ký liên quan và câu thông báo cho sinh viên; nêu các tác động bị cấm khi gửi lại.

### Bài 4 (Ca D): đổi ý khi kết quả chưa rõ

R30 đăng ký L02 đang xử lý. Sinh viên muốn chuyển sang L03 và dùng lại khóa của R30 nhưng thay mã lớp.

1. Hệ thống có được sửa nội dung R30 không?
2. Trước khi thực hiện ý định đổi lớp, cần làm rõ điều gì?
3. Vì sao một yêu cầu mới với khóa mới chưa đủ để bảo đảm không học trùng?

**Đầu ra:** Bảng thiết kế xử lý đổi lớp theo ba khả năng của R30: đã thành công, còn đang xử lý, chưa đủ bằng chứng kết luận. Mỗi dòng nêu hành động được phép và thông báo; thêm hai tiêu chí nghiệm thu bảo vệ suất và không có hai đăng ký có hiệu lực cùng học phần/kỳ trái chính sách A.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1 (Ca A):** Một đăng ký mới DK1042, tổng cuối 20 tín chỉ và một suất bị chiếm vì 17 + 3 = 20, không phải 17 + 3 × 3. Hai lượt gửi lại trỏ về cùng kết quả ENROLLED và mã DK1042; trạng thái hiện tại là có hiệu lực nếu chưa có nghiệp vụ thay đổi tiếp theo. Trong mô hình ghi nhận học phí của A, chỉ một tác động tương ứng DK1042 và cùng loại khoản thu, không nhân theo ba lượt truyền. Đây là một ý định đã cam kết, không phải ba lần đăng ký.

**Bài 2 (Ca B):**

| Thao tác | Kết quả và lý do |
|---|---|
| Gửi lại R10 | Giữ từ chối gốc vì gửi lại chỉ khôi phục kết quả, không thay thời điểm và căn cứ quyết định |
| Tạo ý định mới với khóa mới sau quyết định công nhận | Được kiểm tra lại; nếu lịch hợp lệ, quyền đăng ký còn hiệu lực và vẫn lấy được suất thì tổng tín chỉ là 14 + 3 = 17. Chưa cam kết thì chưa bảo đảm có suất |

Lưu chương trình CNTT-K2025 phiên bản 2, cơ sở và phiên bản chính sách cho từng quyết định, bằng chứng chưa đủ tiên quyết lúc xét R10 và quyết định công nhận tương đương đã có hiệu lực lúc xét yêu cầu mới. Không sửa ngược lịch sử R10, vì hai kết quả được tạo dưới hai tập bằng chứng khác nhau.

**Bài 3 (Ca C):** Mẫu tra cứu: `requestId=R20; originalOutcome=WAITLISTED; waitlistId=W20; currentWaitlistStatus=ALLOCATED; registrationId=DK2020`. Các mã trạng thái này là minh họa, cần thống nhất trong đặc tả của A. Thông báo: “Yêu cầu R20 trước đây vào danh sách chờ W20; hiện đã được cấp suất theo đăng ký DK2020.” Không tạo lại W20, không đổi thứ tự, không cấp thêm suất hay thêm tác động học phí từ việc gửi lại. Chỉ hiển thị “đang chờ” là lỗi thời vì vòng đời danh sách chờ đã tiến sang bước cấp suất; nếu DK2020 thay đổi về sau thì phải bổ sung trạng thái hiện tại của đăng ký đó.

**Bài 4 (Ca D):** Trước hết phải báo xung đột nội dung, không sửa R30 từ L02 sang L03.

| Trạng thái xác minh của R30 | Hành động được phép | Thông báo gợi ý |
|---|---|---|
| Đã thành công vào L02 | Hiển thị đăng ký đã có; dùng luồng đổi lớp hoặc rút và đăng ký theo chính sách A, không phát lại R30 | “Bạn đã có đăng ký L02. Hãy dùng thao tác đổi lớp được cho phép để chọn L03.” |
| Còn đang xử lý | Giữ R30; tiếp tục tra cứu, hoặc yêu cầu hủy qua luồng có kiểm soát nếu A hỗ trợ; chưa coi hủy thành công khi chưa có xác nhận | “R30 còn đang xử lý. Chưa xác nhận đổi sang L03.” |
| Chưa đủ bằng chứng kết luận | Chuyển đối soát bằng R30, không khuyên tạo khóa thay thế để né trạng thái chưa rõ | “Kết quả R30 đang được kiểm tra; chưa xác nhận bạn có suất ở L02 hoặc L03.” |

Hai tiêu chí nghiệm thu: (1) gửi lại R30 với L03 bị chặn và không làm tăng/giảm suất của lớp nào; (2) dù hai ý định có khóa khác nhau, sau luồng đổi lớp không có hai đăng ký có hiệu lực cùng học phần/kỳ trái chính sách A, đồng thời không vượt trần tín chỉ hay trùng lịch. Hai khóa chỉ tách ý định, không tự bảo vệ các bất biến đó. Nếu luồng đổi lớp không bảo đảm giữ suất L02 khi L03 hết chỗ, phải nêu rủi ro trước khi sinh viên xác nhận rút.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao thông báo hết thời gian chờ trên trình duyệt không đủ chứng minh sinh viên chưa có suất?
2. Khóa chống lặp khác mã lần đăng ký và mã lần thi ở điểm nào?
3. Tại sao xác nhận “đã tiếp nhận trước hạn” vẫn chưa phải xác nhận được vào lớp?
4. Khi yêu cầu đã hoàn tất nhưng chương trình hoặc chính sách thay đổi, có nên xét lại theo phiên bản mới nhất khi gửi lại không?
5. Nếu hai yêu cầu khác khóa, khác học phần nhưng trùng lịch được gửi đồng thời, vì sao chống lặp chưa đủ bảo đảm kết quả đúng?
6. Sinh viên nộp đơn phúc khảo để thỏa tiên quyết: hệ thống có thể coi đơn đã nộp là điểm đạt chưa, và khi nào dùng được kết quả mới?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hệ thống có thể đã cam kết đăng ký nhưng phản hồi bị mất. Cần tra cứu hoặc gửi lại cùng khóa để tìm sự thật đã ghi nhận, thay vì suy từ màn hình sang kết quả học vụ.
2. Khóa chống lặp nhận diện một ý định qua nhiều lượt truyền; mã lần đăng ký nhận diện bản ghi đăng ký phát sinh khi nghiệp vụ thành công; mã lần thi nhận diện một lần đánh giá riêng. Một yêu cầu bị từ chối có thể không tạo đăng ký có hiệu lực và gửi lại không sinh lần thi.
3. Trong giả định A, dấu tiếp nhận bền vững quyết định đúng hạn, còn cấp suất phụ thuộc kiểm tra học vụ, sức chứa và phân bổ ở bước quyết định. Một yêu cầu đúng hạn vẫn có thể bị từ chối hoặc vào chờ.
4. Không. Kết quả hoàn tất giữ nguyên căn cứ lịch sử, gửi lại chỉ trả kết quả đó cùng trạng thái hiện tại. Xét mới hoặc hủy do quyết định học vụ là nghiệp vụ riêng; yêu cầu chưa hoàn tất thì tuân thủ quy tắc chuyển tiếp đã công bố, không tự lấy phiên bản mới nhất.
5. Chống lặp chỉ ngăn cùng một ý định chạy nhiều lần. Hai ý định khác nhau vẫn có thể cùng đọc lịch chưa có lớp kia; phải bảo vệ bất biến lịch của sinh viên tại điểm cam kết để không cho hai lớp trùng lịch cùng thành công trái chính sách.
6. Chưa. Đơn phúc khảo không phải kết quả điểm đã được điều chỉnh có thẩm quyền. Chỉ dùng kết quả mới khi đã có hiệu lực theo chính sách của A; yêu cầu cũ đã bị từ chối giữ kết quả cũ, còn ý định mới được xét với bằng chứng hiệu lực phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Tách được học phần, lớp học phần, kỳ học, lần đăng ký, lượt truyền và lần thi trong dữ liệu và thông báo.
- [ ] Khóa gắn đúng cơ sở, người được thao tác và loại hành động; mỗi lượt tra cứu/gửi lại đều được kiểm tra quyền.
- [ ] Cùng khóa cùng nội dung luôn trỏ về cùng yêu cầu; kiểm thử hai lượt đến đồng thời không tạo hai đăng ký hoặc mục chờ.
- [ ] Cùng khóa khác lớp hoặc khác lựa chọn danh sách chờ bị chặn, không ghi đè nội dung hay kết quả gốc.
- [ ] Ca tranh suất cuối chỉ có số đăng ký chiếm suất phù hợp sức chứa; số lần gửi không tạo ưu tiên.
- [ ] Hai ý định khác khóa vẫn không vi phạm trần tín chỉ, trùng lịch và quy tắc một học phần/kỳ của A tại điểm cam kết.
- [ ] Tiên quyết, học lại, công nhận tín chỉ và điểm sau phúc khảo dùng đúng chương trình theo khóa, cơ sở, phiên bản chính sách và thời điểm hiệu lực.
- [ ] Yêu cầu đã hoàn tất không bị xét lại hoặc phục hồi đăng ký đã rút; tra cứu thể hiện cả kết quả gốc và trạng thái hiện tại.
- [ ] Mất phản hồi, tra cứu tạm thời không thấy và khóa hết thời gian lưu đều có đường phục hồi/đối soát, không tự sinh ý định thay thế.
- [ ] Dấu tiếp nhận đúng hạn có bằng chứng máy chủ; gửi lại không kéo dài hạn và yêu cầu chưa rõ có trách nhiệm xử lý trước chốt lớp.
- [ ] Giao lại sự kiện học phí không tạo tác động lặp; danh sách chờ trong mô hình A không bị tính như đăng ký có hiệu lực.
- [ ] Nhật ký đủ mã liên kết và bằng chứng quyết định nhưng không ghi mật khẩu, token hay dữ liệu tài chính nhạy cảm không cần thiết.

## Tóm tắt

- Mất phản hồi là trạng thái chưa biết từ phía người dùng, không phải bằng chứng đăng ký thất bại.
- Gửi lại cùng ý định phải giữ cùng khóa và nội dung, dùng lại kết quả hoặc trạng thái đã ghi nhận.
- Chống lặp không thay thế kiểm soát tranh suất cuối, trùng lịch, tổng tín chỉ và đăng ký trùng.
- Phải xét đúng chương trình của khóa, cơ sở đào tạo và phiên bản chính sách; công nhận tín chỉ, học lại và phúc khảo có thời điểm hiệu lực riêng.
- Danh sách chờ, đăng ký có hiệu lực, lần học lại và lần thi là các đối tượng khác nhau.
- Đăng ký lại, rút lớp và đổi lớp là ý định mới có kiểm soát, không phải hệ quả tự động của việc gửi lại.
- Kết quả gốc cần được giữ để truy vết, đồng thời trạng thái hiện tại phải đủ rõ để sinh viên biết mình có thực sự ở trong lớp hay không.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu quy định về kế hoạch học tập, đăng ký học tập, học lại, công nhận kết quả học tập và chuyển đổi tín chỉ; đối chiếu thêm quy chế đào tạo của cơ sở và phiên bản áp dụng cho khóa. Văn bản không quy định khóa chống lặp; các con số và chính sách của A trong bài chỉ là giả định. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **IETF, RFC 9110: HTTP Semantics, mục 9.2.2 “Idempotent Methods”**. Tra cứu ý nghĩa tính lũy đẳng và điều kiện gửi lại khi lỗi kết nối; không suy rằng thao tác đăng ký dùng POST tự nhiên an toàn khi gửi lại, cũng không coi chuẩn HTTP là quy chế phân bổ suất. Nguồn chính thức: [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html).
3. **1EdTech, Edu-API**. Tra cứu mô hình trao đổi dữ liệu giáo dục đại học về học phần/lớp mở, kỳ học và đăng ký để tách đối tượng học vụ khỏi lượt truyền thông điệp. Chuẩn trao đổi không thay quy định tiên quyết, danh sách chờ hay trần tín chỉ của từng cơ sở. Tra cứu tên chuẩn tại [1EdTech Consortium](https://www.1edtech.org/).
