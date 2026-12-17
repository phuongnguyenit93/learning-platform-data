# Tối ưu onboarding theo nhu cầu và mức độ sẵn sàng của người dùng

> **Trọng tâm bài học:** Thiết kế onboarding theo công việc người dùng cần hoàn thành và điều kiện họ có ở hiện tại, thay vì ép mọi người qua cùng một tour. **Nguyên tắc cốt lõi:** Chỉ phân nhánh khi giúp người dùng tiến tới giá trị thật; luôn cho phép đổi đường đi và kiểm chứng cải tiến bằng kích hoạt, giữ chân cùng chỉ số bảo vệ, không chỉ bằng tỷ lệ hoàn tất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt nhu cầu với mức độ sẵn sàng, thay vì dùng chung một luồng cho mọi tài khoản mới.
- Chọn tín hiệu phân nhánh vừa đủ, có cơ chế sửa lựa chọn khi nhận định ban đầu sai.
- Thiết kế đường đi tới giá trị đầu tiên, trì hoãn yêu cầu chưa cần thiết và hỗ trợ đúng thời điểm.
- Xây dựng định nghĩa kích hoạt, hệ thống sự kiện và phép đo theo nhóm người dùng.
- Đề xuất thử nghiệm và quyết định triển khai dựa trên giá trị, giữ chân cùng các chỉ số bảo vệ.

## 1. Bối cảnh và vai trò của onboarding trong tăng trưởng

Onboarding là quá trình giúp người dùng mới hiểu sản phẩm có liên quan gì tới vấn đề của họ, thực hiện công việc đầu tiên và nhận được giá trị đủ rõ để có lý do quay lại. Quá trình này có thể bắt đầu trước khi tạo tài khoản và tiếp tục qua nhiều lần sử dụng. Nó không chỉ là chuỗi màn hình giới thiệu khi mở ứng dụng lần đầu.

Trong quản lý sản phẩm, tối ưu onboarding nối ba việc với nhau: xác định đúng vấn đề người dùng, kiểm chứng giả thuyết về cách tạo giá trị và dùng số liệu để điều chỉnh trải nghiệm. Một quy trình có tỷ lệ hoàn tất cao nhưng không giúp người dùng giải quyết công việc thực tế chưa chắc đóng góp cho tăng trưởng bền vững.

Toàn bộ ví dụ và số liệu về sản phẩm **ViệcNhóm** trong bài là tình huống giả định phục vụ học tập, không phải kết quả nghiên cứu hay chuẩn so sánh của ngành.

## 2. Người dùng cần gì và đã sẵn sàng tới đâu?

### 2.1. Nhu cầu là kết quả cần đạt

Một chức danh hoặc nguồn quảng cáo có thể gợi ý nhu cầu nhưng không thay thế được nhu cầu. Hai trưởng nhóm cùng đăng ký có thể muốn giải quyết hai công việc khác nhau:

- Một người cần tự nhìn rõ các việc phải làm trong tuần.
- Người còn lại cần cả nhóm thống nhất ai làm gì trước buổi họp ngày mai.

Câu hỏi thiết kế hữu ích là: **“Trong hoàn cảnh nào, người dùng muốn hoàn thành việc gì và coi kết quả nào là có ích?”**

Có thể diễn đạt nhu cầu thành một câu ngắn:

> Khi công việc của nhóm nằm rải rác trong nhiều cuộc trò chuyện, tôi muốn gom đầu việc và người chịu trách nhiệm vào một chỗ để không phải hỏi lại từng người trước buổi họp.

Từ nhu cầu đó, PM có thể xác định trải nghiệm cần chứng minh: người dùng nhìn được việc, người phụ trách và trạng thái. Việc yêu cầu họ chọn ảnh đại diện hay xem đủ sáu trang giới thiệu chưa tạo ra kết quả này.

### 2.2. Mức độ sẵn sàng là trạng thái có thể thay đổi

Mức độ sẵn sàng cho biết người dùng có thể và muốn bắt đầu tới đâu ở thời điểm hiện tại. Không nên coi đây là nhãn cố định như “người giỏi” và “người kém”.

| Chiều cần hiểu | Câu hỏi thực tế | Trở ngại có thể gặp |
|---|---|---|
| Ý định | Họ chỉ tìm hiểu hay cần giải quyết ngay? | Bị ép thiết lập trước khi hiểu lợi ích |
| Dữ liệu đầu vào | Họ đã có danh sách việc, tài liệu hoặc hệ thống cần kết nối chưa? | Màn hình trống, không biết lấy gì để thử |
| Kỹ năng | Họ có hiểu khái niệm và thao tác nền tảng không? | Thuật ngữ lạ, quá nhiều lựa chọn |
| Niềm tin | Họ đã tin sản phẩm đủ để đưa dữ liệu hoặc cấp quyền chưa? | Yêu cầu quyền truy cập quá sớm |
| Quyền quyết định | Họ có thể mời nhóm, mua gói hoặc kết nối hệ thống không? | Người dùng phải chờ quản trị viên |
| Điều kiện sử dụng | Họ có đủ thời gian, thiết bị và khả năng truy cập cần thiết không? | Luồng dài, không thể lưu và tiếp tục |

Một người có nhu cầu gấp vẫn có thể chưa sẵn sàng nhập dữ liệu. Ngược lại, người có đủ dữ liệu và kinh nghiệm có thể chỉ đang so sánh lựa chọn. Vì vậy, không suy ra mức sẵn sàng chỉ từ hành vi nhấp nhanh hay chậm.

### 2.3. Ma trận nhu cầu và mức sẵn sàng

Với ViệcNhóm, đội sản phẩm tạm dùng hai nhu cầu và ba trạng thái để thiết kế phiên bản đầu:

| Nhu cầu | Đang khám phá | Muốn bắt đầu nhưng thiếu điều kiện | Có thể bắt đầu ngay |
|---|---|---|---|
| Tự quản lý công việc | Xem bảng mẫu có giải thích ngắn | Nhập thử một việc, lưu bản nháp | Tạo bảng cá nhân và thêm việc thật |
| Phối hợp một nhóm | Xem tình huống phối hợp với dữ liệu mẫu | Chuẩn bị bảng chung trước, hướng dẫn xin quyền hoặc mời sau | Tạo bảng, phân công và mời người liên quan khi đã hiểu tác động |

Ma trận không có nghĩa phải xây sáu sản phẩm riêng. Có thể dùng chung một giao diện chính, thay đổi điểm bắt đầu, nội dung gợi ý và bước kế tiếp. Chỉ tách nhánh khi khác biệt đó giúp người dùng tiến tới một kết quả khác hoặc vượt qua một rào cản có thật.

## 3. Tìm bằng chứng trước khi cá nhân hóa

### 3.1. Ghép dữ liệu hành vi với lý do đằng sau

Phễu cho biết người dùng dừng ở đâu, nhưng không tự giải thích vì sao. Tỷ lệ rời khỏi bước mời đồng đội có thể đến từ nhiều nguyên nhân:

- Người dùng chỉ cần quản lý cá nhân.
- Họ cần phối hợp nhóm nhưng chưa tin tưởng sản phẩm.
- Họ không được phép gửi lời mời bằng địa chỉ công ty.
- Họ không hiểu lời mời sẽ gửi ngay hay chỉ lưu bản nháp.
- Có lỗi kỹ thuật hoặc thông báo không dùng được với công nghệ hỗ trợ.

Hướng xử lý cho từng nguyên nhân khác nhau. Chỉ đổi màu nút hoặc rút bớt chữ có thể không giải quyết đúng vấn đề.

Một vòng khám phá gọn gồm:

1. Xem dữ liệu theo bước, thiết bị, phiên bản và nhóm nhu cầu đã được người dùng tự chọn.
2. Quan sát một số người thực hiện công việc đầu tiên, bao gồm người thành công và người bỏ dở.
3. Hỏi về hoàn cảnh đăng ký, kết quả họ mong đợi và thứ họ còn thiếu để tiếp tục.
4. Đọc các phản hồi hỗ trợ liên quan trong phạm vi được phép, không thu thập dữ liệu cá nhân không cần thiết.
5. Viết giả thuyết có thể bác bỏ rồi chọn cách kiểm chứng ít tốn kém.

Những cuộc phỏng vấn này giúp tìm cơ chế và cách diễn đạt; chúng không cho phép suy rộng tỷ lệ vấn đề trong toàn bộ người dùng. Ngược lại, một tỷ lệ rớt phễu lớn không xác nhận được cơ chế nếu chưa có bằng chứng bổ sung.

