# Đánh giá mức độ phức tạp mà người dùng phải tự xử lý

Trong một tổ chức phát triển phần mềm, lập trình viên thường phải hoàn thành nhiều công việc bên cạnh việc viết mã: tìm tài liệu, chọn công nghệ, tạo repository, xin quyền truy cập, cấp môi trường, cấu hình pipeline, kết nối secrets, triển khai và thiết lập giám sát. Mỗi công việc riêng lẻ có thể không quá khó, nhưng khi chúng nằm rải rác trong nhiều công cụ và quy trình, người phát triển phải tự ghi nhớ, điều phối và xử lý một lượng lớn chi tiết.

Đánh giá mức độ phức tạp mà người dùng phải tự xử lý là cách nhìn hành trình phát triển từ góc độ người thực hiện. Mục tiêu là xác định phần công sức, kiến thức, quyết định và phối hợp mà lập trình viên phải gánh để hoàn thành một nhiệm vụ. Đây là đầu vào quan trọng khi thiết kế Internal Developer Platform (IDP): nền tảng cần giúp người dùng hoàn thành công việc với ít ma sát hơn, đồng thời vẫn giữ các quyết định nghiệp vụ và trách nhiệm cần thiết ở đúng nơi.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, việc đánh giá này giúp đội ngũ platform engineering hiểu nơi nào nên cung cấp service catalog, template, self-service API, lộ trình chuẩn và chính sách bảo vệ. Nó cũng giúp kiểm tra xem những năng lực đó có thật sự làm công việc dễ hơn hay chỉ tạo thêm một lớp giao diện.

## Mức độ phức tạp được nhìn từ công việc của người dùng

Mức độ phức tạp không chỉ là số lượng thành phần kỹ thuật bên dưới hệ thống. Một quy trình có thể sử dụng nhiều dịch vụ hạ tầng nhưng vẫn dễ thực hiện nếu người dùng chỉ cần khai báo một vài thông tin rõ ràng và nhận được kết quả có thể dự đoán. Ngược lại, một công việc nhỏ cũng có thể trở nên khó khăn nếu người dùng phải tìm nhiều tài liệu, đoán lựa chọn phù hợp, chuyển qua lại giữa các công cụ và chờ nhiều nhóm phản hồi.

Có thể phân biệt hai nguồn phức tạp:

- **Phức tạp vốn có:** đến từ yêu cầu thực tế của công việc, chẳng hạn chọn mô hình dữ liệu, xác định mức độ sẵn sàng, bảo vệ dữ liệu nhạy cảm hoặc tuân thủ quy định. Những quyết định này cần được hiểu và xử lý bởi người có trách nhiệm.
- **Phức tạp phát sinh:** đến từ cách tổ chức công cụ và quy trình, chẳng hạn thông tin phân tán, cấu hình lặp lại, biểu mẫu không nhất quán, quyền truy cập khó xin hoặc lỗi không có hướng dẫn khắc phục.

IDP hướng đến giảm phần phức tạp phát sinh bằng cách cung cấp mặc định tốt, quy trình thống nhất và khả năng tự phục vụ. Nền tảng cũng có thể hướng dẫn người dùng đưa ra những quyết định quan trọng, nhưng không nên che giấu các quyết định có ảnh hưởng đến kiến trúc, dữ liệu hoặc trách nhiệm vận hành.

Một cách diễn đạt hữu ích là: hãy đánh giá công việc mà lập trình viên phải tự hoàn thành để đi từ ý định đến kết quả, thay vì chỉ đánh giá số tính năng mà portal đang cung cấp.

## Những nguồn phức tạp thường gặp

Mức độ phức tạp thường xuất hiện ở nhiều điểm trong cùng một hành trình. Các nguồn dưới đây có thể được quan sát và ghi nhận riêng:

