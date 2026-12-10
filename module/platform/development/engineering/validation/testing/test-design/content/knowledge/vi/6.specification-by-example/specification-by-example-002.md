# Phối hợp góc nhìn nghiệp vụ, phát triển và kiểm thử

Một yêu cầu có thể được hiểu khác nhau bởi người làm nghiệp vụ, người phát triển và người kiểm thử. Người làm nghiệp vụ nghĩ đến chính sách và kết quả người dùng cần; người phát triển nghĩ đến dữ liệu, trạng thái và cách xử lý; người kiểm thử tìm các điều kiện biên, ngoại lệ và cách chứng minh hành vi. Nếu mỗi bên làm việc riêng rồi mới ghép kết quả, các giả định khác nhau thường chỉ lộ ra khi kiểm thử hoặc khi sản phẩm đã được đưa vào sử dụng.

**Đặc tả bằng ví dụ (Specification by Example)** là cách làm rõ yêu cầu bằng những ví dụ cụ thể thể hiện quy tắc và kết quả mong đợi. Các ví dụ được xây dựng thông qua trao đổi giữa người hiểu nghiệp vụ, người phát triển và người kiểm thử. Chúng tạo ra cách hiểu chung về hành vi, giúp phát hiện điểm mơ hồ trước khi triển khai và có thể trở thành cơ sở cho kiểm thử chấp nhận hoặc đặc tả có thể thực thi.

Giá trị của cách tiếp cận này nằm ở chất lượng cuộc trao đổi và độ chính xác của ví dụ. Một bảng dữ liệu dài hoặc một tập test case được viết sau khi yêu cầu đã hoàn tất không tự động trở thành đặc tả bằng ví dụ. Ví dụ phải giải thích được quy tắc, làm rõ quyết định và được các bên liên quan xác nhận.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích đặc tả bằng ví dụ và vai trò của cộng tác giữa nghiệp vụ, phát triển và kiểm thử.
- Chuyển yêu cầu chung thành quy tắc và ví dụ cụ thể có kết quả mong đợi.
- Tổ chức buổi trao đổi theo hướng làm rõ hành vi thay vì tranh luận giải pháp kỹ thuật.
- Dùng cách diễn đạt Given - When - Then và bảng ví dụ khi phù hợp.
- Nhận diện trường hợp điển hình, ngoại lệ, giá trị biên và câu hỏi chưa được giải quyết.
- Chuyển ví dụ đã thống nhất thành test case hoặc kiểm thử chấp nhận có thể tự động hóa.
- Duy trì đặc tả, test và yêu cầu nhất quán khi nghiệp vụ thay đổi.

## 1. Đặc tả bằng ví dụ là gì?

Đặc tả bằng ví dụ là phương pháp khám phá và mô tả hành vi hệ thống thông qua các ví dụ cụ thể được các bên cùng xây dựng. Mỗi ví dụ cho biết một tình huống đầu vào hoặc trạng thái ban đầu, hành động được thực hiện và kết quả mong đợi. Tập hợp ví dụ phải làm rõ các quy tắc quan trọng của chức năng.

Ví dụ, yêu cầu “người học có thể ghi danh khi đủ điều kiện” chưa đủ để kiểm thử. Các bên cần làm rõ:

- Điều kiện nào được xem là đủ điều kiện?
- Khóa học phải còn chỗ hay có thể nhận vào danh sách chờ?
- Người học đã ghi danh rồi có thể gửi yêu cầu lần nữa không?
- Điều gì xảy ra nếu khóa học đã đóng?
- Khi bị từ chối, hệ thống có tạo bản ghi, giữ chỗ hoặc gửi thông báo không?

Một ví dụ cụ thể giúp trả lời một phần các câu hỏi đó:

| Trạng thái ban đầu | Hành động | Kết quả mong đợi |
|---|---|---|
| Người học đã hoàn thành các điều kiện tiên quyết; khóa học còn 2 chỗ; đăng ký đang mở | Người học gửi yêu cầu ghi danh | Tạo một bản ghi ghi danh ở trạng thái Chờ xác nhận và giảm số chỗ còn lại còn 1 |

Ví dụ này cụ thể hơn câu yêu cầu chung, nhưng vẫn chưa mô tả hết chức năng. Cần thêm ví dụ cho người học thiếu điều kiện, khóa học hết chỗ, đăng ký đã đóng và yêu cầu lặp.

### 1.1. Ví dụ khác với dữ liệu thử ngẫu nhiên

Một tập dữ liệu chỉ có ý nghĩa khi nó minh họa một quy tắc hoặc một quyết định. Ví dụ:

- Dữ liệu ngẫu nhiên: tên người học, mã khóa học và một số lượng chỗ bất kỳ.
- Ví dụ đặc tả: khi khóa học còn đúng một chỗ và hai yêu cầu ghi danh đến đồng thời, tổng số ghi danh không được vượt sức chứa.