### 3.2. Dùng tín hiệu theo mức tin cậy

Ưu tiên một câu hỏi có tác dụng thay đổi trải nghiệm, chẳng hạn:

> Bạn muốn bắt đầu với việc của mình hay phối hợp cùng nhóm?

Sau đó cho người dùng chọn hành động:

- “Dùng dữ liệu mẫu”.
- “Tạo bảng từ đầu”.
- “Nhập danh sách đang có”.

Lựa chọn hành động vừa thể hiện điều kiện hiện tại, vừa tạo tiến triển. Nó thường có ích hơn một bảng khảo sát dài trước khi được thử sản phẩm.

Có thể bổ sung tín hiệu từ ngữ cảnh đã biết hợp lệ như người dùng đi vào từ mẫu bảng cụ thể, đã nhận lời mời vào một nhóm hay đã có dữ liệu ở lần sử dụng trước. Tuy nhiên:

- Lượt xem trang nhập dữ liệu không khẳng định họ đã có tệp phù hợp.
- Địa chỉ email công ty không chứng minh họ có quyền mua hoặc kết nối hệ thống.
- Nguồn chiến dịch không đủ để gán chắc chắn một nhu cầu.
- Thời gian thao tác chậm không phải căn cứ để suy đoán khả năng cá nhân.

Không dùng đặc điểm nhạy cảm hoặc suy đoán về chúng để quyết định ai được nhận trải nghiệm tốt hơn. Với tín hiệu không chắc chắn, cung cấp lựa chọn trung tính, giải thích được và dễ đổi.

### 3.3. Đặt giới hạn cho việc hỏi

Mỗi câu hỏi đầu luồng cần trả lời được ba câu:

1. Đáp án sẽ thay đổi màn hình hoặc hỗ trợ tiếp theo thế nào?
2. Có thể suy ra từ hành động do người dùng chủ động thực hiện thay vì hỏi không?
3. Nếu người dùng bỏ qua hoặc chọn sai, họ có tiếp tục và sửa được không?

Nếu chưa có cách dùng đáp án, không đưa câu hỏi vào onboarding chỉ để “có thêm dữ liệu”. Việc thu thập thông tin nghề nghiệp, quy mô công ty hay số điện thoại cho đội bán hàng là một mục tiêu khác, cần đánh giá giá trị, chi phí và tính phù hợp riêng.

## 4. Xác định giá trị đầu tiên và tiêu chí kích hoạt

### 4.1. Phân biệt bốn mốc

| Mốc | Ý nghĩa | Ví dụ tại ViệcNhóm |
|---|---|---|
| Hoàn tất thiết lập | Đã xong các bước giao diện yêu cầu | Đã đặt tên bảng và đóng hướng dẫn |
| Giá trị đầu tiên | Đã nhận được kết quả hữu ích ban đầu | Nhìn thấy danh sách việc thật của mình cùng người phụ trách |
| Kích hoạt | Có hành vi cho thấy đã bắt đầu áp dụng giá trị cốt lõi | Tạo bảng có ít nhất ba việc thật và cập nhật trạng thái ở hai ngày khác nhau trong bảy ngày đầu |
| Giữ chân | Tiếp tục sử dụng theo nhịp phù hợp với công việc | Có cập nhật có ý nghĩa trong ngày 8 đến ngày 14 sau đăng ký |

Định nghĩa kích hoạt trong bảng là **giả thuyết vận hành** cho nhánh cá nhân. Cần kiểm tra nó có liên hệ với giá trị người dùng và hành vi quay lại dài hơn hay không. Không chọn ngưỡng ba việc chỉ vì đó là số dễ đạt.

Đối với nhánh phối hợp nhóm, đơn vị giá trị có thể là **không gian làm việc** thay vì một cá nhân. Một định nghĩa thử nghiệm là: trong bảy ngày từ khi tạo không gian, bảng có ít nhất ba việc thật, có ít nhất hai thành viên thực hiện cập nhật có ý nghĩa và đã xuất hiện một thay đổi trạng thái. Mốc này cũng cần được kiểm chứng với công việc thực tế của nhóm.

Không dùng số lần mở ứng dụng hay hoàn tất tour làm đại diện duy nhất cho kích hoạt. Các hành động đó có thể phản ánh tò mò, nhầm lẫn hoặc việc phải làm theo hướng dẫn.

### 4.2. Phân biệt chứng minh giá trị với nhận giá trị thật

Dữ liệu mẫu giúp người đang khám phá hiểu sản phẩm có thể làm gì. Đó là **xem minh họa giá trị**, chưa đồng nghĩa họ đã áp dụng vào công việc của mình.

Do đó cần:

- Gắn nhãn dữ liệu mẫu rõ ràng, không để người dùng tưởng đó là dữ liệu thật của đồng nghiệp.
- Đo hành vi dùng mẫu riêng với hành vi trên dữ liệu thật.
- Cho phép chuyển từ mẫu sang bảng thật mà không phải làm lại những lựa chọn cần thiết.
- Không tính các thay đổi trên mẫu vào tiêu chí kích hoạt thật.
- Không tự gửi lời mời hoặc tác động tới hệ thống bên ngoài trong một trải nghiệm thử.

Nếu người dùng chỉ muốn xem cách sản phẩm hoạt động, việc họ kết thúc sau bản minh họa không nhất thiết là lỗi trải nghiệm. Cần xem mục tiêu của phân khúc đó và khả năng quay lại khi đủ điều kiện, thay vì buộc họ hoàn thành tất cả bước thiết lập.

### 4.3. Chọn giới hạn thời gian phù hợp

Thời gian tới giá trị đầu tiên phụ thuộc công việc. Với công cụ ghi chú cá nhân, kết quả có thể xuất hiện trong một phiên; với hệ thống cần duyệt quyền truy cập, điều đó có thể kéo dài qua nhiều ngày.

Có thể theo dõi đồng thời:

- Thời gian thực từ đăng ký tới giá trị đầu tiên, bao gồm cả lúc chờ.
- Thời gian thao tác chủ động, nếu đo được hợp lệ.
- Tỷ lệ đạt giá trị trong một cửa sổ cố định, ví dụ 24 giờ hoặc bảy ngày, được chọn trước theo bối cảnh.

Không chỉ báo cáo trung vị thời gian của những người thành công rồi kết luận onboarding tốt hơn. Nhóm thành công có thể nhỏ đi, còn người gặp khó đã bị loại khỏi phép đo. Cần báo cáo thêm tỷ lệ đạt giá trị trên toàn bộ nhóm đủ điều kiện và cách xử lý những người chưa đạt vào cuối cửa sổ quan sát.

## 5. Thiết kế đường đi thích ứng mà không tạo mê cung

### 5.1. Đưa người dùng tới hành động có ích sớm nhất

Bắt đầu từ kết quả cần chứng minh, sau đó đi ngược để tìm điều kiện tối thiểu. Với người muốn tự quản lý việc tuần này:

```mermaid
flowchart TD
    A["Xác nhận công việc muốn hoàn thành"] --> B{"Đã có dữ liệu và quyền cần thiết?"}
    B -->|Chỉ muốn khám phá| C["Thử bảng mẫu có gắn nhãn"]
    B -->|Chưa đủ điều kiện| D["Lưu bản nháp và chỉ rõ việc cần chuẩn bị"]
    B -->|Sẵn sàng| E["Thêm hoặc nhập việc thật"]
    C -->|Chọn dùng cho công việc thật| E
    D -->|Quay lại khi đủ điều kiện| E
    E --> F{"Kết quả có hợp lệ?"}
    F -->|Không| G["Giữ tiến trình và hướng dẫn sửa lỗi"]
    G --> E
    F -->|Có| H["Xem bảng thật và người phụ trách"]
    H --> I["Theo dõi kích hoạt và giữ chân"]
```

Ở mọi nhánh, người dùng có thể đổi cách bắt đầu mà không phải xóa dữ liệu đã lưu. Nhánh mẫu chỉ chứng minh khả năng của sản phẩm, không đi tắt vào sự kiện kích hoạt thật; nhánh thiếu điều kiện giữ cơ hội quay lại thay vì coi việc chờ quyền là lỗi thao tác.

Những bước không phục vụ chuỗi giá trị này có thể được trì hoãn. Ví dụ, ảnh đại diện và thiết lập thông báo chi tiết thường không cần để nhập công việc đầu tiên. Tuy nhiên, không được bỏ qua bước bảo vệ bắt buộc về tài khoản, dữ liệu hoặc tuân thủ chỉ để phễu đẹp hơn.