| Nguồn phức tạp | Biểu hiện trong công việc | Tác động đến người dùng |
|---|---|---|
| Khó tìm thông tin | Tài liệu nằm ở nhiều nơi, thiếu ví dụ hoặc không rõ phiên bản nào còn đúng | Tốn thời gian tìm kiếm, dễ làm theo hướng dẫn lỗi thời |
| Chuyển đổi ngữ cảnh | Phải dùng nhiều portal, CLI, ticket, repository và console khác nhau | Mất tập trung, phải ghi nhớ trạng thái giữa các công cụ |
| Quá nhiều quyết định | Người dùng phải tự chọn runtime, cấu hình mạng, loại tài nguyên, pipeline hoặc cách triển khai mà thiếu hướng dẫn | Tăng tải nhận thức và nguy cơ chọn sai |
| Kiến thức ngầm | Quy trình chỉ được truyền miệng hoặc phụ thuộc vào kinh nghiệm của một vài cá nhân | Người mới khó hoàn thành công việc độc lập |
| Phối hợp và chờ đợi | Phải gửi yêu cầu cho nhiều nhóm hoặc chờ phê duyệt theo chuỗi | Kéo dài thời gian hoàn thành dù thời gian thao tác thực tế ngắn |
| Thao tác lặp lại | Sao chép cấu hình, điền lại thông tin, tạo tài nguyên theo cách thủ công | Tăng công sức và sai sót do con người |
| Khó xử lý lỗi | Thông báo không chỉ ra nguyên nhân, trạng thái tài nguyên không rõ hoặc phải dọn dẹp thủ công | Tốn thời gian khôi phục và làm giảm niềm tin vào nền tảng |
| Thiếu rõ ràng về trách nhiệm | Không biết ai sở hữu dịch vụ, ai xử lý sự cố hoặc cần liên hệ ở đâu | Chậm xử lý vấn đề và dễ bỏ sót trách nhiệm vận hành |

Các nguồn này có liên hệ với nhau. Ví dụ, tài liệu thiếu rõ ràng có thể khiến người dùng chọn sai cấu hình; lựa chọn sai tạo ra lỗi triển khai; lỗi không có hướng dẫn khiến người dùng phải mở ticket và chờ nhóm khác xử lý. Vì vậy, khi đánh giá một hành trình, cần ghi lại cả nguyên nhân ban đầu lẫn công sức phát sinh ở các bước sau.

## Vì sao cần đánh giá từ góc nhìn người dùng?

Một nền tảng có thể hoạt động ổn định nhưng vẫn khó sử dụng. Pipeline có thể hoàn tất thành công, trong khi lập trình viên đã mất nhiều giờ tìm tài liệu, xin quyền và sửa cấu hình trước khi chạy pipeline. Nếu chỉ đo độ sẵn sàng của hệ thống hoặc số lần pipeline chạy thành công, đội nền tảng sẽ bỏ qua phần lớn ma sát trong hành trình.

Việc đánh giá mức độ phức tạp giúp đội ngũ:

- Xác định bước nào gây chậm trễ hoặc khiến người dùng cần hỗ trợ.
- Phân biệt vấn đề do thiếu năng lực nền tảng với vấn đề do tài liệu hoặc quy trình chưa rõ.
- Quyết định nên xây dựng template, API, tự động hóa hay cải thiện hướng dẫn.
- Nhận diện khác biệt giữa người mới, người có kinh nghiệm và các nhóm có yêu cầu đặc thù.
- Thiết lập đường cơ sở để so sánh trải nghiệm trước và sau khi cải tiến IDP.

Cần nhớ rằng một quy trình dễ với kỹ sư đã quen hệ thống có thể rất khó với người mới. Vì vậy, đánh giá chỉ dựa trên ý kiến của nhóm platform engineering hoặc một vài người dùng thành thạo thường không phản ánh đúng trải nghiệm chung.

## Phương pháp đánh giá một hành trình phát triển

### 1. Chọn một công việc cụ thể

Bắt đầu bằng một công việc có điểm đầu và điểm kết thúc rõ ràng. Ví dụ:

- Tạo một dịch vụ API mới và triển khai lần đầu.
- Yêu cầu môi trường kiểm thử cho một nhánh tính năng.
- Cấp quyền truy cập vào một tài nguyên dùng chung.
- Phát hành một phiên bản dịch vụ.
- Tìm chủ sở hữu và phụ thuộc của một dịch vụ đang vận hành.

Không nên bắt đầu bằng câu hỏi quá rộng như “developer portal có dễ dùng không?”. Hãy xác định nhiệm vụ thực tế mà người dùng muốn hoàn thành, điều kiện bắt đầu và kết quả được xem là thành công.

### 2. Quan sát người dùng thực hiện công việc

Kết hợp quan sát theo nhiệm vụ, phỏng vấn ngắn và dữ liệu từ hệ thống. Hãy để người dùng thực hiện công việc theo cách họ vẫn làm, sau đó ghi lại những gì xảy ra:

- Họ tìm hướng dẫn ở đâu?
- Họ phải mở những công cụ nào?
- Họ cần biết hoặc quyết định điều gì?
- Họ phải chờ ai hoặc chờ hệ thống nào?
- Bước nào cần thao tác lặp lại?
- Khi gặp lỗi, họ biết cách tiếp tục hay phải nhờ hỗ trợ?

Nên quan sát người dùng ở nhiều mức kinh nghiệm. Người mới giúp phát hiện kiến thức ngầm và hướng dẫn còn thiếu; người có kinh nghiệm giúp nhận diện các thao tác lặp lại, đường vòng và cách làm không chính thức đã hình thành theo thời gian.

### 3. Vẽ lại các bước thực tế

Ghi lại hành trình từ lúc người dùng có nhu cầu đến khi công việc hoàn tất. Với mỗi bước, lưu các thông tin: mục tiêu, công cụ sử dụng, dữ liệu đầu vào, quyết định cần đưa ra, thời gian thao tác, thời gian chờ, lỗi gặp phải và bên chịu trách nhiệm.

Ví dụ, hành trình tạo dịch vụ mới có thể gồm:

~~~mermaid
flowchart TD
    A["Xác định nhu cầu tạo dịch vụ"] --> B["Tìm tài liệu và template"]
    B --> C["Chọn cấu hình và khai báo thông tin"]
    C --> D["Tạo repository và cấp quyền"]
    D --> E["Cấp môi trường và tài nguyên"]
    E --> F["Thiết lập pipeline và secrets"]
    F --> G["Triển khai lần đầu"]
    G --> H["Thiết lập log, metrics và cảnh báo"]
    H --> I["Bàn giao vào vận hành"]
~~~

Sơ đồ này mô tả một hành trình tham khảo. Thứ tự và số bước thực tế phụ thuộc vào kiến trúc, chính sách và cách tổ chức của từng doanh nghiệp. Khi quan sát, cần ghi lại cả các bước ngoài luồng như gửi tin nhắn hỏi đồng nghiệp, mở ticket bổ sung hoặc sửa cấu hình bằng tay.

### 4. Đo các khía cạnh của độ phức tạp

Không có một con số duy nhất phản ánh đầy đủ trải nghiệm. Nên theo dõi nhiều khía cạnh để hiểu nguồn gốc vấn đề:

| Khía cạnh | Cách ghi nhận | Ý nghĩa |
|---|---|---|
| Công sức chủ động | Tổng thời gian người dùng trực tiếp tìm hiểu, nhập liệu, cấu hình và sửa lỗi | Phản ánh thời gian thực sự phải bỏ ra |
| Thời gian chờ | Thời gian chờ cấp quyền, phê duyệt, cấp tài nguyên hoặc phản hồi | Cho thấy điểm nghẽn phối hợp và tự động hóa |
| Chuyển đổi ngữ cảnh | Số công cụ hoặc giao diện khác nhau phải sử dụng trong một nhiệm vụ | Phản ánh mức độ phân tán của trải nghiệm |
| Số bước và bàn giao | Số bước người dùng phải tự thực hiện và số lần chuyển trách nhiệm | Cho thấy quy trình có nhiều điểm phụ thuộc hay không |
| Quyết định và kiến thức cần có | Số lựa chọn quan trọng, mức độ khó hiểu và kiến thức tiên quyết | Phản ánh tải nhận thức và kiến thức ngầm |
| Lỗi và phục hồi | Số lần thử lại, lỗi phải nhờ hỗ trợ và thời gian khôi phục | Phản ánh khả năng tự xử lý khi quy trình thất bại |
| Mức độ tự phục vụ | Tỷ lệ nhiệm vụ hoàn tất mà không cần người vận hành can thiệp thủ công | Cho thấy người dùng có thể tự hoàn thành công việc đến đâu |

Cần phân biệt thời gian chủ động và thời gian theo lịch. Ví dụ, lập trình viên có thể chỉ mất 20 phút điền yêu cầu nhưng phải chờ hai ngày để được cấp môi trường. Nếu chỉ đo thời gian thao tác, tổ chức sẽ không thấy được nút thắt thực tế.

Với các nhiệm vụ có bước chạy song song, không nên đơn giản cộng mọi khoảng thời gian thành thời gian chờ. Hãy ghi nhận mốc bắt đầu, kết thúc và các khoảng chờ riêng để tránh đếm trùng.