Ví dụ thứ hai thể hiện một quy tắc về tính nhất quán và cạnh tranh tài nguyên. Nó gợi ra điều kiện thiết lập, hành động cần kích hoạt và kết quả có thể quan sát.

Một ví dụ tốt thường:

- Có mục đích rõ ràng, gắn với một quy tắc hoặc câu hỏi nghiệp vụ.
- Dùng dữ liệu cụ thể, đủ để các bên hiểu cùng một tình huống.
- Nêu kết quả mong đợi có thể quan sát hoặc xác minh.
- Không chứa giả định chưa được xác nhận.
- Bổ sung thông tin mới hoặc kiểm tra một khía cạnh quan trọng của quy tắc.

### 1.2. Đặc tả, ví dụ và kiểm thử

Ba thành phần có quan hệ với nhau:

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Quy tắc nghiệp vụ | Hệ thống phải tuân theo nguyên tắc nào? | Chỉ người học đã hoàn thành môn tiên quyết mới được ghi danh |
| Ví dụ | Quy tắc đó áp dụng ra sao trong một tình huống cụ thể? | Người học đã hoàn thành môn A được ghi danh vào môn B nếu còn chỗ |
| Kiểm thử | Làm thế nào chứng minh hệ thống thực hiện đúng ví dụ? | Thiết lập người học đã hoàn thành A, gửi yêu cầu B và xác minh bản ghi ghi danh được tạo |

Quy tắc diễn đạt phạm vi chung; ví dụ làm rõ cách áp dụng; test case biến ví dụ thành các bước có thể thực thi và bằng chứng. Không nên nhầm một ví dụ với toàn bộ quy tắc: một trường hợp thành công không chứng minh các trường hợp từ chối cũng đúng.

## 2. Vì sao cần phối hợp nghiệp vụ, phát triển và kiểm thử?

Đặc tả bằng ví dụ thường được xây dựng qua trao đổi của ba góc nhìn, đôi khi được gọi là Three Amigos:

| Vai trò | Đóng góp chính | Câu hỏi thường đặt ra |
|---|---|---|
| Nghiệp vụ hoặc chủ sở hữu sản phẩm | Mục tiêu, chính sách, ưu tiên, ngoại lệ và cách diễn giải quy tắc | Người dùng cần đạt kết quả gì? Trường hợp nào được phép hoặc bị từ chối? |
| Phát triển | Cách hệ thống biểu diễn dữ liệu, trạng thái, tích hợp và giới hạn kỹ thuật | Dữ liệu nào quyết định hành vi? Có tình huống đồng thời hoặc lỗi phụ thuộc nào? |
| Kiểm thử | Khả năng kiểm chứng, biến thể dữ liệu, giá trị biên, rủi ro và oracle | Làm sao phân biệt kết quả đúng và sai? Còn trường hợp nào chưa được xem xét? |

Ba vai trò cùng tham gia để tạo một cách hiểu thống nhất. Điều này không có nghĩa mọi quyết định nghiệp vụ phải do cả ba người biểu quyết. Chủ sở hữu nghiệp vụ vẫn chịu trách nhiệm xác nhận chính sách; người phát triển chịu trách nhiệm về giải pháp; người kiểm thử đưa ra bằng chứng và chỉ ra khoảng trống.

Nếu chỉ có người làm nghiệp vụ, ví dụ có thể bỏ sót lỗi dữ liệu, trạng thái và tích hợp. Nếu chỉ có người phát triển, nhóm có thể vô tình xem hành vi hiện tại của hệ thống là quy tắc nghiệp vụ. Nếu chỉ có người kiểm thử, các ví dụ có thể tập trung vào lỗi kỹ thuật mà chưa phản ánh đúng ưu tiên của người dùng. Sự phối hợp giúp các góc nhìn bổ sung cho nhau.

## 3. Chuẩn bị buổi trao đổi

Một buổi làm rõ hiệu quả bắt đầu từ một câu chuyện hoặc chức năng có phạm vi đủ nhỏ. Trước buổi trao đổi, người điều phối nên chuẩn bị:

- Mục tiêu người dùng và vấn đề cần giải quyết.
- Yêu cầu, tiêu chí chấp nhận, quy tắc và tài liệu liên quan đang có hiệu lực.
- Phạm vi chức năng và những phần nằm ngoài phạm vi.
- Dữ liệu hoặc ví dụ thực tế đã được ẩn thông tin nhạy cảm nếu cần.
- Người có quyền xác nhận quy tắc nghiệp vụ.
- Các câu hỏi, lỗi đã gặp hoặc giả định đang cần kiểm tra.