Nguyên tắc là **ít công sức không cần thiết**, không phải luôn có ít màn hình nhất. Một hướng dẫn nhập tệp rõ ràng có thể thêm một bước nhưng giảm lỗi và giảm thời gian hoàn tất thực tế.

### 5.2. Blueprint cho ba trạng thái sẵn sàng

| Trạng thái | Trải nghiệm đầu | Bước tiếp theo | Điều cần tránh |
|---|---|---|---|
| Đang khám phá | Bảng mẫu theo nhu cầu đã chọn, gợi ý một thao tác đơn giản | Tự chọn chuyển sang dữ liệu thật hoặc lưu để xem sau | Ép kết nối tài khoản công ty ngay |
| Có ý định nhưng thiếu dữ liệu hoặc quyền | Tạo bản nháp, kiểm tra dữ liệu cần chuẩn bị, cho phép tiếp tục sau | Tiếp tục từ đúng chỗ khi có điều kiện | Màn hình cụt, mất tiến trình, nhắc liên tục |
| Đã sẵn sàng | Đi thẳng tới thêm việc hoặc nhập dữ liệu, hướng dẫn ngắn theo thao tác | Kiểm tra kết quả và thực hiện hành động có giá trị tiếp theo | Bắt xem tour, hỏi lại thông tin đã cung cấp |

Với người vào từ lời mời của nhóm, đường đi đầu tiên nên tập trung vào việc họ cần làm trong không gian đã có, thay vì bắt họ tạo thêm một không gian mới. Đây là khác biệt về ngữ cảnh, không đơn thuần là thay câu chào.

### 5.3. Hỗ trợ đúng thời điểm

Hướng dẫn ngay cạnh trường dữ liệu, mẫu đầu vào và thông báo lỗi có cách khắc phục thường hữu ích hơn phần giới thiệu dài không gắn với hành động.

Ví dụ ở bước nhập tệp:

- Trước khi chọn tệp: cho biết định dạng được hỗ trợ và cung cấp tệp mẫu nếu có.
- Sau khi đọc tệp: cho xem trước các cột sẽ được nhập.
- Khi có lỗi: chỉ rõ dòng hoặc trường cần sửa, giữ lại phần hợp lệ khi an toàn.
- Trước khi xác nhận: giải thích dữ liệu sẽ được thêm vào đâu và có gửi thông báo cho ai không.
- Sau khi thành công: dẫn tới kết quả vừa tạo, không đưa trở lại một trang giới thiệu chung.

Đối với cấp quyền, nêu rõ lý do ngay trước hành động cần quyền đó. Nếu người dùng từ chối, giải thích tính năng nào chưa dùng được và cung cấp lối đi khác khi có thể. Không dùng lời lẽ gây áp lực hoặc ngụy trang nút từ chối.

### 5.4. Cho phép đổi đường đi và quay lại

Một thiết kế thích ứng cần có lối thoát:

- “Đổi cách bắt đầu” khi người dùng chọn nhầm mẫu hoặc nhu cầu.
- “Mời sau” khi bước cộng tác chưa bắt buộc để đạt giá trị ban đầu.
- Lưu tiến trình và nói rõ phần nào đã lưu.
- Tách trạng thái bỏ qua chủ động với lỗi tải hoặc lỗi xác thực.
- Có đường đi mặc định dùng được khi thiếu câu trả lời hoặc hệ thống phân nhánh gặp lỗi.

Các nhánh đều phải đạt yêu cầu về khả năng tiếp cận. Nhãn rõ ràng, thứ tự tập trung hợp lý, hỗ trợ bàn phím hoặc công nghệ hỗ trợ phù hợp nền tảng, và không truyền đạt trạng thái chỉ bằng màu sắc. Phiên bản ngôn ngữ khác cũng cần được kiểm tra với độ dài văn bản và cách diễn đạt bản địa.

## 6. Đo lường onboarding theo nhóm và theo cửa sổ thời gian

### 6.1. Chuẩn hóa trước khi so sánh

Trước khi làm bảng số liệu, thống nhất:

- **Đơn vị phân tích:** người dùng, tài khoản hay không gian làm việc.
- **Điều kiện tham gia:** ai được đưa vào nhóm theo dõi; có loại tài khoản nội bộ, thử nghiệm hoặc bot theo quy tắc đã định không.
- **Mốc bắt đầu:** đăng ký, tạo không gian hay chấp nhận lời mời.
- **Cửa sổ đo:** ví dụ bảy ngày đầu tính từ thời điểm bắt đầu, không phải tùy ngày xem báo cáo.
- **Mẫu số:** toàn bộ đơn vị đủ điều kiện hay chỉ người đã vào một bước.
- **Phiên bản luồng:** phiên bản nào thực sự được phân phối, có đổi giữa chừng không.

Với chỉ số bảy ngày, chỉ so sánh các nhóm đã có đủ bảy ngày quan sát hoặc dùng phương pháp phân tích phù hợp cho dữ liệu chưa hoàn tất. Không so sánh nhóm đăng ký hôm qua với nhóm đã có cả tuần rồi kết luận luồng mới kém hơn.

### 6.2. Bộ chỉ số tối thiểu

| Loại | Chỉ số | Câu hỏi mà nó trả lời |
|---|---|---|
| Tiến trình | Tỷ lệ bắt đầu, hoàn tất hoặc bỏ qua một bước | Điểm nào đang tạo ma sát? |
| Giá trị | Tỷ lệ đạt giá trị đầu tiên trong cửa sổ xác định | Bao nhiêu người thực sự nhận được kết quả? |
| Kích hoạt | Số đơn vị đạt điều kiện kích hoạt / số đơn vị đủ điều kiện | Người dùng đã bắt đầu áp dụng sản phẩm chưa? |
| Tốc độ | Phân bố thời gian tới giá trị, đi kèm tỷ lệ đạt | Kết quả đến nhanh hay chậm và với bao nhiêu người? |
| Dài hơn | Giữ chân, lặp lại công việc, giá trị cho nhóm | Tiến triển ban đầu có tiếp tục không? |
| Bảo vệ | Lỗi, yêu cầu hỗ trợ, lời mời không mong muốn, khiếu nại, chi phí | Có đang đổi trải nghiệm tốt lấy tổn hại khác không? |

Đối với “tỷ lệ hoàn tất bước”, ghi rõ mẫu số là người đã bắt đầu bước hay toàn bộ người dùng đủ điều kiện. Hai cách tính đều có ích nhưng trả lời hai câu hỏi khác nhau.

### 6.3. Hợp đồng sự kiện đủ để giải thích kết quả

Một mô hình sự kiện minh họa:

| Sự kiện | Khi nào ghi nhận | Thuộc tính cần thiết |
|---|---|---|
| `onboarding_eligible` | Đơn vị mới đủ điều kiện vào luồng | Loại đơn vị, thời điểm bắt đầu, phiên bản luồng |
| `onboarding_route_selected` | Người dùng chọn nhu cầu và cách bắt đầu | Nhu cầu, đường đi, nguồn lựa chọn là tự chọn hay mặc định |
| `onboarding_step_completed` | Bước đã hoàn tất theo điều kiện xác định | Tên bước, phiên bản, đường đi |
| `onboarding_step_skipped` | Người dùng chủ động bỏ qua | Tên bước, đường đi |
| `import_failed` | Nhập dữ liệu không thành công | Mã lỗi chuẩn hóa, loại nguồn; không ghi nội dung tệp |
| `first_value_reached` | Điều kiện giá trị đầu tiên được xác nhận | Loại giá trị, loại dữ liệu mẫu hay thật, phiên bản định nghĩa |
| `activation_achieved` | Đủ tiêu chí kích hoạt đã thống nhất | Loại đơn vị, phiên bản định nghĩa, thời điểm đạt |

Cần chống ghi trùng và phân biệt sự kiện thử lại với kết quả thành công. Nếu điều kiện liên quan dữ liệu đã lưu, ưu tiên xác nhận ở nguồn có thẩm quyền thay vì chỉ dựa vào nhấp nút trên giao diện. Quy tắc nối định danh trước và sau đăng ký phải được thống nhất, không gộp nhầm những người cùng dùng một thiết bị.

Không đưa tên công việc, nội dung tệp hay email người được mời vào thuộc tính phân tích nếu không cần. Định danh, quyền truy cập, thời gian lưu và khả năng xóa dữ liệu phải tuân theo chính sách phù hợp của sản phẩm.