### 5. Dùng thang đánh giá để so sánh

Ngoài số liệu thời gian và sự kiện, đội nền tảng có thể dùng thang đánh giá từ 1 đến 5 cho từng khía cạnh. Thang này giúp các nhóm thảo luận nhất quán về mức độ phức tạp:

| Điểm | Mô tả chung | Ví dụ |
|---|---|---|
| 1 – Thấp | Có hướng dẫn rõ, mặc định phù hợp, ít bước và không cần phối hợp ngoài luồng | Chọn template, nhập tên dịch vụ và nhận repository đã cấu hình |
| 2 – Khá thấp | Có một vài lựa chọn hoặc thao tác bổ sung nhưng người dùng tự hoàn thành được | Chọn môi trường và xác nhận một số tham số |
| 3 – Trung bình | Cần kiến thức chuyên môn, chuyển qua vài công cụ hoặc chờ một bước xác nhận | Tự cấu hình pipeline theo hướng dẫn và chờ phê duyệt quyền |
| 4 – Cao | Nhiều lựa chọn khó, nhiều lần bàn giao hoặc thường phải nhờ người khác xử lý | Tạo môi trường qua nhiều ticket và sửa cấu hình theo phản hồi |
| 5 – Rất cao | Quy trình thiếu rõ ràng, phụ thuộc kiến thức ngầm, lỗi khó phục hồi và cần nhiều can thiệp | Tự ghép nhiều hệ thống, tìm người có kinh nghiệm và dọn dẹp tài nguyên lỗi bằng tay |

Có thể chấm riêng từng khía cạnh như kiến thức, chuyển đổi công cụ, phối hợp, thao tác thủ công và phục hồi lỗi. Không nên cộng các điểm thành một chỉ số tổng hợp nếu chưa thống nhất trọng số và chưa kiểm tra xem chỉ số đó có phản ánh đúng trải nghiệm. Một điểm trung bình thấp có thể che giấu một bước rủi ro rất cao.

## Ví dụ: đánh giá hành trình tạo một dịch vụ API

Giả sử một nhóm cần tạo dịch vụ API mới. Trong quy trình hiện tại, lập trình viên phải tìm tài liệu khởi tạo dự án, hỏi xem nên dùng runtime nào, tự tạo repository, gửi yêu cầu cấp quyền, xin môi trường, cấu hình pipeline và thiết lập giám sát.

Khi quan sát hành trình, đội nền tảng có thể phát hiện:

| Bước | Khó khăn người dùng phải xử lý | Nguồn phức tạp |
|---|---|---|
| Tìm cách khởi tạo | Hướng dẫn nằm ở nhiều trang, một số ví dụ đã cũ | Khó tìm thông tin, kiến thức ngầm |
| Chọn cấu hình | Không rõ runtime, tài nguyên và mẫu pipeline nào phù hợp | Quá nhiều quyết định |
| Tạo repository và quyền | Phải gửi yêu cầu đến hai nhóm khác nhau | Bàn giao và chờ đợi |
| Cấp môi trường | Điền lại tên dịch vụ và thông tin nhóm trong nhiều biểu mẫu | Thao tác lặp lại |
| Cấu hình pipeline | Sao chép YAML từ một dịch vụ khác rồi tự sửa | Thao tác thủ công, nguy cơ lỗi |
| Triển khai và giám sát | Lỗi thiếu quyền không chỉ rõ nguyên nhân; log chưa được kết nối | Khó phục hồi, thiếu hướng dẫn |

Kết quả này cho thấy vấn đề không nằm ở một công cụ đơn lẻ. Người dùng phải tự kết nối nhiều quy trình và tự ghi nhớ thông tin giữa chúng. Một portal chỉ tập hợp các liên kết đến những công cụ đó có thể giúp việc tìm kiếm thuận tiện hơn, nhưng chưa giảm được phần lớn công việc phải tự xử lý.

Một lộ trình chuẩn của IDP có thể thay đổi hành trình như sau:

1. Người dùng chọn template API từ service catalog và đọc rõ runtime, cấu hình mặc định cùng nhóm sở hữu.
2. Người dùng nhập tên dịch vụ, nhóm, môi trường và các thông tin cần thiết một lần.
3. Workflow xác thực quyền, kiểm tra chính sách và giải thích những trường dữ liệu chưa hợp lệ.
4. Hệ thống tạo repository, cấu hình pipeline, yêu cầu hoặc cấp tài nguyên và kết nối các năng lực vận hành.
5. Người dùng theo dõi trạng thái từng bước, nhận thông báo khi cần phê duyệt và biết cách xử lý khi một bước thất bại.
6. Khi dịch vụ sẵn sàng, thông tin chủ sở hữu, repository, môi trường và tài liệu được đăng ký trong catalog.

So sánh trước và sau cần dựa trên cùng một nhiệm vụ và nhóm người dùng tương đương. Có thể kiểm tra thời gian đến lần triển khai đầu tiên, số lần chuyển công cụ, số yêu cầu hỗ trợ, tỷ lệ hoàn tất không cần can thiệp và số lần thử lại. Nếu các chỉ số giảm trong khi người dùng vẫn hiểu trạng thái và kiểm soát được các quyết định cần thiết, IDP đã giảm được ma sát trong hành trình.

## Chuyển kết quả đánh giá thành cải tiến IDP

Sau khi thu thập dữ liệu, hãy liên kết từng vấn đề với năng lực nền tảng có thể giải quyết nó. Một số hướng cải tiến thường gặp:

| Phát hiện | Hướng cải tiến phù hợp |
|---|---|
| Người dùng không biết dịch vụ nào tồn tại hoặc ai sở hữu | Bổ sung service catalog với thông tin chủ sở hữu, phụ thuộc và tài liệu đáng tin cậy |
| Người dùng mất thời gian tìm cách khởi tạo | Cung cấp template có mô tả, ví dụ và phiên bản được bảo trì |
| Người dùng phải nhập cùng thông tin nhiều lần | Dùng self-service API và workflow chia sẻ dữ liệu giữa các bước |
| Người dùng phải tự phối hợp nhiều nhóm | Tích hợp các bước cấp phát và phê duyệt vào một quy trình có trạng thái rõ ràng |
| Người dùng thường chọn sai cấu hình | Đưa ra mặc định an toàn, lựa chọn có hướng dẫn và kiểm tra sớm |
| Người dùng khó hiểu hoặc phục hồi lỗi | Cải thiện thông báo lỗi, xác thực đầu vào, khả năng thử lại và dọn dẹp tài nguyên |
| Người dùng không biết cách vận hành dịch vụ sau triển khai | Đưa thông tin về log, metrics, cảnh báo, tài liệu và trách nhiệm vào lộ trình chuẩn |

Không phải vấn đề nào cũng cần một tính năng mới. Có trường hợp chỉ cần hợp nhất tài liệu, sửa hướng dẫn, làm rõ quyền sở hữu hoặc loại bỏ một bước phê duyệt không còn cần thiết. Đội platform engineering nên chọn giải pháp dựa trên nguyên nhân được quan sát, không dựa trên giả định rằng mọi ma sát đều cần thêm phần mềm.

Khi cần sắp xếp ưu tiên, có thể xem xét bốn yếu tố: tần suất công việc, số người bị ảnh hưởng, mức độ cản trở hoặc rủi ro và khả năng cải thiện. Một bước gây khó cho hầu hết lập trình viên mỗi tuần có thể đáng ưu tiên hơn một tình huống hiếm gặp dù tình huống đó phức tạp hơn. Những bước liên quan đến bảo mật hoặc dữ liệu nhạy cảm vẫn cần được đánh giá theo mức độ rủi ro, ngay cả khi tần suất thấp.

## Theo dõi xem độ phức tạp có thực sự giảm hay không

Sau khi triển khai cải tiến, cần đo lại cùng hành trình với cách thu thập tương đương. Một số chỉ số hữu ích gồm:

| Chỉ số | Cách hiểu |
|---|---|
| Time to first deploy | Thời gian từ lúc bắt đầu tạo dịch vụ đến lần triển khai đầu tiên thành công |
| Tỷ lệ hoàn tất self-service | Tỷ lệ yêu cầu hoàn thành đầu cuối mà không cần người vận hành thực hiện thủ công |
| Tỷ lệ thành công ngay lần đầu | Tỷ lệ nhiệm vụ hoàn tất mà không phải thử lại hoặc nhờ sửa cấu hình |
| Số lần can thiệp thủ công | Số lần người dùng phải nhờ nhóm nền tảng hoặc nhóm khác xử lý |
| Thời gian phục hồi | Thời gian từ khi phát sinh lỗi đến khi người dùng tiếp tục được công việc |
| Số lần chuyển đổi công cụ | Số lần người dùng phải chuyển giữa các hệ thống trong một nhiệm vụ |
| Yêu cầu hỗ trợ trên mỗi nhiệm vụ | Số ticket hoặc yêu cầu trợ giúp phát sinh trong quá trình hoàn thành công việc |
| Phản hồi về trải nghiệm | Mức độ rõ ràng của bước tiếp theo, mức tự tin khi thao tác và mức công sức cảm nhận |