Không cần chuẩn bị sẵn toàn bộ test case. Mục tiêu của buổi trao đổi là khám phá quy tắc và thống nhất ví dụ trước khi quyết định cách triển khai kiểm thử.

### 3.1. Chọn phạm vi vừa đủ

Nếu một câu chuyện chứa nhiều quyết định độc lập, hãy chia thành các phần nhỏ. Ví dụ, “quản lý ghi danh khóa học” có thể bao gồm:

- Kiểm tra điều kiện tiên quyết.
- Kiểm tra thời gian mở đăng ký.
- Kiểm tra sức chứa.
- Xử lý ghi danh lặp.
- Xử lý danh sách chờ.
- Hủy ghi danh và giải phóng chỗ.

Mỗi phần có thể có quy tắc và ví dụ riêng, sau đó liên kết lại trong luồng tổng thể. Phạm vi quá rộng làm buổi trao đổi dễ trôi sang thiết kế kiến trúc hoặc các câu hỏi chưa cần giải quyết.

### 3.2. Xác định từ ngữ dùng chung

Các bên cần thống nhất thuật ngữ quan trọng trước khi viết ví dụ. Chẳng hạn:

- “Đăng ký” là gửi yêu cầu hay đã được ghi danh thành công?
- “Còn chỗ” tính cả chỗ đang được giữ tạm hay chỉ ghi danh đã xác nhận?
- “Hoàn thành môn tiên quyết” dựa trên trạng thái kết quả nào?
- “Danh sách chờ” có giữ thứ tự theo thời điểm yêu cầu không?

Một từ có thể mang ý nghĩa khác nhau trong nghiệp vụ và trong mã nguồn. Hãy ghi định nghĩa đã thống nhất trong đặc tả hoặc glossary để tránh mỗi người dùng một nghĩa.

## 4. Khám phá quy tắc và ví dụ cùng nhau

Một cách làm hữu ích là bắt đầu bằng câu chuyện người dùng, sau đó tìm các quy tắc và ví dụ minh họa. Người điều phối có thể hỏi:

1. Hành vi thành công thông thường là gì?
2. Điều kiện nào làm hành vi thay đổi?
3. Khi một điều kiện không đạt, hệ thống phải phản hồi thế nào?
4. Có giới hạn, ngưỡng hoặc thời điểm nào cần kiểm tra?
5. Nếu nhiều điều kiện cùng không đạt thì sao?
6. Có dữ liệu hoặc trạng thái nào phải giữ nguyên khi thất bại?
7. Điều gì xảy ra khi thao tác lặp, đến trễ hoặc đồng thời?
8. Kết quả nào người dùng hoặc hệ thống khác cần quan sát?

Không nhất thiết phải hỏi tất cả câu hỏi cho mọi chức năng. Hãy chọn câu hỏi phù hợp với quy tắc và rủi ro của phạm vi đang làm.

### 4.1. Example Mapping

Example Mapping là một kỹ thuật hỗ trợ cuộc trao đổi bằng cách nhóm thông tin thành bốn loại:

| Loại thẻ | Nội dung | Ví dụ cho ghi danh |
|---|---|---|
| Câu chuyện | Mục tiêu hoặc chức năng đang được làm rõ | Người học muốn ghi danh vào khóa học |
| Quy tắc | Các nguyên tắc chi phối hành vi | Chỉ ghi danh khi đăng ký đang mở và còn chỗ |
| Ví dụ | Tình huống cụ thể minh họa quy tắc | Còn 1 chỗ, người học đủ điều kiện, yêu cầu được chấp nhận |
| Câu hỏi | Điểm chưa rõ cần người có thẩm quyền trả lời | Nếu hai người cùng yêu cầu chỗ cuối thì ai được ghi danh? |

Có thể dùng giấy ghi chú, bảng trực tuyến hoặc tài liệu chung. Màu sắc chỉ là quy ước hỗ trợ nhận diện; điều quan trọng là phân biệt rõ quy tắc đã thống nhất, ví dụ minh họa và câu hỏi còn mở.

Một buổi Example Mapping thường diễn ra theo trình tự:

1. Đọc câu chuyện và thống nhất phạm vi.
2. Ghi các quy tắc đã biết.
3. Thêm ví dụ cụ thể cho từng quy tắc.
4. Ghi câu hỏi chưa có câu trả lời.
5. Xem có quy tắc nào chưa có ví dụ, ví dụ nào chưa gắn với quy tắc hoặc câu hỏi nào đang ngăn cản việc xác nhận hành vi.
6. Chốt người chịu trách nhiệm và thời điểm trả lời câu hỏi còn mở.

Nếu có quá nhiều quy tắc hoặc câu hỏi, câu chuyện có thể quá lớn hoặc yêu cầu chưa đủ rõ. Khi đó nên chia nhỏ hoặc làm rõ nguồn nghiệp vụ trước khi chuyển sang triển khai.