### 6.4. Ví dụ đọc số liệu mà không nhầm mẫu số

Giả sử 1.000 tài khoản mới của ViệcNhóm đã có đủ 14 ngày quan sát. Ba nhóm trong bảng loại trừ lẫn nhau và được ghi nhận theo lựa chọn ban đầu. Trong ví dụ chẩn đoán này, “bắt đầu bảng thật” và “đạt giá trị đầu tiên” đều được đo trong bảy ngày đầu; điều kiện giá trị đầu tiên bao gồm có bảng thật và các việc có người phụ trách.

| Nhóm ban đầu | Tài khoản đủ điều kiện | Bắt đầu bảng thật | Đạt giá trị đầu tiên |
|---|---:|---:|---:|
| Khám phá cho công việc cá nhân | 400 | 200 | 100 |
| Sẵn sàng cho công việc cá nhân | 350 | 300 | 245 |
| Sẵn sàng cho phối hợp nhóm | 250 | 180 | 75 |
| Tổng | 1.000 | 680 | 420 |

Tỷ lệ đạt giá trị trên toàn bộ tài khoản là `420 / 1.000 = 42%`. Tuy nhiên:

- Nhóm khám phá cá nhân đạt `100 / 400 = 25%`.
- Nhóm sẵn sàng cá nhân đạt `245 / 350 = 70%`.
- Nhóm sẵn sàng phối hợp nhóm đạt `75 / 250 = 30%`.

Ở nhóm phối hợp, tỷ lệ từ bắt đầu bảng thật tới giá trị là `75 / 180 ≈ 41,7%`, còn tỷ lệ đạt giá trị trên toàn bộ nhóm là `30%`. Không được trình bày hai tỷ lệ này như cùng một phép đo.

Dữ liệu gợi ý nên điều tra đoạn sau khi nhóm phối hợp bắt đầu bảng. Nó chưa chứng minh cần xóa bước mời thành viên. Cần tìm xem vấn đề nằm ở phân công, lời mời, chờ đồng đội, quyền sử dụng hay lỗi kỹ thuật. Cũng không nên gọi nhóm khám phá là “chất lượng thấp” chỉ vì tỷ lệ thấp hơn: họ bắt đầu với ý định khác.

Không dùng bảng ở cấp tài khoản này để thay thế trực tiếp cho phép đo kích hoạt ở cấp không gian làm việc. Nếu một người tạo nhiều không gian hoặc nhiều người cùng vào một không gian, cần xây tập phân tích đúng đơn vị trước.

## 7. Chuyển phát hiện thành giả thuyết và thử nghiệm

### 7.1. Viết giả thuyết đủ cụ thể

Một giả thuyết tốt gồm đối tượng, rào cản, thay đổi, cơ chế dự kiến, kết quả và điều kiện bảo vệ.

> Với người tạo không gian mới có nhu cầu phối hợp nhóm nhưng chưa sẵn sàng mời đồng đội, cho phép chuẩn bị bảng và xem rõ tác động của lời mời trước khi gửi sẽ giảm sự do dự, tăng tỷ lệ không gian được kích hoạt trong bảy ngày, mà không tăng lời mời bị báo là không mong muốn hoặc giảm giữ chân sau đó.

Giả thuyết này khác với “cá nhân hóa giúp tăng chuyển đổi”. Nó cho biết cần kiểm chứng điều gì và kết quả nào sẽ khiến đội sản phẩm thay đổi nhận định.

Trước khi làm đầy đủ, có thể thử bản mẫu với người có đúng hoàn cảnh để kiểm tra họ có hiểu điểm bắt đầu, biết điều gì đã lưu và biết lúc nào lời mời được gửi hay không. Kiểm tra khả dụng giúp tìm lỗi hiểu và thao tác; nó không thay cho thử nghiệm tác động lên tỷ lệ kích hoạt.

### 7.2. Xác định kế hoạch đo trước khi chạy

Một phiếu thử nghiệm cần có:

- **Đối tượng:** người tạo không gian mới đáp ứng điều kiện đã xác định trước khi phân nhóm.
- **Thay đổi:** một gói thay đổi có cơ chế rõ ràng, ví dụ chuẩn bị bảng trước rồi mời khi sẵn sàng.
- **Đơn vị phân nhóm:** không gian làm việc nếu trải nghiệm và kết quả có tính cộng tác. Thành viên của cùng không gian không được rơi vào hai trải nghiệm đối nghịch trong cùng phép thử.
- **Chỉ số chính:** tỷ lệ không gian được kích hoạt trong bảy ngày trên toàn bộ không gian đủ điều kiện đã phân nhóm.
- **Chỉ số chẩn đoán:** thời gian tới bảng thật, bỏ qua bước mời, lỗi nhập liệu.
- **Chỉ số bảo vệ:** yêu cầu hỗ trợ, lời mời không mong muốn, lỗi, chi phí và giữ chân đã chọn.
- **Kỳ vọng và quy tắc quyết định:** mức thay đổi đáng quan tâm, ngưỡng tổn hại chấp nhận được, thời gian chờ đủ dữ liệu và cách đánh giá độ bất định.
- **Điều kiện vận hành:** cách kiểm tra phân phối nhóm, sự kiện thiếu hoặc trùng, và điều kiện dừng vì sự cố.

Không chọn chỉ phân tích những người đã hoàn tất luồng mới. Việc hoàn tất có thể do chính thay đổi gây ra; loại người bỏ dở sẽ làm kết quả thiên lệch. Tương tự, phân nhóm ban đầu cần được giữ khi phân tích tác động chính, kể cả khi một số người đổi đường đi. Có thể phân tích việc đổi đường đi như thông tin bổ sung.

Trong sản phẩm cộng tác, ảnh hưởng có thể lan qua nhiều không gian do một người tham gia nhiều nơi. PM cần nhận diện rủi ro nhiễu này và cùng người phân tích chọn cách phân nhóm, loại trừ hoặc diễn giải phù hợp trước khi chạy.

### 7.3. Phân biệt tối ưu thật với dịch chuyển con số

Những thay đổi sau có thể làm chỉ số đẹp hơn mà không tạo thêm giá trị:

- Tự đánh dấu hoàn tất một bước trước đây cần thao tác của người dùng.
- Hạ tiêu chí kích hoạt trong lúc thử nghiệm rồi so sánh với định nghĩa cũ.
- Tính thao tác trên dữ liệu mẫu như dùng dữ liệu thật.
- Buộc mời đồng đội để mở tính năng cốt lõi.
- Chuyển một yêu cầu khó sang ngày sau nhưng chỉ đo đến cuối phiên đầu.
- Chỉ giữ lại người thành công để tính thời gian tới giá trị.

Giữ ổn định định nghĩa chỉ số hoặc tính lại cả hai nhóm theo cùng định nghĩa. Nếu trải nghiệm mới cố ý kéo dài thời gian chuẩn bị để giảm sai sót, cần đo tác động đó thay vì xem mọi độ trễ là thất bại.

## 8. Ưu tiên cải tiến và đưa vào lộ trình

Không phải nhánh nào cũng đáng được cá nhân hóa ngay. Với mỗi cơ hội, PM cần nhìn vào:

- Quy mô người dùng thực sự gặp rào cản.
- Mức độ rào cản ngăn họ đạt giá trị.
- Độ tin cậy của bằng chứng về nguyên nhân.
- Khả năng thay đổi sẽ giải quyết được nguyên nhân.
- Công sức xây dựng, kiểm thử và duy trì các nhánh.
- Rủi ro về dữ liệu, khả năng tiếp cận, hỗ trợ và trải nghiệm không nhất quán.

Có thể ưu tiên sửa một lỗi nhập dữ liệu ảnh hưởng nhiều người trước khi xây bộ gợi ý thông minh. Một lối đi mặc định tốt thường đáng giá hơn nhiều nhánh mà mỗi nhánh đều khó dùng.

Với ViệcNhóm, một trình tự hợp lý để kiểm chứng là:

1. Sửa lỗi kỹ thuật và thông báo khó hiểu ở bước tạo bảng.
2. Làm rõ khác biệt giữa dữ liệu mẫu và dữ liệu thật.
3. Cho phép người chưa sẵn sàng mời đồng đội lưu tiến trình và tiếp tục sau.
4. Thử phân nhánh theo nhu cầu tự chọn.
5. Chỉ tăng độ phức tạp khi có bằng chứng rằng nhánh mới tạo thêm giá trị vượt chi phí duy trì.