Một khảo sát ngắn sau nhiệm vụ có thể hỏi người dùng liệu họ có biết bước tiếp theo là gì, có hiểu thông báo lỗi hay không và có cần nhờ người khác hỗ trợ không. Phản hồi định tính giúp giải thích vì sao một chỉ số tăng hoặc giảm.

Không nên dùng số lượt truy cập portal hoặc số lượng template làm bằng chứng duy nhất cho việc giảm phức tạp. Người dùng có thể truy cập portal thường xuyên nhưng vẫn phải mở ticket và tự cấu hình nhiều hệ thống. Tương tự, tỷ lệ tự phục vụ cao chưa chắc là tín hiệu tốt nếu quy trình che giấu lỗi hoặc đẩy trách nhiệm vận hành sang người dùng mà không cung cấp công cụ cần thiết.

Nên phân tích chỉ số theo loại nhiệm vụ, mức kinh nghiệm và nhóm sử dụng. Nếu thời gian hoàn thành của người có kinh nghiệm giảm nhưng người mới vẫn cần nhiều hỗ trợ, tài liệu và hướng dẫn trong lộ trình có thể chưa đủ tốt.

## Những sai lầm cần tránh khi đánh giá

- **Chỉ đếm số lần nhấp hoặc số màn hình:** ít thao tác chưa chắc đồng nghĩa với ít suy nghĩ hoặc ít rủi ro. Một biểu mẫu ngắn nhưng có nhiều lựa chọn khó hiểu vẫn tạo tải nhận thức lớn.
- **Coi mọi quyết định là ma sát:** một số quyết định thuộc trách nhiệm của nhóm phát triển và cần được giữ lại. IDP nên giúp người dùng hiểu lựa chọn, cung cấp mặc định phù hợp và làm rõ hệ quả.
- **Chỉ hỏi người dùng có hài lòng không:** cảm nhận quan trọng nhưng cần được đối chiếu với thời gian, lỗi, bước chờ và hành vi thực tế.
- **Đánh giá bằng người dùng thành thạo:** người dùng lâu năm có thể đã quen với đường vòng và không còn nhận ra chúng là vấn đề.
- **Tự động hóa nhưng không minh bạch:** workflow chạy ngầm mà không hiển thị trạng thái, quyền hạn hoặc cách phục hồi có thể khiến người dùng mất khả năng kiểm soát.
- **Chuyển toàn bộ công việc sang nhóm nền tảng:** nếu IDP làm cho đội platform phải xử lý mọi yêu cầu thủ công, nút thắt chỉ chuyển vị trí thay vì được giải quyết.
- **Dùng một lộ trình cứng cho mọi trường hợp:** chuẩn hóa cần có cơ chế xử lý ngoại lệ và phản hồi để lộ trình phát triển theo nhu cầu thực tế.

## Kết luận

Đánh giá mức độ phức tạp mà người dùng phải tự xử lý là việc quan sát toàn bộ công việc từ ý định đến kết quả, ghi nhận công sức chủ động, thời gian chờ, số lần chuyển đổi ngữ cảnh, quyết định, bàn giao và chi phí phục hồi lỗi. Cách đánh giá này cho thấy những phần việc mà công cụ và quy trình hiện tại đang buộc lập trình viên tự kết nối.

Với Internal Developer Platform, kết quả đánh giá là cơ sở để chọn đúng vấn đề cần giải quyết bằng service catalog, template, self-service API, workflow và guardrails. Một nền tảng tốt giúp người phát triển tập trung vào quyết định và logic sản phẩm, giảm thao tác nền tảng lặp lại, hiểu trạng thái công việc và tự xử lý được những vấn đề phổ biến. Việc đo lại hành trình sau mỗi cải tiến giúp đội platform engineering biết trải nghiệm có thực sự đơn giản hơn và tiếp tục phát triển IDP như một sản phẩm nội bộ.