### 4.2. Bắt đầu từ ví dụ thành công rồi mở rộng

Một trình tự thường hữu ích:

- Chọn một ví dụ thành công đơn giản để thống nhất luồng chính.
- Thay đổi từng điều kiện để xem kết quả thay đổi thế nào.
- Thử giá trị ở giới hạn hoặc ngay sát giới hạn.
- Thử đầu vào thiếu, sai hoặc trạng thái không hợp lệ.
- Thử hai hoặc nhiều điều kiện cùng không đạt.
- Xem xét thao tác lặp, timeout, đồng thời và tác dụng phụ nếu liên quan.

Thay đổi từng yếu tố giúp các bên hiểu nguyên nhân của kết quả. Sau đó có thể kết hợp các yếu tố để khám phá tương tác phức tạp.

## 5. Ví dụ xuyên suốt: đặc tả chức năng ghi danh khóa học

Giả sử một nền tảng học trực tuyến có chức năng cho người học ghi danh vào khóa học. Nhóm nghiệp vụ, phát triển và kiểm thử cùng thống nhất các quy tắc minh họa:

- **ENROLL-01:** Người học phải đăng nhập và hoàn thành các môn tiên quyết của khóa học.
- **ENROLL-02:** Chỉ nhận yêu cầu trong thời gian đăng ký đang mở.
- **ENROLL-03:** Khi còn chỗ, yêu cầu hợp lệ tạo một bản ghi ghi danh ở trạng thái Đã ghi danh.
- **ENROLL-04:** Khi hết chỗ, yêu cầu hợp lệ được đưa vào danh sách chờ nếu khóa học cho phép danh sách chờ; nếu không, hệ thống từ chối.
- **ENROLL-05:** Một người học không được có hai bản ghi ghi danh đang hoạt động cho cùng một khóa học.

Các quy tắc trên là giả định của ví dụ. Trong dự án thật, nhóm phải lấy ngưỡng, trạng thái, chính sách và phản hồi từ nguồn đã được chủ sở hữu nghiệp vụ xác nhận.

### 5.1. Xây dựng các ví dụ cụ thể

| Mã ví dụ | Điều kiện | Hành động | Kết quả mong đợi |
|---|---|---|---|
| EX-01 | Đã đăng nhập; đã hoàn thành môn tiên quyết; đăng ký đang mở; còn chỗ | Gửi yêu cầu ghi danh | Tạo một bản ghi Đã ghi danh; giảm số chỗ đúng 1 |
| EX-02 | Chưa đăng nhập; khóa học đang mở, còn chỗ; điều kiện tiên quyết đã hoàn thành | Gửi yêu cầu ghi danh | Từ chối yêu cầu và yêu cầu người học xác thực; không tạo ghi danh |
| EX-03 | Đã đăng nhập; chưa hoàn thành môn tiên quyết; đăng ký đang mở và còn chỗ | Gửi yêu cầu ghi danh | Từ chối với lý do chưa đủ điều kiện; không giữ chỗ |
| EX-04 | Đã đăng nhập; đã hoàn thành môn tiên quyết; đăng ký đã đóng | Gửi yêu cầu ghi danh | Từ chối vì hết thời gian đăng ký |
| EX-05 | Đủ điều kiện; đăng ký mở; không còn chỗ; danh sách chờ được bật | Gửi yêu cầu ghi danh | Tạo một mục trong danh sách chờ; không tạo ghi danh đã xác nhận |
| EX-06 | Đủ điều kiện; đăng ký mở; không còn chỗ; danh sách chờ bị tắt | Gửi yêu cầu ghi danh | Từ chối vì khóa học đã đủ chỗ |
| EX-07 | Đã đăng nhập; đã hoàn thành môn tiên quyết; đăng ký đang mở; người học đã có ghi danh đang hoạt động | Gửi lại yêu cầu ghi danh | Không tạo bản ghi hoạt động thứ hai; trả kết quả đã ghi danh hoặc lỗi trùng theo hợp đồng |

Những ví dụ này cho thấy cùng một hành động gửi yêu cầu có thể dẫn đến các kết quả khác nhau tùy điều kiện. Chúng cũng giúp nhóm xác định các tác dụng phụ cần kiểm tra: không giữ chỗ khi bị từ chối, không tạo ghi danh trùng và không đồng thời tạo mục danh sách chờ với bản ghi Đã ghi danh nếu quy tắc không cho phép.

### 5.2. Tìm câu hỏi còn mở

Trong buổi trao đổi, nhóm có thể phát hiện các câu hỏi:

- Nếu hai người học cùng gửi yêu cầu khi chỉ còn một chỗ, quy tắc xác định người được nhận là gì?
- Nếu đăng ký đóng trong lúc yêu cầu đang được xử lý, dùng thời điểm nhận yêu cầu hay thời điểm ghi dữ liệu để quyết định?
- Nếu người học đã ghi danh nhưng bản ghi đang ở trạng thái Chờ thanh toán, yêu cầu lặp được xử lý ra sao?
- Khi một người học hoàn thành môn tiên quyết sau khi gửi yêu cầu, hệ thống có tự đánh giá lại hay không?
- Danh sách chờ có giới hạn số lượng và có thứ tự ưu tiên không?

Không tự chọn câu trả lời dựa trên cách triển khai hiện tại. Ghi câu hỏi, người cần xác nhận và thời điểm cần có quyết định. Những câu hỏi ảnh hưởng đến test oracle hoặc tính đúng đắn của dữ liệu phải được giải quyết trước khi coi đặc tả là hoàn chỉnh.

## 6. Diễn đạt ví dụ bằng Given - When - Then

Given - When - Then là cách viết tình huống theo ba phần:

- **Given (Cho trước):** trạng thái ban đầu và tiền điều kiện.
- **When (Khi):** hành động hoặc sự kiện kích hoạt.
- **Then (Thì):** kết quả quan sát được.

Cấu trúc này giúp người đọc hiểu bối cảnh trước khi xem hành động và kết quả. Một tình huống có thể có nhiều điều kiện Given và nhiều khẳng định Then, nhưng nên giữ phạm vi đủ rõ để người đọc hiểu nó đang xác minh điều gì.

Ví dụ người học đủ điều kiện ghi danh:

    Scenario: Người học đủ điều kiện ghi danh khi còn chỗ
      Given người học đã đăng nhập
      And người học đã hoàn thành các môn tiên quyết
      And khóa học đang mở đăng ký
      And khóa học còn 2 chỗ
      When người học gửi yêu cầu ghi danh
      Then hệ thống tạo một bản ghi ghi danh ở trạng thái Đã ghi danh
      And số chỗ còn lại là 1

Ví dụ bị từ chối:

    Scenario: Từ chối ghi danh khi chưa hoàn thành môn tiên quyết
      Given người học đã đăng nhập
      And người học chưa hoàn thành môn tiên quyết
      And khóa học đang mở đăng ký và còn chỗ
      When người học gửi yêu cầu ghi danh
      Then hệ thống từ chối với lý do chưa đủ điều kiện
      And không tạo bản ghi ghi danh
      And số chỗ còn lại không thay đổi

Phần Then nên mô tả hành vi nghiệp vụ có thể quan sát, không mô tả chi tiết nội bộ như tên hàm, tên lớp hoặc câu lệnh SQL. Các chi tiết đó có thể nằm trong bước triển khai automation hoặc tài liệu kỹ thuật riêng.

### 6.1. Scenario Outline và bảng Examples

Khi cùng một quy tắc cần kiểm tra với nhiều dữ liệu, có thể dùng Scenario Outline và bảng Examples. Các hàng dữ liệu thay thế giá trị tham số trong cùng một kịch bản.

Ví dụ kiểm tra số chỗ:

    Scenario Outline: Xử lý yêu cầu khi sức chứa thay đổi
      Given khóa học còn <so_cho> chỗ
      And người học đã đáp ứng điều kiện ghi danh
      When người học yêu cầu ghi danh <so_yeu_cau> chỗ
      Then kết quả là <ket_qua>

      Examples:
        | so_cho | so_yeu_cau | ket_qua |
        | 3      | 1          | Chấp nhận |
        | 1      | 1          | Chấp nhận |
        | 0      | 1          | Danh sách chờ hoặc từ chối theo chính sách |

Hàng cuối trong ví dụ vẫn chứa kết quả chưa được xác định duy nhất vì chính sách danh sách chờ có thể bật hoặc tắt. Không nên đưa một kỳ vọng mơ hồ như vậy vào bộ kiểm thử thực thi. Cần tách thành hai kịch bản hoặc thêm cột điều kiện danh sách chờ để mỗi hàng xác định được một kết quả duy nhất.

Ví dụ đã làm rõ:

    Scenario Outline: Xử lý khi khóa học hết chỗ
      Given khóa học không còn chỗ
      And danh sách chờ được đặt là <danh_sach_cho>
      And người học đã đáp ứng điều kiện ghi danh
      When người học gửi yêu cầu ghi danh
      Then kết quả là <ket_qua>

      Examples:
        | danh_sach_cho | ket_qua |
        | bật            | Tạo mục danh sách chờ |
        | tắt            | Từ chối vì đủ sức chứa |