Đây là ví dụ về cách suy nghĩ, không phải thứ tự áp dụng cho mọi sản phẩm. Đội cần điều chỉnh theo bằng chứng của mình.

Khi đưa thay đổi ra mắt, cần có người chịu trách nhiệm cho định nghĩa kích hoạt, giao diện, nội dung, đo lường và hỗ trợ. Chuẩn bị phương án quay về luồng ổn định, kiểm tra dữ liệu thực nhận và cung cấp thông tin cần thiết cho đội hỗ trợ. Sau khi triển khai rộng, tiếp tục theo dõi chất lượng theo phân khúc và nhóm đăng ký mới, không chỉ nhìn số trung bình toàn sản phẩm.

## 9. Sản phẩm mẫu: đặc tả onboarding thích ứng cho ViệcNhóm

### 9.1. Bối cảnh, đầu vào và kết quả cần đạt

Lan cần gom ba đầu việc thật của nhóm để chuẩn bị cuộc họp. Cô đã có nội dung việc nhưng chưa được quản trị viên cấp quyền mời đồng đội. Luồng thử nghiệm mang mã `onboarding-v1`; mọi quy tắc dưới đây là đặc tả giả định để đội thiết kế, kỹ thuật, phân tích và hỗ trợ có cùng một cách nghiệm thu.

**Kết quả đầu-cuối mong đợi:** Lan tạo được bảng riêng với ba việc đã lưu, thấy rõ người phụ trách và trạng thái, biết bảng chưa được chia sẻ, thoát rồi tiếp tục đúng chỗ. Khi có quyền, Lan xem trước người nhận và chủ động xác nhận gửi lời mời. Chỉ sau khi thành viên thứ hai thực hiện cập nhật có ý nghĩa và có thay đổi trạng thái trong bảy ngày đầu, không gian mới đủ điều kiện kích hoạt phối hợp nhóm.

Để đo giá trị ngay trước cộng tác, đặc tả này dùng mốc **giá trị đầu tiên của người tạo bảng**: bảng thật đã lưu có ít nhất một việc với người phụ trách hợp lệ và trạng thái hiển thị được. Đây không phải khẳng định cả nhóm đã nhận giá trị cộng tác. Tỷ lệ kích hoạt nhóm vẫn dùng đơn vị không gian và tiêu chí ở mục 4.1; không lấy mốc giá trị của người tạo thay cho nó.

### 9.2. Sản phẩm đầu ra: bảng quyết định và quy tắc trạng thái

Khi dịch vụ phân nhánh hoạt động, áp dụng hàng đầu tiên phù hợp trong các hàng 1–5; không khớp thì dùng hàng 6. Nếu dịch vụ phân nhánh bị lỗi, chuyển ngay sang hàng 6 thay vì tiếp tục suy đoán. Nhu cầu và mức sẵn sàng lấy từ lựa chọn hiện tại của người dùng; nguồn quảng cáo không được ghi đè lựa chọn đó.

| Thứ tự | Điều kiện đầu vào | Màn hình và hành động được cung cấp | Trạng thái được lưu / điều không được tự làm |
|---|---|---|---|
| 1 | Vào từ lời mời còn hiệu lực, đã chấp nhận tham gia | Mở không gian được mời và công việc liên quan | Không bắt tạo không gian mới; giữ nguyên quyền đã được cấp |
| 2 | Chưa chọn nhu cầu, không có ngữ cảnh lời mời hợp lệ | Hỏi một câu về việc cá nhân hay phối hợp; có lựa chọn bỏ qua | Nếu bỏ qua, cho xem mẫu trung tính; không tự suy ra nhu cầu hoặc gửi lời mời |
| 3 | Có nhu cầu đã chọn nhưng chỉ muốn khám phá | Bảng mẫu phù hợp và nút chuyển sang bảng thật | Đánh dấu dữ liệu mẫu; thao tác trên mẫu không đạt giá trị thật hoặc kích hoạt |
| 4 | Muốn làm thật nhưng còn thiếu dữ liệu hoặc quyền | Tạo bảng riêng, thêm việc thủ công nếu có, lưu bản nháp; giải thích điều còn thiếu | Không chặn việc riêng chỉ vì chưa thể mời; không giả vờ đã chia sẻ |
| 5 | Muốn làm thật, đủ dữ liệu và quyền cho bước kế tiếp | Chọn thêm việc hoặc nhập tệp, xem trước rồi xác nhận lưu | Chỉ xác nhận thành công sau khi dữ liệu đã được lưu hợp lệ |
| 6 | Không khớp hoặc dịch vụ phân nhánh bị lỗi | Lối đi mặc định: xem mẫu hoặc thêm một việc thủ công | Không mất bản nháp; không tự nâng quyền hay thực hiện tác động bên ngoài |

Lỗi nhập tệp và lỗi cấp quyền có thể xảy ra ở bất kỳ nhánh làm thật nào nên được xử lý như trạng thái lỗi của bước, không phải nhu cầu mới. Quy tắc lưu là: chuyển nhánh chỉ thay gợi ý và bước kế tiếp, không xóa bảng thật; chuyển từ mẫu sang thật tạo vùng dữ liệu thật riêng có xác nhận, không âm thầm biến việc mẫu thành việc thật.

**Diễn tiến chuẩn của Lan:**

1. Chọn “Phối hợp cùng nhóm” và “Tôi cần chuẩn bị bảng trước”. Hệ thống lưu lựa chọn ban đầu để phân tích, đồng thời cho phép thay đổi lựa chọn hiện tại.
2. Thêm ba việc thật do Lan phụ trách, lưu thành công và hiển thị nhãn “Chỉ mình bạn”. Ghi mốc giá trị đầu tiên của người tạo sau xác nhận lưu, chưa ghi kích hoạt nhóm.
3. Đóng phiên, mở lại và tiếp tục từ bảng đã lưu; không hỏi lại nhu cầu nếu Lan không muốn đổi.
4. Khi được cấp quyền, mở bước mời. Màn hình nêu ai được thấy gì, có gửi thông báo không và danh sách người nhận. Chỉ gửi sau hành động xác nhận rõ ràng của Lan.
5. Thành viên Minh chấp nhận lời mời rồi cập nhật một việc thật. Nếu Lan cũng đã cập nhật có ý nghĩa, bảng vẫn có ít nhất ba việc thật và đã có thay đổi trạng thái trong bảy ngày đầu, hệ thống xác nhận kích hoạt nhóm một lần.
6. Đến hết ngày 14, báo cáo riêng tỷ lệ kích hoạt bảy ngày và giữ chân ngày 8–14 của các không gian đủ thời gian quan sát; không coi lần gửi lời mời là giữ chân.

### 9.3. Tiêu chí nghiệm thu và hợp đồng đo lường

| Mã | Given — điều kiện có trước | When — hành động / sự kiện | Then — kết quả phải kiểm chứng được |
|---|---|---|---|
| AC1 | Người dùng đang xem dữ liệu mẫu | Sửa trạng thái việc mẫu | Vẫn gắn nhãn mẫu; không phát mốc giá trị thật hoặc kích hoạt |
| AC2 | Lan chưa có quyền mời, nhưng được tạo bảng riêng | Lưu một việc thật hợp lệ | Giữ bảng riêng; hướng dẫn mời sau; không gửi thông báo cho đồng đội |
| AC3 | Bản nháp hoặc bảng riêng đã lưu | Thoát rồi quay lại cùng tài khoản | Phục hồi phần đã lưu và vị trí tiếp tục; báo rõ phần chưa lưu nếu có |
| AC4 | Đã có dữ liệu thật, người dùng đổi nhu cầu | Chọn đường đi khác | Giữ dữ liệu, cập nhật đường đi hiện tại; lựa chọn ban đầu phục vụ phân tích không bị ghi đè |
| AC5 | Bước nhập tệp báo lỗi hoặc phản hồi lưu bị gián đoạn | Sửa lỗi hoặc thử lại cùng thao tác | Chỉ rõ cách khắc phục; xác minh kết quả cũ để không tạo trùng hoặc ghi nhận thành công giả |
| AC6 | Lan vừa mở màn hình mời nhưng quyền đã bị thu hồi | Xác nhận gửi | Kiểm tra lại quyền, chặn gửi, giữ bảng riêng và giải thích bước tiếp theo |
| AC7 | Không gian vừa đủ ba việc thật, hai người cập nhật và một đổi trạng thái trong bảy ngày đầu | Dữ liệu được nguồn có thẩm quyền xác nhận | Ghi kích hoạt theo phiên bản định nghĩa một lần; phát lại cùng kết quả không tăng số không gian kích hoạt |

Các sự kiện ở mục 6.3 cần tối thiểu định danh sự kiện để chống trùng, định danh giả danh của đơn vị phân tích, thời điểm phát sinh, phiên bản luồng, đường đi ban đầu / hiện tại và cờ dữ liệu mẫu. Với mốc giá trị và kích hoạt, thêm phiên bản định nghĩa để có thể tái tính nhất quán. Định danh không gian chỉ có khi không gian đã tồn tại; trước đó dùng định danh phiên hoặc người dùng theo quy tắc nối đã được duyệt. Không gửi nội dung công việc, tệp hoặc địa chỉ người nhận vào dữ liệu phân tích.

### 9.4. Vì sao chọn thiết kế này và xử lý ngoại lệ

- **Tách giá trị chuẩn bị khỏi giá trị cộng tác:** Lan có tiến triển thật dù chưa mời được ai, nhưng báo cáo không đánh tráo việc cô tạo bảng với việc cả nhóm đã áp dụng sản phẩm.
- **Hỏi điều làm thay đổi hành động:** nhu cầu quyết định nội dung mẫu; dữ liệu và quyền quyết định bước có thể thực hiện. Không thêm câu hỏi chức danh khi chưa có quyết định thiết kế cần đến nó.
- **Tách đường đi ban đầu và hiện tại:** người dùng được sửa lựa chọn sai mà không làm mất khả năng đọc cơ cấu nhóm ban đầu; trong thử nghiệm vẫn giữ phân nhóm gốc để phân tích tác động chính.
- **Kiểm tra quyền tại thời điểm gây tác động:** quyền có thể thay đổi sau khi mở màn hình. Không dựa riêng vào nút đang hiển thị để cho phép gửi lời mời.

**Nhánh ngoại lệ:** Nếu đến cuối ngày thứ bảy Lan vẫn chưa có quyền mời, bảng riêng không bị xóa và Lan vẫn tiếp tục được khi có quyền. Không gian không đạt kích hoạt bảy ngày thì vẫn nằm trong mẫu số đã định của nhóm đủ điều kiện, không được loại đi để nâng tỷ lệ. Khi Minh tham gia sau cửa sổ, ghi nhận thời điểm cộng tác thực tế cho phân tích sau đó nhưng không sửa ngược thành kích hoạt bảy ngày. Nếu dịch vụ phân nhánh tạm ngừng, cho tiếp tục từ dữ liệu đã lưu hoặc lựa chọn trung tính, không phát lời mời mặc định.

## Lỗi thường gặp và cách sửa

Mỗi hàng ghép một biểu hiện sai, hệ quả cụ thể và cách sửa tương ứng để có thể dùng khi rà soát thiết kế.

| Sai lầm | Vì sao gây hại | Cách làm phù hợp hơn |
|---|---|---|
| Một tour dài cho mọi người | Người sẵn sàng bị cản, người chưa hiểu vẫn không biết bắt đầu | Thay tour bắt buộc bằng lựa chọn “Dùng mẫu” hoặc “Thêm việc thật”; đặt hướng dẫn tại thao tác cần hỗ trợ |
| Cá nhân hóa chỉ theo chức danh | Bỏ qua ý định, dữ liệu và quyền thực tế | Hỏi công việc muốn làm, rồi cho tự chọn nhập dữ liệu, dùng mẫu hoặc chuẩn bị trước; không tự gán quyền từ email công ty |
| Hỏi quá nhiều trước khi tạo giá trị | Tăng công sức mà chưa có lợi ích rõ ràng | Với từng câu, ghi màn hình sẽ thay đổi theo đáp án; bỏ câu không thay đổi hành động, cho phép bỏ qua và sửa câu còn lại |
| Đồng nhất hoàn tất luồng với kích hoạt | Tối ưu thao tác thay vì kết quả | Tách sự kiện đóng tour khỏi hành vi trên việc thật; định nghĩa kích hoạt có phiên bản và kiểm chứng liên hệ với giữ chân |
| Ép cấp quyền hoặc mời người khác | Làm giảm tin tưởng và gây tác động ngoài ý muốn | Nêu tác động ngay trước bước cần quyền, có “Mời sau” nếu chưa bắt buộc; chỉ gửi sau xác nhận và kiểm tra quyền |
| Tách nhánh nhưng không có lối đổi | Một lựa chọn sai trở thành ngõ cụt | Thêm “Đổi cách bắt đầu”, lưu dữ liệu trước khi chuyển và kiểm thử đường mặc định khi câu trả lời trống |
| Chỉ xem tỷ lệ tổng | Thay đổi cơ cấu người dùng che mất vấn đề | Tách nhóm theo nhu cầu và trạng thái ban đầu; ghi mẫu số, đối chiếu các nhóm đã đủ cùng cửa sổ quan sát |
| Mở rộng ngay khi chỉ số chính tăng | Bỏ sót lỗi, chi phí, hỗ trợ hoặc giữ chân xấu đi | Dùng phiếu quyết định có chỉ số bảo vệ và quy tắc dừng đặt trước; nếu hỗ trợ vượt ngưỡng thì dừng mở rộng để điều tra |

## Bài thực hành

Bốn bài độc lập, tăng dần từ chọn đường đi đến xử lý lỗi, đọc chỉ số và quyết định thử nghiệm. Các bộ số liệu là giả định và không được cộng gộp với nhau hay với ví dụ trước.

### Bài 1. Chọn điểm bắt đầu theo nhu cầu và điều kiện

Một sản phẩm quản lý công việc nhận bốn người mới:

| Người dùng | Nhu cầu tự khai | Điều kiện hiện tại |
|---|---|---|
| An | Sắp việc cá nhân tuần này | Có danh sách thật, muốn bắt đầu ngay |
| Bình | Tìm cách phối hợp nhóm | Chỉ đang khám phá, chưa muốn cấp quyền hay mời ai |
| Chi | Chuẩn bị công việc nhóm | Có danh sách thật, được tạo bảng riêng nhưng chưa có quyền mời |
| Dũng | Chưa trả lời | Không có lời mời, không có tín hiệu tin cậy khác |

Đầu ra: lập bảng bốn hàng gồm điểm bắt đầu, hành động có ích tiếp theo và một hành động không được tự thực hiện. Thêm quy tắc cho trường hợp Bình đổi sang muốn dùng dữ liệu thật. Không suy ra nhu cầu từ tên hay tốc độ thao tác.

### Bài 2. Giữ tiến trình khi nhập dữ liệu lỗi

Mai muốn tổ chức việc cá nhân. Cô nhập tệp có năm dòng: bốn dòng có tiêu đề hợp lệ, một dòng trống tiêu đề bắt buộc. Sản phẩm có khả năng xem trước và chọn chỉ nhập các dòng hợp lệ. Người dùng chưa xác nhận nhập; phiên hết hạn trước khi lưu kết quả. Máy chủ đã lưu riêng một bản nháp ánh xạ cột, chưa lưu công việc nào. Mai đăng nhập lại và có thể chọn lại tệp. Chính sách không lưu lâu nội dung tệp thô trong trình duyệt.

Đầu ra: viết ba tiêu chí Given–When–Then cho lỗi dòng trống, phục hồi sau hết phiên và thử lại sau khi mất phản hồi xác nhận. Nêu thông báo cho Mai về phần đã lưu / chưa lưu, cách đạt giá trị thật tiếp theo và những thời điểm không được ghi thành công. Không mặc định bốn dòng hợp lệ đã được nhập.

### Bài 3. Đọc tỷ lệ và tránh tính mẫu thành giá trị thật

Có 200 tài khoản mới đủ điều kiện và đều đã có bảy ngày quan sát. Hai nhóm ban đầu loại trừ nhau:

| Nhóm ban đầu | Tài khoản | Tương tác trên mẫu | Đạt giá trị với dữ liệu thật |
|---|---:|---:|---:|
| Khám phá | 120 | 90 | 24 |
| Sẵn sàng | 80 | 20 | 48 |

Cột tương tác mẫu và đạt giá trị thật có thể giao nhau trong từng nhóm. Trong bài này, giá trị thật là có bảng thật đã lưu với việc có người phụ trách; chưa cung cấp dữ liệu về kích hoạt hay giữ chân.

Đầu ra: tính tỷ lệ đạt giá trị thật của từng nhóm và toàn bộ 200 tài khoản. Nêu vì sao không thể cộng hai cột hành vi, kết luận nào chưa được phép đưa ra và một điều cần điều tra thêm trước khi thiết kế cải tiến cho nhóm khám phá.