Scenario Outline hữu ích khi các hàng có cùng cấu trúc và cùng quy tắc. Nếu mỗi hàng cần tiền điều kiện, hành động hoặc kết quả rất khác nhau, nên tách thành các Scenario riêng để tránh che khuất ý nghĩa.

## 7. Từ ví dụ đã thống nhất đến test case

Ví dụ chỉ trở thành cơ sở kiểm thử đáng tin cậy khi có thể thiết lập đầu vào và quan sát kết quả. Với mỗi ví dụ, người thiết kế cần bổ sung:

- Mã ví dụ và mã quy tắc nguồn.
- Tiền điều kiện, dữ liệu và trạng thái ban đầu.
- Hành động hoặc bước thực hiện.
- Kết quả mong đợi cụ thể.
- Oracle hoặc nguồn quan sát.
- Môi trường và dữ liệu phụ thuộc nếu cần.
- Bằng chứng thực thi và trạng thái kết quả.

Ví dụ EX-03 có thể chuyển thành test case:

| Trường | Nội dung |
|---|---|
| Mã test case | TC-ENR-003 |
| Mục tiêu | Xác minh người học thiếu môn tiên quyết bị từ chối ghi danh |
| Tiền điều kiện | Người học đã đăng nhập; môn tiên quyết chưa hoàn thành; khóa học đang mở và còn chỗ |
| Dữ liệu | learner_id, course_id dành riêng cho test |
| Bước thực hiện | Gửi yêu cầu ghi danh vào khóa học |
| Kết quả mong đợi | Trả lỗi chưa đủ điều kiện; không tạo bản ghi ghi danh; số chỗ không đổi |
| Oracle | Phản hồi API, trạng thái ghi danh và số chỗ trước/sau |
| Truy vết | ENROLL-01, EX-03 |

Một ví dụ có thể tạo ra nhiều test case nếu cần kiểm tra thêm giá trị biên, vai trò, giao diện hoặc các cấp tích hợp. Ngược lại, một test case có thể xác minh nhiều ví dụ liên quan nếu kết quả và truy vết vẫn rõ ràng.

### 7.1. Chọn ví dụ để có độ bao phủ có ý nghĩa

Không cần liệt kê mọi giá trị có thể có. Hãy chọn ví dụ dựa trên cấu trúc quy tắc:

- Ví dụ điển hình cho luồng thành công.
- Ví dụ cho mỗi điều kiện từ chối.
- Ví dụ ở ngay dưới, đúng tại và ngay trên ngưỡng.
- Ví dụ cho tổ hợp nhiều điều kiện.
- Ví dụ cho trạng thái hoặc chuyển đổi không hợp lệ.
- Ví dụ cho yêu cầu lặp, thông điệp lặp hoặc thao tác đồng thời khi liên quan.
- Ví dụ cho tác dụng phụ phải vắng mặt.

Có thể kết hợp phân lớp tương đương, giá trị biên, bảng quyết định và mô hình trạng thái để phát hiện những ví dụ cần có. Mức bao phủ cần được chọn theo rủi ro và mục tiêu kiểm thử của chức năng.

## 8. Từ đặc tả bằng ví dụ đến kiểm thử tự động

Khi ví dụ có cấu trúc rõ, nhóm có thể tự động hóa một phần hoặc toàn bộ việc kiểm tra. Một đặc tả có thể thực thi thường liên kết:

1. Quy tắc và ví dụ được thống nhất.
2. Kịch bản Given - When - Then hoặc bảng dữ liệu.
3. Step definition hoặc mã kiểm thử ánh xạ từng bước với hành động của hệ thống.
4. Fixture và dữ liệu cần thiết.
5. Oracle kiểm tra kết quả thực tế.
6. Báo cáo chạy và liên kết đến nguồn yêu cầu.

Ví dụ Gherkin có thể được thực thi qua công cụ BDD khi dự án đã thiết lập step definitions. Tuy nhiên, cú pháp Gherkin tự nó không làm cho một đặc tả trở thành kiểm thử tự động. Cần có mã liên kết bước, môi trường, dữ liệu và cơ chế xác minh kết quả.

### 8.1. Chọn mức tự động hóa phù hợp

| Loại ví dụ | Cách kiểm tra phù hợp |
|---|---|
| Quy tắc tính toán đơn giản | Unit test hoặc test thành phần |
| Hành vi API và mã lỗi | API test hoặc contract test |
| Tương tác nhiều dịch vụ | Integration test |
| Hành trình người dùng | UI hoặc end-to-end test |
| Hiệu năng hoặc tải | Kiểm thử phi chức năng với ngưỡng đo cụ thể |
| Câu hỏi nghiệp vụ chưa được xác nhận | Chưa tự động hóa thành kỳ vọng chính thức; cần quyết định trước |