### Bài 4. Đọc một kết quả tưởng như thành công

ViệcNhóm thử luồng “chuẩn bị bảng trước, mời nhóm sau” với các không gian mới có nhu cầu phối hợp. Điều kiện tham gia được ghi nhận trước khi phân nhóm; mỗi không gian có một trải nghiệm ổn định. Hai nhóm độc lập trong bài tập có cùng định nghĩa chỉ số và đã có đủ 14 ngày quan sát. Đây là bộ dữ liệu riêng, không cộng với bảng chẩn đoán ở phần trước.

- Kích hoạt: trong bảy ngày đầu, có ít nhất ba việc thật, ít nhất hai thành viên cập nhật có ý nghĩa và ít nhất một thay đổi trạng thái.
- Giữ chân ngày 8–14: có ít nhất hai thành viên thực hiện cập nhật có ý nghĩa trong cửa sổ này.
- Yêu cầu hỗ trợ: số không gian có ít nhất một yêu cầu hỗ trợ trong 14 ngày đầu, không phải tổng số vé hỗ trợ.

| Kết quả | Luồng A hiện tại | Luồng B mới |
|---|---:|---:|
| Không gian đủ điều kiện được phân nhóm | 250 | 250 |
| Không gian kích hoạt trong bảy ngày | 50 | 75 |
| Không gian giữ chân ngày 8–14 | 30 | 25 |
| Không gian có yêu cầu hỗ trợ | 10 | 25 |

Quy tắc an toàn đã đặt trước: tạm dừng mở rộng nếu tỷ lệ không gian có yêu cầu hỗ trợ tăng từ ba điểm phần trăm trở lên. Việc quyết định hiệu quả còn yêu cầu đánh giá độ bất định và không để chỉ số giữ chân xấu đi theo tiêu chuẩn đã thống nhất; dữ liệu trong bảng chưa cung cấp toàn bộ thiết kế thống kê của thử nghiệm.

Hãy thực hiện:

1. Tính tỷ lệ kích hoạt của hai nhóm, mức tăng theo điểm phần trăm và phần trăm tương đối.
2. Tính tỷ lệ giữ chân và tỷ lệ có yêu cầu hỗ trợ, đều trên toàn bộ không gian được phân nhóm.
3. Nêu quyết định ngay lúc này và giải thích vì sao chưa thể chỉ dựa vào kích hoạt để triển khai rộng.
4. Đưa ra hai giả thuyết giải thích kết quả cần điều tra, không coi chúng là sự thật đã xác nhận.
5. Đề xuất một cải tiến tiếp theo cùng cách kiểm chứng. Chỉ thay đổi điều có liên hệ với giả thuyết, không đổi hàng loạt yếu tố để cố cứu kết quả.

## Câu hỏi tự kiểm tra

1. Nhu cầu và mức độ sẵn sàng khác nhau thế nào? Vì sao mức sẵn sàng không nên là nhãn cố định của một người?
2. Vì sao tỷ lệ hoàn tất onboarding cao chưa đủ chứng minh người dùng đã được kích hoạt?
3. Một câu hỏi đầu luồng chỉ nên được thêm khi nào? Điều gì sai nếu hỏi chỉ để thu thập thêm hồ sơ?
4. Khi người dùng đổi đường đi trong một thử nghiệm, vì sao cần lưu cả lựa chọn ban đầu, lựa chọn hiện tại và phân nhóm thử nghiệm?
5. Vì sao trung vị thời gian tới giá trị của riêng người thành công có thể gây hiểu nhầm?
6. Vì sao nên phân nhóm ở cấp không gian làm việc khi thử onboarding cộng tác? Rủi ro nào vẫn có thể còn lại?
7. Điều gì xảy ra nếu phân nhánh không hoạt động hoặc người dùng chưa muốn trả lời? Một lối đi mặc định an toàn cần giữ điều gì?

## Đáp án gợi ý

<details>
<summary>Đáp án bốn bài thực hành</summary>

### Bài 1

| Người dùng | Điểm bắt đầu | Hành động tiếp theo | Không được tự làm |
|---|---|---|---|
| An | Thêm việc hoặc nhập danh sách thật | Lưu và xem bảng việc cá nhân | Không buộc xem tour hoặc mời nhóm không liên quan |
| Bình | Bảng mẫu phối hợp có nhãn rõ | Thử thao tác và tự chọn chuyển sang thật | Không gửi lời mời hoặc yêu cầu kết nối bắt buộc |
| Chi | Bảng riêng / bản nháp có thể lưu | Thêm việc thật, chỉ rõ điều còn thiếu để mời sau | Không hiển thị là đã chia sẻ hoặc vượt quyền mời |
| Dũng | Câu hỏi ngắn có thể bỏ qua; nếu bỏ qua thì mẫu trung tính | Tự chọn nhu cầu hoặc thử mẫu | Không gán chắc nhu cầu, tự nhập dữ liệu hoặc gửi lời mời |

Khi Bình đổi sang dữ liệu thật, giữ lựa chọn cần thiết, tạo vùng dữ liệu thật có xác nhận và lưu đường đi hiện tại; không tính những việc mẫu đã sửa như việc thật. Cách này theo sát điều Bình muốn làm lúc này thay vì buộc đi hết luồng khám phá cũ.

### Bài 2

- **AC1:** Given tệp có một dòng trống tiêu đề, When xem trước, Then đánh dấu dòng lỗi, nêu cách sửa, cho chọn nhập riêng bốn dòng hợp lệ nhưng chỉ lưu sau xác nhận. Chưa xác nhận nghĩa là chưa có giá trị thật.
- **AC2:** Given chỉ ánh xạ cột đã lưu, When Mai đăng nhập lại, Then phục hồi ánh xạ và thông báo “Đã lưu ánh xạ cột, chưa nhập công việc; hãy chọn lại tệp”, không hứa phục hồi nội dung tệp chưa lưu. Cách này tránh tạo cảm giác đã có dữ liệu trong hệ thống.
- **AC3:** Given một yêu cầu nhập đã xác nhận nhưng phản hồi bị mất, When thử lại, Then dùng mã thao tác ổn định để tra kết quả hoặc chống thực thi trùng; chỉ báo thành công khi biết công việc đã lưu. Nếu lần trước chưa lưu, cho gửi lại an toàn; nếu đã lưu thì mở kết quả cũ.

Bước tạo giá trị tiếp theo là chọn lại tệp, xác minh bản xem trước rồi chủ động nhập các dòng hợp lệ hoặc sửa dòng lỗi và nhập đủ. Không ghi mốc thành công ở lúc xem trước, lỗi xác thực hay mất phản hồi chưa biết kết quả. Nếu các việc lưu còn thiếu người phụ trách theo định nghĩa giá trị đã đặt, cần hoàn tất phần đó trước khi ghi mốc giá trị thật.

### Bài 3

- Khám phá: `24 / 120 = 20%`.
- Sẵn sàng: `48 / 80 = 60%`.
- Toàn bộ: `(24 + 48) / 200 = 36%`; không lấy trung bình đơn giản 20% và 60% vì quy mô hai nhóm khác nhau.

Không cộng tương tác mẫu với giá trị thật: hai tập có thể giao nhau, và dùng mẫu chưa chứng minh ứng dụng vào công việc. Bảng không chứng minh onboarding gây ra khác biệt, cũng không cho biết kích hoạt hay giữ chân. Nên tìm hiểu nhóm khám phá đang so sánh sản phẩm, thiếu dữ liệu hay gặp bước chuyển từ mẫu sang thật khó dùng; cần bằng chứng về nguyên nhân trước khi chọn giải pháp. Tỷ lệ thấp hơn không tự có nghĩa nhóm này phải bị thúc ép làm thật.

### Bài 4

**Kích hoạt:** A là `50 / 250 = 20%`; B là `75 / 250 = 30%`. B tăng `10 điểm phần trăm`, tương đương `(30% - 20%) / 20% = 50%` tương đối. Không được gọi là tăng 50 điểm phần trăm.

**Giữ chân:** A là `30 / 250 = 12%`; B là `25 / 250 = 10%`. Chênh lệch quan sát là giảm hai điểm phần trăm. Chỉ nhìn bảng này chưa đủ kết luận mức giảm phản ánh tác động thật thay vì biến động ngẫu nhiên.

**Yêu cầu hỗ trợ:** A là `10 / 250 = 4%`; B là `25 / 250 = 10%`. Mức tăng sáu điểm phần trăm đã vượt ngưỡng tạm dừng mở rộng được đặt trước.