Không nên tự động hóa mọi ví dụ ở giao diện. Một quy tắc có thể được kiểm tra nhanh và ổn định hơn ở cấp thành phần hoặc API, trong khi một số luồng cần test đầu cuối để xác minh trải nghiệm người dùng. Cùng một quy tắc có thể được kiểm tra ở nhiều cấp với mục tiêu khác nhau.

### 8.2. Tránh đặc tả gắn chặt với giao diện hoặc triển khai

Một ví dụ nên mô tả hành vi nghiệp vụ:

- Tốt: “Người học bị từ chối vì chưa hoàn thành môn tiên quyết.”
- Quá chi tiết cho đặc tả nghiệp vụ: “Nhấn nút màu xanh tại tọa độ X rồi chờ hàm EnrollmentService.validatePrerequisite trả false.”

Chi tiết thao tác giao diện có thể cần trong automation UI, nhưng không nên thay thế quy tắc nghiệp vụ. Khi giao diện đổi, đặc tả vẫn có thể đúng và test ở cấp khác không cần thay đổi.

## 9. Quản lý câu hỏi, giả định và bất đồng

Không phải mọi cuộc trao đổi đều kết thúc bằng một quy tắc rõ ràng. Có thể xuất hiện:

- **Câu hỏi chưa trả lời:** nguồn chưa xác định hành vi.
- **Giả định tạm thời:** nhóm cần tiếp tục công việc nhưng chưa có xác nhận chính thức.
- **Mâu thuẫn giữa nguồn:** yêu cầu, hợp đồng hoặc mô hình đưa ra kết quả khác nhau.
- **Bất đồng về giải pháp:** các bên hiểu cùng một quy tắc nhưng đề xuất cách triển khai khác nhau.

Hãy ghi lại nội dung, tác động đến test oracle, người chịu trách nhiệm và thời điểm cần quyết định. Phân biệt câu hỏi nghiệp vụ với lựa chọn kỹ thuật. Ví dụ, “người học có được vào danh sách chờ không?” là câu hỏi nghiệp vụ; “dùng queue nào để xử lý yêu cầu?” là câu hỏi kỹ thuật.

Không biến giả định thành ví dụ đã được xác nhận. Nếu một giả định được dùng tạm, phải đánh dấu rõ và cập nhật test khi có quyết định chính thức. Nếu hai nguồn mâu thuẫn, cần tìm nguồn chuẩn theo quy trình quản lý yêu cầu hoặc yêu cầu chủ sở hữu quyết định.

### 9.1. Khi nào một đặc tả đủ rõ để phát triển và kiểm thử?

Có thể dùng các dấu hiệu sau:

- Quy tắc chính có mô tả và chủ sở hữu xác nhận.
- Mỗi quy tắc quan trọng có ít nhất một ví dụ cụ thể.
- Các nhánh từ chối và ngoại lệ quan trọng đã được xem xét.
- Giá trị biên, thời điểm và trạng thái liên quan đã rõ.
- Kết quả mong đợi có thể quan sát hoặc đo lường.
- Câu hỏi còn mở có người chịu trách nhiệm và không che khuất quyết định quan trọng.
- Các ví dụ không mâu thuẫn với yêu cầu, hợp đồng hoặc mô hình khác.

Đây là tiêu chí rà soát, không phải điều kiện máy móc cho mọi câu chuyện. Một câu chuyện nhỏ có thể chỉ cần vài ví dụ; một luồng tài chính hoặc phân quyền có thể cần phân tích sâu hơn.

## 10. Duy trì đặc tả bằng ví dụ như tài liệu sống

Đặc tả bằng ví dụ cần được cập nhật cùng sản phẩm. Khi quy tắc thay đổi, nhóm cần:

1. Xác định mã quy tắc và ví dụ bị ảnh hưởng.
2. Cập nhật ví dụ và kết quả mong đợi theo quyết định đã xác nhận.
3. Cập nhật test case, dữ liệu, step definitions hoặc oracle liên quan.
4. Chạy lại kiểm thử hồi quy phù hợp.
5. Lưu phiên bản, người xác nhận và bằng chứng thực thi.

Nếu ví dụ tự động hóa được duy trì cùng mã nguồn, chúng có thể trở thành một phần của kiểm tra hồi quy trong pipeline. Khi một ví dụ thất bại, nhóm có thể biết quy tắc nào bị ảnh hưởng và trao đổi với đúng người phụ trách nghiệp vụ.

Tránh để tài liệu và test tách rời nhau. Nếu thay đổi chính sách nhưng chỉ cập nhật code, ví dụ cũ sẽ gây hiểu nhầm. Nếu chỉ cập nhật tài liệu mà không cập nhật test, bộ kiểm thử có thể tiếp tục xác minh hành vi đã lỗi thời.

### 10.1. Truy vết hai chiều

Một ma trận truy vết đơn giản:

| Mã quy tắc | Ví dụ | Test case | Bằng chứng |
|---|---|---|---|
| ENROLL-01 | EX-01, EX-02, EX-03 | TC-ENR-001 đến TC-ENR-003 | Kết quả API và trạng thái ghi danh |
| ENROLL-02 | EX-01, EX-04 | TC-ENR-001, TC-ENR-004 | Thời điểm yêu cầu và phản hồi |
| ENROLL-03 | EX-01 | TC-ENR-001 | Bản ghi ghi danh và số chỗ |
| ENROLL-04 | EX-05, EX-06 | TC-ENR-005, TC-ENR-006 | Danh sách chờ hoặc phản hồi từ chối |
| ENROLL-05 | EX-07 | TC-ENR-007 | Số bản ghi ghi danh đang hoạt động |

Truy vết từ quy tắc đến test giúp phát hiện quy tắc chưa được kiểm tra. Truy vết từ test về quy tắc giúp loại bỏ hoặc cập nhật test không còn căn cứ. Mỗi ví dụ nên có định danh ổn định để dễ tham chiếu trong tài liệu và báo cáo.

## 11. Những lỗi thường gặp khi áp dụng đặc tả bằng ví dụ

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ viết ví dụ thành công | Nhánh từ chối và ngoại lệ bị bỏ sót | Bổ sung ví dụ cho điều kiện không đạt, biên và lỗi |
| Ví dụ quá chung chung | Mỗi người diễn giải khác nhau | Dùng dữ liệu cụ thể và kết quả quan sát được |
| Ví dụ chứa nhiều quy tắc không liên quan | Khó biết yếu tố nào tạo ra kết quả | Tách ví dụ hoặc dùng bảng quyết định |
| Câu hỏi chưa trả lời bị bỏ qua | Test oracle dựa trên giả định | Ghi người chịu trách nhiệm và thời hạn quyết định |
| Dùng Gherkin như văn bản tự do | Kịch bản dài, khó hiểu và khó tự động hóa | Giữ Given là bối cảnh, When là hành động, Then là kết quả |
| Đặc tả mô tả chi tiết giao diện | Test dễ hỏng khi giao diện đổi | Mô tả quy tắc nghiệp vụ, giữ thao tác UI trong automation |
| Tự động hóa tất cả ở cấp giao diện | Chạy chậm, khó cô lập lỗi và dễ không ổn định | Chọn cấp kiểm thử phù hợp với từng quy tắc |
| Không cập nhật ví dụ khi yêu cầu đổi | Tài liệu và bộ kiểm thử lỗi thời | Duy trì truy vết và cập nhật cùng thay đổi |
| Xem một ví dụ là bao phủ toàn bộ quy tắc | Bỏ sót tổ hợp hoặc giá trị quan trọng | Dùng kỹ thuật thiết kế và đánh giá độ bao phủ |

## 12. Checklist cho buổi cộng tác và đặc tả

- [ ] Người tham gia có đủ góc nhìn nghiệp vụ, phát triển và kiểm thử.
- [ ] Câu chuyện, phạm vi và mục tiêu được thống nhất.
- [ ] Thuật ngữ quan trọng có định nghĩa chung.
- [ ] Các quy tắc được ghi riêng và có nguồn hoặc người xác nhận.
- [ ] Mỗi quy tắc quan trọng có ví dụ cụ thể.
- [ ] Có ví dụ cho luồng chính, từ chối, ngoại lệ và giá trị biên khi liên quan.
- [ ] Kết quả mong đợi có thể quan sát hoặc đo lường.
- [ ] Câu hỏi và giả định được ghi lại, có người chịu trách nhiệm.
- [ ] Ví dụ không mâu thuẫn với các quy tắc khác.
- [ ] Test case có liên kết với ví dụ và quy tắc nguồn.
- [ ] Cấp tự động hóa phù hợp với mục tiêu kiểm tra.
- [ ] Có cách cập nhật đặc tả và kiểm thử khi nghiệp vụ thay đổi.

## Kết luận

Đặc tả bằng ví dụ giúp nghiệp vụ, phát triển và kiểm thử cùng xây dựng cách hiểu rõ ràng về hành vi sản phẩm. Bắt đầu từ câu chuyện và quy tắc, các bên đưa ra ví dụ cụ thể, tìm ngoại lệ, làm rõ câu hỏi và thống nhất kết quả mong đợi. Những ví dụ có định danh và truy vết có thể chuyển thành test case hoặc kiểm thử chấp nhận, rồi được duy trì cùng yêu cầu và mã nguồn. Nhờ đó, nhóm phát hiện khác biệt trong cách hiểu sớm hơn và có bằng chứng rõ ràng hơn cho việc sản phẩm thực hiện đúng quy tắc nghiệp vụ.