**Quyết định:** chưa triển khai rộng. Kiểm tra tính đúng của sự kiện và cách phân nhóm; áp dụng quy tắc tạm dừng mở rộng; điều tra loại yêu cầu hỗ trợ và lý do không quay lại. Việc chỉ số chính tốt hơn không loại bỏ tổn hại đã quan sát ở chỉ số bảo vệ. Bảng cũng không đủ để khẳng định lợi ích kích hoạt đã có độ chắc chắn thống kê mong muốn.

Hai giả thuyết có thể kiểm chứng:

- Người dùng chuẩn bị được bảng nhưng hiểu nhầm trạng thái chia sẻ, dẫn đến phải nhờ hỗ trợ khi bắt đầu làm việc cùng nhau.
- Luồng mới tạo hoạt động trong tuần đầu nhưng chưa giúp nhóm xây một cách phối hợp hữu ích, nên hoạt động không tiếp tục sang tuần sau.

Để kiểm chứng giả thuyết thứ nhất, có thể phân loại yêu cầu hỗ trợ liên quan trạng thái chia sẻ, rồi quan sát người dùng có đúng hoàn cảnh giải thích ai đang thấy bảng và điều gì xảy ra khi gửi lời mời. Nếu bằng chứng xác nhận, thử phần xem trước quyền và trạng thái chia sẻ rõ hơn ở đúng bước đó. Trước hết kiểm tra khả năng hiểu; sau đó đo lại tác động với cùng tiêu chí kích hoạt, giữ chân và hỗ trợ. Không mặc định giải pháp này sẽ sửa được toàn bộ vấn đề.

</details>

<details>
<summary>Đáp án bảy câu hỏi tự kiểm tra</summary>

1. **Nhu cầu** là kết quả muốn đạt trong hoàn cảnh cụ thể; **sẵn sàng** là ý định và điều kiện có thể bắt đầu lúc này như dữ liệu, quyền, thời gian hoặc niềm tin. Điều kiện thay đổi nên một nhãn cố định dễ đưa người quay lại vào sai luồng.
2. Hoàn tất chỉ mô tả bước giao diện, còn kích hoạt cần hành vi áp dụng giá trị cốt lõi theo định nghĩa đã kiểm chứng. Tự đóng tour hoặc thao tác trên mẫu có thể tăng hoàn tất mà không giải quyết công việc thật.
3. Thêm khi câu trả lời thực sự thay đổi bước tiếp theo hoặc hỗ trợ cần thiết, không có tín hiệu chủ động tốt hơn và có cách bỏ qua / sửa. Hỏi chỉ để có hồ sơ tạo công sức và thu thập dữ liệu chưa chứng minh cần thiết.
4. Lựa chọn ban đầu cho biết nhóm xuất phát, lựa chọn hiện tại phục vụ trải nghiệm đúng lúc, còn phân nhóm thử nghiệm xác định nhóm phân tích tác động chính. Ghi đè mọi thứ theo đường đi cuối có thể biến hành vi do thử nghiệm tạo ra thành tiêu chí chọn mẫu gây thiên lệch.
5. Nếu nhiều người gặp khó không đạt giá trị, họ bị loại khỏi trung vị của người thành công. Thời gian đó có thể ngắn hơn dù toàn bộ trải nghiệm tệ hơn; phải kèm tỷ lệ đạt trên mẫu số đủ điều kiện và cách xử lý người chưa đạt.
6. Thành viên cùng không gian ảnh hưởng lẫn nhau và cần trải nghiệm nhất quán, nên phân nhóm riêng từng người có thể làm lẫn tác động. Một người tham gia nhiều không gian vẫn có thể truyền kinh nghiệm giữa các nhóm; cần nhận diện nhiễu này khi thiết kế và diễn giải.
7. Giữ tiến trình đã lưu, cho xem mẫu hoặc làm bước thủ công an toàn, cho chọn / đổi nhu cầu về sau và giải thích giới hạn. Không tự cấp quyền, gửi lời mời hay mất dữ liệu chỉ vì thiếu câu trả lời hoặc bộ phân nhánh lỗi.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ công việc và nhu cầu của từng nhóm; không dùng chức danh hay nguồn quảng cáo làm bằng chứng duy nhất.
- [ ] Mỗi câu hỏi phân nhánh có hành động tiếp theo khác biệt và có cách bỏ qua hoặc sửa lựa chọn.
- [ ] Người đang khám phá nhận dữ liệu mẫu có nhãn; thao tác mẫu không đi vào chỉ số giá trị thật hoặc kích hoạt.
- [ ] Người thiếu quyền / dữ liệu có lối tiếp tục phù hợp, thông báo rõ phần đã lưu và kiểm thử quay lại đúng chỗ.
- [ ] Đổi đường đi hoặc phân nhánh bị lỗi không xóa dữ liệu thật và không tự thực hiện tác động bên ngoài.
- [ ] Mời thành viên và cấp quyền có giải thích, xác nhận chủ động và kiểm tra quyền tại thời điểm thực hiện.
- [ ] Mỗi lỗi nhập hoặc lưu có cách khắc phục; thử lại không tạo bản ghi hoặc sự kiện thành công trùng.
- [ ] Luồng chính và các nhánh lỗi được kiểm thử nhãn, bàn phím / công nghệ hỗ trợ và bản địa hóa phù hợp nền tảng.
- [ ] Chốt đơn vị, mẫu số, mốc bắt đầu, cửa sổ và phiên bản định nghĩa; chỉ so nhóm đủ thời gian quan sát.
- [ ] Kiểm tra sự kiện thực nhận, tách mẫu / thật, giữ lựa chọn ban đầu / hiện tại và không thu nội dung công việc vào phân tích.
- [ ] Phiếu thử nghiệm có phân nhóm phù hợp, chỉ số chính, giữ chân, chỉ số bảo vệ và quy tắc dừng đặt trước.
- [ ] Có chủ sở hữu triển khai, hướng dẫn cho hỗ trợ, phương án quay về luồng ổn định và lịch đánh giá nhóm đăng ký mới.

## Tổng kết để áp dụng

Onboarding hiệu quả bắt đầu từ một kết quả người dùng muốn đạt và những điều họ đã hoặc chưa sẵn sàng làm. PM cần biến hiểu biết đó thành đường đi rõ ràng, ít yêu cầu thừa, có hỗ trợ đúng lúc và cho phép thay đổi lựa chọn.

Trước khi đề xuất một thay đổi, hãy tự trả lời:

- Nhóm nào đang gặp rào cản gì, và bằng chứng về nguyên nhân là gì?
- Giá trị đầu tiên của nhóm đó là gì; có tách minh họa với sử dụng thật không?
- Nhánh mới thay đổi hành động nào, vì sao hành động đó giúp tiến tới giá trị?
- Nếu người dùng chưa sẵn sàng hoặc chọn nhầm, họ tiếp tục bằng cách nào?
- Đơn vị, mẫu số và cửa sổ đo đã thống nhất chưa?
- Kết quả nào sẽ khiến đội triển khai, điều chỉnh hoặc dừng mở rộng?

Mục tiêu cuối cùng là giúp nhiều người phù hợp nhận được giá trị thật và tiếp tục sử dụng vì công việc của họ được giải quyết tốt hơn, không phải khiến mọi người đi hết cùng một chuỗi màn hình.

## Tài liệu tham khảo

- [GOV.UK Service Manual](https://www.gov.uk/service-manual) — Tra cứu các phần nghiên cứu nhu cầu người dùng, thiết kế dịch vụ và đo lường thành công; dùng để kiểm tra onboarding có giúp hoàn thành công việc thực thay vì chỉ hoàn tất biểu mẫu.
- [Amplitude Documentation](https://amplitude.com/docs) — Tra cứu phân tích phễu, nhóm người dùng và giữ chân; dùng để xây phép đo theo đường đi, cửa sổ quan sát và hành vi giá trị của onboarding.
- [W3C WAI: Understanding WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/) — Tra cứu hướng dẫn về nhận diện lỗi, nhãn / chỉ dẫn, điều hướng bàn phím và hỗ trợ nhất quán; dùng để nghiệm thu khả năng tiếp cận ở các nhánh onboarding, không chỉ luồng thành công.

Các nguồn là tài liệu phương pháp và công cụ để tra cứu thêm; tên sản phẩm ViệcNhóm, các ngưỡng kích hoạt và toàn bộ số liệu minh họa không phải khuyến nghị hay kết quả do các nguồn này công bố.
