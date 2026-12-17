# Thiết kế chiến dịch tái kích hoạt và đánh giá hiệu quả tăng thêm

> **Trọng tâm bài học:** Thiết kế lời mời quay lại từ nhu cầu và rào cản của người dùng, rồi đo phần hành vi tạo giá trị tăng thêm so với nhóm đối chứng. **Nguyên tắc cốt lõi:** Không ghi công mọi lượt quay lại cho chiến dịch; chỉ mở rộng khi bằng chứng về tác động, độ bền, chi phí và chỉ số bảo vệ cùng hỗ trợ quyết định.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bất hoạt, rời bỏ và tái kích hoạt dựa trên nhịp nhu cầu của sản phẩm.
- Viết giả thuyết, điều kiện đủ tiêu chuẩn, giới hạn gửi và điều kiện thoát cho một chiến dịch cụ thể.
- Thiết kế nhóm đối chứng, đơn vị phân nhóm và cửa sổ đo để ước lượng tác động tăng thêm.
- Tính mức tăng tuyệt đối, mức tăng tương đối, số người tăng thêm và kinh tế chiến dịch khi hai nhóm khác kích thước.
- Kiểm tra sai lệch mẫu số, dữ liệu chưa trưởng thành và ngoại lệ liên lạc trước khi diễn giải kết quả.
- Viết quyết định mở rộng, giữ quy mô hoặc dừng thử nghiệm mà không vượt quá bằng chứng hiện có.

Một người quay lại sau khi nhận thông báo chưa chắc quay lại vì thông báo. Họ có thể vốn đã định dùng sản phẩm, vừa phát sinh nhu cầu mới hoặc bị ảnh hưởng bởi một thay đổi khác. Nếu đội sản phẩm ghi công toàn bộ số lượt quay lại cho chiến dịch, họ dễ đầu tư quá mức vào nhắc nhở và ưu đãi, trong khi bỏ qua nguyên nhân khiến người dùng rời đi.

Thiết kế tái kích hoạt trong quản lý sản phẩm cần giải đồng thời hai câu hỏi:

- **Vì sao người dùng nên quay lại lúc này?** Câu trả lời phải gắn với một vấn đề hoặc nhu cầu có thật, cùng giá trị sản phẩm hiện có thể cung cấp.
- **Điều gì thực sự thay đổi nhờ chiến dịch?** Câu trả lời cần một phép so sánh đáng tin cậy với điều có thể đã xảy ra nếu không chạy chiến dịch.

Bài học này nối việc xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và lập lộ trình với một quyết định cụ thể: có nên mở rộng một chương trình tái kích hoạt hay nên sửa sản phẩm trước.

## 1. Hiểu đúng trạng thái cần tái kích hoạt

### 1.1. Không dùng một ngưỡng bất hoạt cho mọi sản phẩm

**Tái kích hoạt** là giúp người đã ngừng hoặc giảm sử dụng quay lại thực hiện một hành vi tạo giá trị có ý nghĩa. Khái niệm này khác với thu hút khách hàng mới và cũng khác với nhắc một người đang dùng đều đặn tiếp tục sử dụng.

Ngưỡng bất hoạt cần dựa vào nhịp nhu cầu và hành vi cốt lõi:

| Loại sản phẩm | Hành vi có thể tạo giá trị | Cách suy nghĩ về bất hoạt |
|---|---|---|
| Công cụ cộng tác nhóm | Hoàn thành một công việc chung | Xem xét nhiều chu kỳ làm việc không còn hoạt động có giá trị |
| Ứng dụng học tập | Hoàn thành một buổi học phù hợp | Phân biệt bỏ một buổi với gián đoạn thói quen kéo dài |
| Dịch vụ đặt chuyến đi | Hoàn tất chuyến đi | Không có giao dịch hằng tuần chưa đủ để kết luận đã rời bỏ |
| Công cụ lập báo cáo theo kỳ | Tạo và sử dụng báo cáo | So sánh với chu kỳ báo cáo, không chỉ số ngày từ lần mở ứng dụng cuối |

Các mô tả trên là cách lập luận, không phải ngưỡng mặc định. Đội sản phẩm nên xem phân bố khoảng cách giữa các lần thực hiện hành vi cốt lõi, đặc điểm từng phân khúc và tín hiệu người dùng thực sự còn nhu cầu.

**Bất hoạt** thường là một trạng thái quan sát được. **Rời bỏ** là một kết luận hoặc định nghĩa kinh doanh, có thể khó xác nhận với sản phẩm không có hợp đồng. Không nên gọi mọi người không mở ứng dụng là khách hàng đã mất.

### 1.2. Tách tín hiệu khỏi nguyên nhân

Việc không sử dụng có thể xuất phát từ nhiều nguyên nhân:

- Đã hoàn thành nhu cầu và chưa có nhu cầu mới.
- Chưa đạt được giá trị ban đầu hoặc không biết bước tiếp theo.
- Gặp lỗi, khó đăng nhập, tốc độ chậm hoặc quy trình quá nhiều thao tác.
- Không thấy sản phẩm phù hợp với hoàn cảnh mới.
- Giá trị nhận được không tương xứng với chi phí.
- Quên một thói quen trước đây có ích.
- Đã chuyển sang giải pháp khác.

Dữ liệu sự kiện có thể chỉ ra người dùng dừng ở đâu, nhưng không tự chứng minh vì sao họ dừng. Kết hợp lịch sử sử dụng với phản hồi hỗ trợ, khảo sát ngắn hoặc phỏng vấn đúng nhóm giúp tránh giả định rằng mọi trường hợp đều cần mã giảm giá.

Không đưa suy đoán nhạy cảm về đời sống cá nhân vào nội dung nhắc lại. Chỉ dùng dữ liệu phù hợp với mục đích, quyền truy cập và lựa chọn của người dùng.

## 2. Chọn vấn đề đáng giải trước khi chọn kênh gửi

Một chiến dịch tốt bắt đầu bằng lý do quay lại, không bắt đầu bằng câu hỏi nên gửi email hay thông báo đẩy.

Có thể phân loại cơ hội theo hai chiều:

1. Người dùng còn nhu cầu mà sản phẩm phục vụ hay không?
2. Rào cản khiến họ dừng lại đã được giải quyết hay chưa?

| Tình huống | Hướng xử lý hợp lý | Điều cần tránh |
|---|---|---|
| Còn nhu cầu, từng gặp lỗi nay đã sửa | Mời thử lại đúng luồng đã cải thiện, có hỗ trợ khôi phục | Thông báo chung chung không chỉ ra điều đã thay đổi |
| Từng nhận giá trị, sau đó mất thói quen | Nhắc một việc nhỏ, dễ hoàn thành, sát mục tiêu cũ | Tạo áp lực hoặc làm người dùng thấy có lỗi |
| Chưa từng đạt giá trị đầu tiên | Đơn giản hóa khởi đầu, cung cấp hướng dẫn phù hợp | Xem đây là nhóm đã có thói quen để chỉ gửi lời nhắc |
| Còn nhu cầu nhưng không phù hợp về giá | Thử đề xuất giá trị hoặc lựa chọn sử dụng phù hợp | Giảm giá đại trà cho cả người vốn sẽ quay lại |
| Nhu cầu đã kết thúc | Tôn trọng trạng thái hiện tại; chỉ liên hệ khi có lý do phù hợp | Theo đuổi tần suất cao chỉ để tăng số lượt mở |

Nếu sản phẩm vẫn lỗi ở bước chính, gửi thêm lưu lượng vào luồng đó có thể làm mất niềm tin. Khi ấy, ưu tiên sửa vấn đề hoặc hoàn thiện trải nghiệm quay lại thường hợp lý hơn tăng ngân sách chiến dịch.

Một giả thuyết hữu ích có cấu trúc:

> Với **nhóm người dùng cụ thể**, việc đưa ra **giá trị hoặc hỗ trợ cụ thể** sẽ giúp họ vượt qua **rào cản được giả định**, từ đó tăng **hành vi tạo giá trị trong một cửa sổ đã định**, mà không làm xấu **chỉ số bảo vệ**.

Ví dụ giả lập:

> Với người từng hoàn thành ít nhất ba buổi học nhưng không có buổi học hoàn tất trong 28 ngày, lời mời tiếp tục bằng một buổi ôn ngắn phù hợp với phần đã học sẽ tăng tỷ lệ hoàn tất buổi học trong 14 ngày so với không có lời mời mới, đồng thời không làm tăng quá mức việc tắt liên lạc.

Con số 28 ngày và cửa sổ 14 ngày chỉ là giả định của ví dụ. Khi áp dụng, phải chọn lại dựa trên nhịp học thực tế và dữ liệu sản phẩm.

## 3. Định nghĩa tập đủ điều kiện và phân khúc có thể hành động

### 3.1. Đóng băng điều kiện trước can thiệp

Định nghĩa tập đủ điều kiện phải đủ rõ để hai người độc lập có thể chọn ra cùng một tập tại cùng thời điểm. Một đặc tả tối thiểu gồm:

- Đơn vị xét: cá nhân, tài khoản, tổ chức hay hộ gia đình.
- Hành vi được xem là sử dụng có giá trị.
- Khoảng thời gian không còn hành vi đó.
- Mức độ sử dụng trước khi bất hoạt.
- Tình trạng tài khoản và khả năng sử dụng sản phẩm hiện tại.
- Điều kiện được phép liên hệ và các lựa chọn từ chối liên lạc.
- Chiến dịch khác đang tác động và thời gian nghỉ giữa hai lần tái kích hoạt.

Đánh giá điều kiện tại thời điểm phân nhóm. Không loại người sau đó quay lại tự nhiên, không mở thư hoặc không nhận được thông báo ra khỏi phân tích chính. Các sự kiện ấy xảy ra sau can thiệp và có thể liên quan đến tác động đang muốn đo.

Nếu tuyển người liên tục, mỗi người cần có mốc vào thử nghiệm riêng, nhóm được giữ ổn định và cửa sổ theo dõi tính từ mốc đó. Không để một người đổi nhóm mỗi ngày vì tiếp tục thỏa điều kiện bất hoạt.

### 3.2. Chỉ chia phân khúc khi có quyết định khác nhau

Những chiều phân khúc thường hữu ích:

- Đã từng đạt giá trị cốt lõi hay chưa.
- Thời gian bất hoạt tương đối với nhịp sử dụng thông thường.
- Tác vụ hoặc mục tiêu từng theo đuổi.
- Rào cản đã được quan sát hoặc được người dùng xác nhận.
- Giá trị lịch sử, nhưng không đồng nhất giá trị lịch sử với khả năng bị thuyết phục.
- Kênh liên hệ mà người dùng đã cho phép.

Mỗi phân khúc nên dẫn tới một khác biệt có thể hành động: nội dung, trải nghiệm quay lại, thời điểm, ưu đãi hoặc quyết định không gửi. Chia quá nhỏ làm vận hành phức tạp và khó tích lũy đủ mẫu để đánh giá.

Người có xác suất quay lại cao chưa chắc là người đáng tác động nhất. Họ có thể quay lại dù không nhận chiến dịch. Về kinh tế, đội sản phẩm quan tâm đến nhóm có **khả năng thay đổi hành vi nhờ tác động**, đồng thời tạo giá trị sau khi trừ chi phí và ảnh hưởng bất lợi.

### 3.3. Những trường hợp cần loại khỏi luồng liên hệ

Ví dụ: người đã từ chối kênh đó, tài khoản đang xử lý sự cố nhạy cảm, người đã được chăm sóc qua một luồng khác hoặc người không còn sử dụng được tính năng đang quảng bá. Quy tắc loại trừ cần được phê duyệt trước khi phân nhóm và thực thi nhất quán.

Việc tôn trọng lựa chọn liên lạc vẫn tiếp tục sau phân nhóm. Nếu người dùng từ chối trong thử nghiệm, phải dừng gửi theo lựa chọn đó. Cách lưu và phân tích dữ liệu phải tuân theo quyền, chính sách và nghĩa vụ áp dụng; không lấy yêu cầu đo lường làm lý do giữ dữ liệu không còn được phép xử lý.

## 4. Thiết kế trọn trải nghiệm quay lại

### 4.1. Đề xuất giá trị phải cụ thể và đúng sự thật

Một thông điệp tái kích hoạt nên trả lời nhanh:

- Có việc gì đáng làm ngay lúc này?
- Việc đó liên quan thế nào đến nhu cầu của tôi?
- Tôi cần bỏ ra bao nhiêu công sức?
- Nhấn vào sẽ đưa tôi tới đâu?

Ví dụ cho sản phẩm học tập giả lập:

> Bạn có thể ôn lại phần đã học bằng một buổi ngắn. Mở bài ôn để tiếp tục từ nội dung gần nhất.

Chỉ sử dụng mô tả “ngắn” hoặc thời lượng cụ thể nếu trải nghiệm thực tế hỗ trợ điều đó. Không hứa dữ liệu vẫn còn, tiến độ được giữ hoặc tính năng đã sửa nếu chưa xác minh.

Tránh tạo khẩn cấp giả, gây lo lắng hoặc dùng thông điệp mập mờ để có thêm lượt nhấn. Những cách này có thể làm đẹp chỉ số đầu phễu nhưng làm xấu niềm tin và chất lượng quay lại.

### 4.2. Điểm đến quan trọng như nội dung gửi

Người dùng quay lại thường không nhớ cách sử dụng, có thể đã hết phiên đăng nhập hoặc dùng thiết bị khác. Luồng cần được kiểm tra từ đầu đến cuối:

1. Đường dẫn mở đúng nội dung, không chỉ đưa về trang chủ.
2. Nếu cần đăng nhập, sau đăng nhập vẫn trở về tác vụ đã hứa.
3. Tiến độ, quyền truy cập và trạng thái ưu đãi hiển thị rõ.
4. Có một hành động đầu tiên dễ hiểu, đủ nhỏ để hoàn thành.
5. Khi nội dung không còn tồn tại, có phương án thay thế phù hợp.
6. Khi hoàn thành hành vi mục tiêu, người dùng thoát khỏi chuỗi nhắc tái kích hoạt.

Nếu sửa đồng thời thông điệp và luồng quay lại, thử nghiệm đo tác động của **cả gói thay đổi**. Không thể kết luận riêng phần nào tạo tác động nếu thiết kế không tách chúng.

### 4.3. Dùng ưu đãi như một giả thuyết riêng

Ưu đãi có thể giảm rào cản, nhưng cũng có thể:

- Trả tiền cho người vốn sẽ quay lại.
- Dịch chuyển giao dịch từ kỳ sau về kỳ này.
- Thu hút lượt dùng một lần rồi lại rời đi.
- Dạy người dùng chờ giảm giá.
- Làm giảm biên lợi nhuận của hành vi vốn có.

Khi đủ mẫu, có thể thiết kế ba nhóm:

- Đối chứng: giữ trải nghiệm hiện tại, không thêm chiến dịch đang thử.
- Nhóm A: lời mời quay lại, không có ưu đãi.
- Nhóm B: lời mời tương tự, có ưu đãi.

So sánh A với đối chứng cho biết tác động của lời mời; so sánh B với A cho biết giá trị bổ sung của ưu đãi trong thiết kế đó. Cần dự kiến trước các phép so sánh và cách xử lý nhiều phép kiểm định. Không thêm nhiều nhánh khi quy mô mẫu chỉ đủ trả lời một câu hỏi.

## 5. Lập nhịp gửi và quy tắc dừng

Chiến dịch nên được quản lý như một luồng trạng thái thay vì một danh sách gửi cố định.

```mermaid
flowchart TD
    A["Chốt tập đủ điều kiện trước can thiệp"] --> B["Phân nhóm ngẫu nhiên và lưu nhóm ổn định"]
    B -->|Đối chứng| C["Không thêm chiến dịch đang thử"]
    B -->|Can thiệp| D{"Chưa đạt mục tiêu, còn quyền, còn hạn, dưới trần và luồng hợp lệ?"}
    D -->|Không| E["Dừng gửi, không đổi nhóm ban đầu"]
    D -->|Có| F["Gửi lời mời đến tác vụ tạo giá trị"]
    F --> G{"Đạt mục tiêu, từ chối hoặc gặp lỗi?"}
    G -->|Có| E
    G -->|Chưa| H{"Còn lượt và còn trong hạn?"}
    H -->|Có, chờ đủ khoảng| D
    H -->|Không| E
    C --> I["Đo cả hai nhóm đủ cửa sổ trong phạm vi dữ liệu được phép"]
    E --> I
    I --> J["Tính tác động, kinh tế và chỉ số bảo vệ rồi quyết định"]
```

Thoát chuỗi gửi và kết thúc quan sát là hai việc khác nhau: người đã hoàn thành tác vụ không cần nhận thêm lời mời, nhưng kết quả vẫn được ghi nhận theo nhóm ban đầu trong phạm vi xử lý dữ liệu được phép. Nhánh đối chứng không đi qua bước gửi của chiến dịch mới.

Các quy tắc vận hành nên được ghi trước khi chạy:

| Quy tắc | Câu hỏi phải trả lời |
|---|---|
| Điều kiện kích hoạt | Sự kiện hoặc lịch nào đưa người dùng vào luồng? |
| Tần suất | Tối đa bao nhiêu lượt trong khoảng nào, tính trên mọi kênh? |
| Chờ giữa các lượt | Bao lâu mới xem xét lượt tiếp theo? |
| Thoát khi thành công | Hành vi nào dừng ngay chuỗi nhắc? |
| Thoát vì lựa chọn người dùng | Từ chối hoặc thay đổi quyền được đồng bộ thế nào? |
| Thất bại kỹ thuật | Đường dẫn lỗi, quyền truy cập sai hoặc gửi lặp thì dừng ở đâu? |
| Tái gia nhập | Sau thời gian nghỉ nào mới được xét lại? |
| Trùng chiến dịch | Luồng nào được ưu tiên khi nhiều đội cùng muốn liên hệ? |

Không cần sử dụng mọi kênh. Kênh phù hợp là kênh có quyền sử dụng, phù hợp nội dung và cho trải nghiệm tốt. Giới hạn tần suất nên xét tổng tiếp xúc, không chỉ giới hạn riêng từng đội hoặc từng công cụ.

## 6. Chọn thiết kế đo lường tạo được đối chứng đáng tin

### 6.1. Thử nghiệm ngẫu nhiên với nhóm giữ lại

Cách trực tiếp để ước lượng hiệu quả tăng thêm là lấy tập đủ điều kiện rồi phân ngẫu nhiên thành nhóm can thiệp và nhóm đối chứng. Nhóm đối chứng là nhóm được giữ lại để đo điều sẽ xảy ra khi không có chiến dịch mới.

Điểm cần làm rõ là **đối chứng đang nhận gì**:

- Nếu đối chứng không có lời nhắc tái kích hoạt nào, kết quả trả lời câu hỏi thêm chiến dịch này so với không thêm lời nhắc.
- Nếu đối chứng vẫn nhận chương trình hiện tại, kết quả trả lời câu hỏi chương trình mới tốt hơn chương trình hiện tại bao nhiêu.

Thông báo thiết yếu, phục vụ giao dịch hoặc bảo vệ tài khoản không nên bị cắt chỉ để tạo nhóm đối chứng tiếp thị. Định nghĩa chính xác phần can thiệp nào khác nhau giữa hai nhóm.

Giữ thời điểm bắt đầu, cách ghi nhận hành vi và cửa sổ quan sát tương đương. Hai nhóm cần trải qua cùng bối cảnh mùa vụ và thay đổi sản phẩm, trừ khác biệt mà thử nghiệm chủ đích tạo ra.

### 6.2. Đơn vị phân nhóm phải phù hợp cách giá trị lan truyền

Nếu nhiều thành viên dùng chung một tài khoản hoặc ảnh hưởng lẫn nhau trong cùng tổ chức, phân nhóm từng người có thể làm nhóm đối chứng bị tác động gián tiếp. Có thể cần phân nhóm theo tài khoản hoặc tổ chức.

Khi phân nhóm theo cụm, phương pháp tính sai số và quy mô mẫu phải tính đến sự giống nhau giữa các thành viên trong cụm. Không xem hàng nghìn thành viên cùng một vài tổ chức như hàng nghìn quan sát độc lập.

Với nhiều thiết bị, cần định danh nhất quán trong phạm vi được phép để cùng một người không nhận hai chính sách khác nhau. Ghi lại các giới hạn đo lường còn tồn tại.

### 6.3. Phân tích theo nhóm được giao ban đầu

Phân tích chính nên theo nguyên tắc **intention-to-treat**, tức tính kết quả theo nhóm người dùng được phân vào lúc đầu, bất kể họ có nhận, mở hay nhấn thông điệp không.

Nguyên tắc này đo tác động của quyết định triển khai chính sách thực tế, bao gồm cả giới hạn giao nhận. Nó tránh việc chỉ chọn ra những người có vẻ phản hồi tốt sau can thiệp.

Các so sánh sau có thể dùng để chẩn đoán, nhưng không thay được ước lượng chính:

- Người mở thư so với người không mở.
- Người nhận được thông báo so với người không nhận được.
- Người dùng mã giảm giá so với người không dùng.
- Người quay lại trong chiến dịch so với người đã quay lại tháng trước.

Những nhóm ấy thường khác nhau sẵn về nhu cầu, khả năng truy cập và mức độ quan tâm. Chênh lệch quan sát không tự động là tác động của chiến dịch.

### 6.4. Khi chưa thể phân ngẫu nhiên

Có thể cân nhắc triển khai theo cụm hoặc theo đợt được phân ngẫu nhiên. Nếu chỉ có dữ liệu quan sát, so sánh với nhóm tương đồng và kiểm tra xu hướng trước can thiệp có thể cung cấp bằng chứng định hướng, nhưng vẫn phụ thuộc vào giả định về yếu tố gây nhiễu.

So sánh trước và sau đơn thuần thường trộn tác động chiến dịch với mùa vụ, thay đổi giá, thay đổi sản phẩm và nhu cầu tự phát. Báo cáo cần gọi đúng mức độ chắc chắn; không đặt tên “tăng thêm” cho mọi chênh lệch trước và sau.

## 7. Định nghĩa kết quả trước khi gửi

### 7.1. Chọn một chỉ số chính gắn với giá trị

Lượt gửi, tỷ lệ mở và lượt nhấn hữu ích cho vận hành phễu. Chúng không đủ để kết luận người dùng đã nhận lại giá trị.

Ví dụ đặc tả cho sản phẩm học tập giả lập:

- **Mốc 0:** thời điểm phân nhóm ngẫu nhiên.
- **Tái kích hoạt trong 14 ngày:** có ít nhất một buổi học hợp lệ được hoàn tất trong 14 ngày kể từ mốc 0.
- **Quay lại có chất lượng trong 28 ngày:** thỏa điều kiện tái kích hoạt nêu trên và có ít nhất một buổi học hợp lệ khác trong cửa sổ ngày 15–28.
- **Mẫu số cho cả hai tỷ lệ:** toàn bộ người dùng đủ điều kiện đã được phân vào từng nhóm, theo kế hoạch phân tích và các giới hạn dữ liệu hợp lệ đã nêu.

Cần ghi chính xác ranh giới cửa sổ bằng dấu thời gian, múi giờ và cách xử lý sự kiện đến muộn. “Buổi học hợp lệ” cũng cần quy tắc nhất quán để loại sự kiện kiểm thử, trùng lặp hoặc lỗi kỹ thuật.

Chỉ số quay lại có chất lượng ở trên vẫn dùng mẫu số ban đầu. Nếu chỉ so sánh tỷ lệ tiếp tục sử dụng **trong số người đã quay lại**, hai nhóm con đã được chọn bởi can thiệp và có thể khác nhau về bản chất. Chỉ số có điều kiện đó hữu ích để mô tả, nhưng không phải phép so sánh nhân quả tương đương với chỉ số trên toàn tập được giao.

### 7.2. Đặt chỉ số bảo vệ và theo dõi dài hơn

Tùy sản phẩm, chỉ số bảo vệ có thể gồm:

- Tỷ lệ từ chối liên lạc hoặc tắt thông báo.
- Khiếu nại, phản hồi tiêu cực và yêu cầu hỗ trợ.
- Lỗi đăng nhập, lỗi giao dịch hoặc không truy cập được điểm đến.
- Lợi nhuận đóng góp sau chi phí chiến dịch.
- Mức độ sử dụng hoặc chi tiêu ở các tuần sau, để phát hiện việc chỉ kéo nhu cầu về sớm.

Ghi rõ mẫu số. Ví dụ, “tỷ lệ từ chối trong 28 ngày trên người được phân nhóm” cho phép so sánh chính sách; “tỷ lệ từ chối trên lượt gửi thành công” giúp chẩn đoán kênh nhưng trả lời câu hỏi khác.

Không diễn giải “không có ý nghĩa thống kê” là “không gây hại”. Cần nhìn khoảng bất định và xem dữ liệu có loại trừ được mức tác hại đáng quan tâm hay chưa.

### 7.3. Thống nhất ngưỡng quyết định và thời điểm đọc kết quả

Trước khi chạy, đội cần thống nhất:

- Mức tăng tối thiểu có ý nghĩa kinh doanh.
- Quy mô mẫu, thời gian tuyển và thời gian đủ để quan sát kết quả.
- Chỉ số chính, các so sánh chính và cách xử lý nhiều phép thử.
- Giới hạn tác hại, điều kiện dừng vì lỗi hoặc rủi ro.
- Cách xử lý người tham gia chưa đủ cửa sổ theo dõi.
- Cách đọc dữ liệu giữa chừng nếu thật sự cần.

Không dừng thử nghiệm ngay khi thấy một kết quả thuận lợi ngẫu nhiên. Nếu muốn ra quyết định liên tục, cần thiết kế và phương pháp phân tích phù hợp từ đầu. Với thiết kế đọc một lần cuối kỳ, hãy đợi dữ liệu đủ trưởng thành theo kế hoạch.

## 8. Tính hiệu quả tăng thêm và kinh tế chiến dịch

Gọi:

- `N_T`, `N_C`: số đơn vị đủ điều kiện được phân lần lượt vào nhóm can thiệp và đối chứng.
- `R_T`, `R_C`: số đơn vị đạt tiêu chí tái kích hoạt trong cửa sổ.
- `p_T = R_T / N_T`, `p_C = R_C / N_C`.

Khi đó:

```text
Mức tăng tuyệt đối = p_T − p_C

Mức tăng tương đối = (p_T − p_C) / p_C
                    chỉ tính được theo công thức này khi p_C > 0

Số lượt tái kích hoạt tăng thêm ước lượng trong nhóm can thiệp
    = N_T × (p_T − p_C)
```

Mức tăng tuyệt đối là chênh lệch **điểm phần trăm** nếu trình bày tỷ lệ bằng phần trăm. Mức tăng tương đối là tỷ lệ phần trăm so với mức nền. Phải ghi rõ hai cách biểu diễn này để tránh phóng đại kết quả.

Số tăng thêm là ước lượng trên toàn nhóm, không phải danh sách những cá nhân có thể xác định chắc chắn đã quay lại nhờ chiến dịch.

### 8.1. Chuẩn hóa chi phí và giá trị khi hai nhóm khác kích thước

So sánh trên mỗi đơn vị được phân nhóm trước, sau đó mới nhân với quy mô triển khai. Ví dụ:

```text
Chi phí tăng thêm trên mỗi người
    = Chi phí chiến dịch_T / N_T − Chi phí chiến dịch_C / N_C

Lợi nhuận đóng góp tăng thêm trên mỗi người
    = Biên đóng góp trước chi phí chiến dịch_T / N_T
      − Biên đóng góp trước chi phí chiến dịch_C / N_C
      − Chi phí tăng thêm trên mỗi người
```

“Biên đóng góp trước chi phí chiến dịch” phải được định nghĩa nhất quán: doanh thu trừ các chi phí biến đổi của sản phẩm đã thống nhất, trong cùng cửa sổ. Chi phí chiến dịch cần bao gồm phần tăng thêm như gửi tin, ưu đãi và hỗ trợ phát sinh. Không trừ ưu đãi hai lần nếu nó đã được phản ánh trong doanh thu hoặc biên đóng góp.

Chi phí triển khai cố định nên được trình bày riêng và đưa vào quyết định theo quy mô, thời hạn phân bổ phù hợp. Không lấy một thử nghiệm nhỏ đã gánh toàn bộ chi phí thiết lập để suy ra máy móc chi phí biến đổi khi mở rộng.

```text
Chi phí trên một lượt tái kích hoạt tăng thêm
    = Tổng chi phí tăng thêm đã chuẩn hóa theo quy mô nhóm can thiệp
      / Số lượt tái kích hoạt tăng thêm ước lượng
```

Chỉ số này chỉ dễ diễn giải khi số tăng thêm dương và đủ ổn định. Khi hiệu ứng gần 0, tỷ số có thể biến động rất mạnh. Khi hiệu ứng âm, cần báo tác động âm và chi phí, không biến tỷ số âm thành một con số “hiệu quả”.

### 8.2. Tránh suy ra giá trị dài hạn quá sớm

Không nhân số người quay lại tăng thêm với giá trị vòng đời trung bình của mọi khách hàng rồi coi đó là lợi ích đã đạt được. Người được tái kích hoạt có thể có hành vi, chi phí phục vụ và độ bền khác người dùng bình thường.

Nếu dùng mô hình giá trị tương lai, cần tách rõ:

- Kết quả quan sát được trong cửa sổ thử nghiệm.
- Dự báo dựa trên giả định nào.
- Khoảng bất định và kiểm tra độ nhạy.
- Kế hoạch theo dõi để xác nhận hoặc điều chỉnh dự báo.

## 9. Sản phẩm mẫu: nhiều người quay lại nhưng lợi ích ròng còn mỏng

Toàn bộ dữ liệu trong phần này là **giả lập để học**, không phải chuẩn hiệu suất của ngành.

Một sản phẩm học tập chọn người từng học có giá trị nhưng đã bất hoạt theo tiêu chí thống nhất. Đội phân ngẫu nhiên 20.000 người đủ điều kiện thành hai nhóm bằng nhau. Nhóm can thiệp nhận gói lời mời quay lại; nhóm đối chứng không nhận gói mới. Cả hai nhóm vẫn nhận các thông báo thiết yếu như nhau.

Sau khi toàn bộ người tham gia đã đủ 28 ngày theo dõi:

| Chỉ tiêu | Can thiệp | Đối chứng |
|---|---:|---:|
| Người được phân nhóm | 10.000 | 10.000 |
| Hoàn tất ít nhất một buổi trong 14 ngày | 1.200 | 900 |
| Đạt tiêu chí quay lại có chất lượng trong 28 ngày | 500 | 400 |
| Biên đóng góp trước chi phí chiến dịch trong 28 ngày | 96.000.000 đồng | 72.000.000 đồng |
| Chi phí chiến dịch trong 28 ngày | 24.000.000 đồng | 2.000.000 đồng |

Chi phí ở hai dòng cuối không trùng nhau. Khoản 2.000.000 đồng của đối chứng là chi phí theo cách vận hành nền hiện tại, được tính cùng phạm vi. Các khoản ưu đãi của ví dụ được ghi vào chi phí chiến dịch, chưa trừ trong biên đóng góp trước chiến dịch.

### 9.1. Tái kích hoạt

```text
Tỷ lệ can thiệp = 1.200 / 10.000 = 12%
Tỷ lệ đối chứng = 900 / 10.000 = 9%

Tăng tuyệt đối = 12% − 9% = 3 điểm phần trăm
Tăng tương đối = 3% / 9% ≈ 33,3%

Số tăng thêm ước lượng = 10.000 × 3% = 300 người
```

Không ghi công 1.200 người cho chiến dịch. Nhóm đối chứng cho thấy một phần đáng kể vẫn quay lại trong cùng bối cảnh dù không có gói lời mời mới.

Với giả định phân nhóm từng cá nhân độc lập và đủ mẫu, sai số chuẩn xấp xỉ của chênh lệch hai tỷ lệ là:

```text
SE = sqrt[p_T × (1 − p_T) / N_T + p_C × (1 − p_C) / N_C]
   ≈ 0,00433

Khoảng tin cậy 95% xấp xỉ
   = 0,03 ± 1,96 × 0,00433
   ≈ từ 2,15 đến 3,85 điểm phần trăm
```

Đây là xấp xỉ minh họa cho thiết kế đọc kết quả cuối kỳ với các giả định nêu trên. Nếu phân nhóm theo cụm, mẫu nhỏ, có nhiều phép thử hoặc đọc liên tục, cần phương pháp tương ứng. Khoảng này cũng không phải xác suất 95% rằng hiệu ứng cố định nằm trong khoảng sau khi đã quan sát dữ liệu.

### 9.2. Chất lượng quay lại

```text
Can thiệp = 500 / 10.000 = 5%
Đối chứng = 400 / 10.000 = 4%

Tăng tuyệt đối = 1 điểm phần trăm
Số tăng thêm ước lượng = 100 người
```

Kết quả cho thấy tác động lên hành vi tiếp tục sử dụng theo định nghĩa 28 ngày nhỏ hơn tác động lên lần quay lại ban đầu. Đây là hai kết quả khác nhau, không cộng 300 và 100 thành 400 vì nhóm đạt chất lượng đã nằm trong nhóm tái kích hoạt.

Cũng không nên kết luận chiến dịch gây giảm chất lượng chỉ vì `500 / 1.200` thấp hơn `400 / 900`. Phép chia này đang so sánh hai nhóm người quay lại được hình thành sau can thiệp. Nó có thể gợi ý cần tìm hiểu, nhưng không thay cho so sánh trên toàn tập phân nhóm.

### 9.3. Kinh tế trong cửa sổ quan sát

```text
Biên đóng góp tăng thêm trước chi phí chiến dịch
    = 96.000.000 − 72.000.000 = 24.000.000 đồng

Chi phí chiến dịch tăng thêm
    = 24.000.000 − 2.000.000 = 22.000.000 đồng

Lợi nhuận đóng góp tăng thêm sau chi phí chiến dịch
    = 24.000.000 − 22.000.000 = 2.000.000 đồng

Chi phí trên một lượt tái kích hoạt tăng thêm
    = 22.000.000 / 300 ≈ 73.333 đồng
```

Đây là ước lượng điểm trong 28 ngày, chưa tự chứng minh chiến dịch có lợi nhuận chắc chắn hoặc có giá trị dài hạn. Cần xem mức bất định của chênh lệch lợi nhuận bằng dữ liệu ở đúng đơn vị phân nhóm. Độ chắc chắn của chênh lệch tỷ lệ quay lại không chuyển nguyên sang độ chắc chắn của lợi nhuận, vì giá trị giao dịch và chi phí có thể biến động lớn.

Quyết định hợp lý có thể là giữ quy mô thử nghiệm, kiểm tra chi phí, thử lời mời không ưu đãi hoặc tiếp tục theo dõi độ bền, thay vì mở rộng chỉ vì thấy mức tăng tương đối 33,3%.

### 9.4. Sản phẩm đầu ra hoàn chỉnh: brief và phiếu quyết định

Đặc tả dưới đây hoàn thiện cùng tình huống giả lập, không bổ sung số liệu kết quả ngoài bảng ở trên. Đội sản phẩm dùng nó để bàn giao cho vận hành, phân tích dữ liệu và người duyệt mở rộng.

| Thành phần | Nội dung đã chốt cho tình huống |
|---|---|
| Vấn đề và giả thuyết | Người từng học có giá trị đã ngắt nhịp học; mời họ ôn đúng nội dung cũ sẽ tăng việc hoàn tất một buổi học, thay vì chỉ tăng mở ứng dụng. Đây là giả thuyết về rào cản, không phải kết luận nguyên nhân đã được chứng minh. |
| Tập đủ điều kiện | Tại mốc vào thử nghiệm, từng hoàn tất ít nhất ba buổi học hợp lệ nhưng không có buổi hoàn tất trong 28 ngày trước đó; tài khoản dùng được nội dung ôn, cho phép kênh gửi và không thuộc luồng tái kích hoạt khác. |
| Phân nhóm | 20.000 người, ngẫu nhiên theo người dùng với tỷ lệ 1:1; lưu một nhóm duy nhất qua các thiết bị, không phân lại trong đợt. Đối chứng giữ cách vận hành nền và thông báo thiết yếu; không nhận gói mới. |
| Gói can thiệp | Lời mời mở bài ôn từ phần đã học, kèm quyền lợi một buổi ôn miễn phí; chi phí quyền lợi nằm trong chi phí chiến dịch, không trừ lặp vào biên đóng góp. Đăng nhập xong trở lại đúng bài ôn. Thử nghiệm này đánh giá cả gói, không tách riêng tác động ưu đãi. |
| Nhịp gửi | Tối đa hai lượt liên hệ của chương trình trong 14 ngày, tính trên mọi kênh; lượt đầu tại mốc vào, lượt sau không sớm hơn bảy ngày và chỉ khi chưa đạt mục tiêu. Kiểm tra lại quyền, trần tiếp xúc tổng và khả năng truy cập trước mỗi lượt; không chuyển kênh để lách từ chối. Không tái tuyển trong cùng đợt. |
| Sự kiện và cửa sổ | Buổi hợp lệ là buổi có xác nhận hoàn tất từ hệ thống, không phải dữ liệu kiểm thử và được khử trùng theo mã phiên học. Dùng UTC: tái kích hoạt trong `[t0, t0 + 14 ngày)`; chất lượng cần thêm một buổi khác trong `[t0 + 14 ngày, t0 + 28 ngày)`. Hai tỷ lệ dùng toàn bộ người đã được phân vào từng nhóm. |
| Chốt dữ liệu | Dùng thời điểm xảy ra sự kiện, nhận bổ sung sự kiện đến muộn tối đa 48 giờ sau khi kết thúc cửa sổ; quá hạn thì ghi riêng và đánh giá độ nhạy, không âm thầm thay báo cáo. Đọc kết quả khi người vào cuối cùng đã đủ 28 ngày và hết 48 giờ đối soát. Chi phí, hoàn tiền và biên đóng góp được đối soát cùng kỳ. |
| Kết quả và giới hạn | Tái kích hoạt tăng 3 điểm phần trăm, tương đương 300 người tăng thêm ước lượng; chỉ số chất lượng tăng 1 điểm phần trăm; lợi nhuận đóng góp tăng thêm ước lượng điểm là 2 triệu đồng trong 28 ngày. Không cộng 300 với 100; chưa chứng minh lợi nhuận dài hạn. |
| Quyết định hiện tại | **Chưa mở rộng.** Còn thiếu báo cáo từ chối/khiếu nại, xác nhận toàn vẹn thử nghiệm và độ bất định kinh tế. PM yêu cầu người phụ trách dữ liệu hoàn tất các báo cáo đó; vận hành kiểm tra điểm đến và chi phí trước buổi duyệt tiếp theo. Không tiếp tục gửi cho người đã thoát luồng chỉ để có thêm dữ liệu. |
| Bước học tiếp theo | Sau khi điều kiện an toàn đạt, thiết kế ba nhóm: nền, lời mời không ưu đãi, lời mời có ưu đãi; tính lại cỡ mẫu cho hai phép so sánh đã định. Chỉ duyệt thử nghiệm mới sau khi chốt ngưỡng kinh doanh, giới hạn tác hại và lịch đọc, không chọn chúng theo kết quả cũ. |

**Ba lựa chọn thiết kế và lý do:**

1. **Phân nhóm ổn định theo người và giữ mẫu số ban đầu** để một người không vừa làm đối chứng vừa nhận can thiệp trên thiết bị khác; lỗi giao nhận không biến thành lý do chọn người dễ phản hồi vào phân tích.
2. **Tách lần quay lại khỏi lần học tiếp theo** để nhận ra trường hợp ưu đãi chỉ tạo một lần dùng. Cả hai chỉ số đều dùng mẫu số ban đầu, nên không so sánh hai nhóm con được hình thành sau can thiệp.
3. **Tách biên đóng góp và chi phí chiến dịch** để không coi doanh thu là lợi nhuận, không tính hai lần ưu đãi và không mở rộng chỉ vì mức tăng tương đối trông lớn.

**Nhánh ngoại lệ và tiêu chí nghiệm thu Given–When–Then:**

| Given: điều kiện ban đầu | When: sự kiện | Then: hành vi phải kiểm chứng |
|---|---|---|
| Người thuộc nhóm can thiệp, đang chờ lượt hai | Đã hoàn tất buổi học hợp lệ | Hủy lượt hai, vẫn ghi kết quả ở nhóm can thiệp; không bỏ người thành công sớm khỏi mẫu số. |
| Người đã được phân nhóm và trước đó cho phép liên lạc | Từ chối trước thời điểm gửi | Không gửi, không lách sang kênh khác; không đổi sang đối chứng. Nếu dữ liệu không còn được phép xử lý, tuân thủ quyền đó và báo giới hạn đo lường, không tự gán kết quả bằng 0. |
| Lời mời hứa mở bài ôn đã học | Bài bị gỡ hoặc quyền truy cập lỗi trước lượt gửi | Dừng lượt chưa gửi, sửa luồng và cung cấp lựa chọn thay thế trung thực; không dẫn về trang chủ rồi tính là đã cung cấp giá trị. Ghi lỗi để đánh giá tính hợp lệ của thử nghiệm. |
| Người mới vào thử nghiệm chưa đủ 28 ngày | Đội yêu cầu báo cáo cuối kỳ ngay | Chỉ báo số liệu tạm có nhãn rõ; chưa xếp họ là không quay lại và chưa so sánh chất lượng bằng cửa sổ không bằng nhau. |

## 10. Kiểm tra dữ liệu và diễn giải trước khi ra quyết định

Các kiểm tra vận hành cần được chuẩn bị từ trước, không chỉ thực hiện sau khi kết quả không như mong muốn:

- Số người thực tế ở mỗi nhóm có phù hợp tỷ lệ phân bổ dự kiến không? Sai lệch lớn ngoài biến động ngẫu nhiên có thể báo lỗi phân nhóm hoặc dữ liệu.
- Một người có xuất hiện trong nhiều nhóm không?
- Nhóm đối chứng có vô tình nhận thông điệp từ chiến dịch đang thử hoặc một kênh tương đương không?
- Các sự kiện mục tiêu có được ghi nhận đồng nhất ở hai nhóm không?
- Đã đủ thời gian cho người vào thử nghiệm muộn nhất chưa?
- Chi phí ưu đãi, hoàn tiền và hỗ trợ đã đầy đủ theo cửa sổ quy định chưa?
- Thay đổi giá, phát hành sản phẩm hoặc sự cố có ảnh hưởng khác nhau giữa các nhóm không?

Tỷ lệ gửi thành công thấp là một phát hiện về khả năng triển khai chính sách. Không tự xóa người không nhận được để làm tỷ lệ đẹp hơn. Có thể báo thêm các bước của phễu để tìm điểm nghẽn:

```text
Được phân nhóm → Được phép gửi tại thời điểm đó → Gửi thành công
              → Mở điểm đến → Bắt đầu tác vụ → Hoàn thành giá trị
```

Mỗi tỷ lệ trong phễu cần ghi mẫu số. Phễu giúp giải thích việc vận hành; kết quả nhân quả chính vẫn dựa trên nhóm được giao ban đầu.

Không đào hàng chục phân khúc sau thử nghiệm rồi chỉ công bố nhóm thắng. Phân tích thăm dò có thể sinh giả thuyết cho vòng sau. Muốn đưa ra quyết định riêng cho phân khúc, cần cân nhắc độ tin cậy, nhiều phép so sánh và xác nhận bằng thiết kế phù hợp.

## 11. Chuyển kết quả thành quyết định sản phẩm và lộ trình

| Kết quả quan sát | Cách diễn giải cần xem xét | Hướng hành động |
|---|---|---|
| Tăng tái kích hoạt, tăng hành vi bền hơn, kinh tế phù hợp, chỉ số bảo vệ đạt | Gói can thiệp có cơ sở để mở rộng trong phạm vi đã thử | Mở dần, theo dõi theo phân khúc và giữ một cơ chế đo lường phù hợp |
| Tăng mở hoặc nhấn nhưng không tăng hành vi cốt lõi | Thông điệp tạo chú ý nhưng giá trị hoặc điểm đến chưa đủ | Tìm điểm nghẽn trong trải nghiệm quay lại |
| Tăng lần quay lại đầu, tác động dài hơn chưa rõ | Có thể chỉ tạo một lượt dùng hoặc kéo nhu cầu về sớm | Đợi cửa sổ đã định, cải thiện bước tạo thói quen hoặc giá trị lặp lại |
| Tăng sử dụng nhưng giảm lợi nhuận | Chi phí tác động hoặc chi phí phục vụ lớn hơn giá trị tăng thêm | Thử bỏ ưu đãi, điều chỉnh đề xuất hoặc không mở rộng |
| Hiệu ứng chưa rõ, khoảng bất định rộng | Chưa đủ bằng chứng cho quyết định mong muốn | Xem lại quy mô, chất lượng thực thi và giá trị của việc học thêm |
| Không thấy tăng thêm dù số quay lại thô lớn | Nhiều người có thể vốn sẽ quay lại | Giảm nhắc đại trà, tìm rào cản hoặc nhóm có phản ứng khác |
| Tác hại vượt giới hạn | Chiến dịch gây ảnh hưởng không chấp nhận được | Dừng phần gây hại, xử lý nguyên nhân trước khi thử lại |

Việc mở rộng cần giữ đúng phạm vi suy luận. Kết quả ở người từng nhận giá trị, bất hoạt trong một khoảng cụ thể và đã cho phép một kênh không tự áp dụng cho mọi người dùng đã rời đi.

Nếu giữ nhóm đối chứng dài hơn để đo độ bền, cần chọn tỷ lệ phù hợp với nhu cầu học hỏi và chi phí cơ hội, đồng thời tiếp tục tôn trọng lựa chọn người dùng. Không mặc định giữ nguyên thiết kế cũ khi chính sản phẩm, đối tượng hoặc bối cảnh đã thay đổi đáng kể.

Các phát hiện cần quay lại quy trình sản phẩm:

- Nhiều người muốn quay lại nhưng kẹt đăng nhập: ưu tiên giảm rào cản truy cập.
- Lời mời chỉ hiệu quả sau khi sửa tính năng: ghi nhận bằng chứng rằng sửa vấn đề gốc là điều kiện quan trọng.
- Chỉ ưu đãi mới kéo được một lần dùng nhưng không bền: xem lại đề xuất giá trị và sự phù hợp của phân khúc.
- Nhắc đúng tác vụ tạo giá trị bền với chi phí thấp: cân nhắc đưa thành luồng vòng đời có đo lường, thay vì chiến dịch thủ công lặp lại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi toàn bộ 1.200 người quay lại là thành quả chiến dịch | Bỏ qua nhu cầu tự phát; phóng đại tác động và ngân sách hợp lý | So sánh với 900/10.000 người của đối chứng: tăng thêm ước lượng là 300, không phải 1.200. |
| Chỉ giữ người nhận hoặc mở được thông điệp trong mẫu số | Chọn theo sự kiện sau phân nhóm, làm mất tính tương đương ban đầu | Giữ phân tích chính theo nhóm được giao; tỷ lệ gửi/mở là phân tích phễu có mẫu số riêng. |
| Báo tăng 33,3 điểm phần trăm khi tỷ lệ đi từ 9% lên 12% | Nhầm mức tăng tương đối với tuyệt đối, làm tác động trông lớn hơn | Ghi rõ “+3 điểm phần trăm, tương đương +33,3% so với nền”; luôn nêu tỷ lệ hai nhóm. |
| So tổng lợi nhuận giữa hai nhóm có số người khác nhau | Chênh quy mô bị diễn giải thành chênh hiệu quả | Chuẩn hóa biên đóng góp và chi phí trên mỗi người được phân nhóm, rồi mới quy về cùng quy mô. |
| Gửi lượt hai cho người đã hoàn thành hoặc vừa từ chối | Danh sách gửi không đồng bộ sự kiện; gây phiền, vi phạm lựa chọn và tăng chi phí | Kiểm tra quyền và điều kiện thoát ngay trước mỗi lượt; hủy hàng chờ, không chỉ sửa danh sách tuyển ban đầu. |
| Công bố nhóm thắng ngay khi biểu đồ đẹp, dù người vào muộn chưa đủ cửa sổ | Dừng theo biến động ngẫu nhiên và so thời gian theo dõi không bằng nhau | Định trước lịch đọc, đợi đủ cửa sổ; nếu cần đọc liên tục thì thiết kế phương pháp tương ứng từ đầu. |
| Lợi nhuận ước lượng dương nên mở rộng dù chưa có dữ liệu bảo vệ | Nhầm ước lượng điểm với chắc chắn, coi thiếu dữ liệu là không có tác hại | Yêu cầu khoảng bất định kinh tế và báo cáo bảo vệ; ghi “chưa đủ bằng chứng để mở rộng” khi còn thiếu. |

## Bài thực hành

Các bài dùng dữ liệu **giả lập độc lập**; không cộng dồn người dùng, chi phí hoặc kết quả giữa các bài. Bài 1–3 luyện tính toán và ngoại lệ; bài 4–5 yêu cầu thiết kế hoặc tổng hợp quyết định.

### Bài 1. Tính tác động trên hành vi có giá trị

Một ứng dụng luyện từ vựng phân ngẫu nhiên 4.000 người vào mỗi nhóm. Sau khi tất cả đủ 14 ngày, nhóm can thiệp có 360 người hoàn tất một buổi học hợp lệ, đối chứng có 280 người. Không có sai lệch dữ liệu đã biết; chưa có báo cáo chi phí hay chỉ số bảo vệ.

**Đầu ra:** Tính hai tỷ lệ, mức tăng tuyệt đối, mức tăng tương đối và số người tăng thêm ước lượng trong nhóm can thiệp. Viết một câu kết luận mô tả ước lượng điểm và một lý do chưa nên mở rộng ngay.

### Bài 2. Chuẩn hóa kinh tế khi nhóm khác kích thước

Một thử nghiệm khác đã đủ cửa sổ 28 ngày; mỗi người chỉ thuộc một nhóm:

| Chỉ tiêu | Can thiệp | Đối chứng |
|---|---:|---:|
| Người được phân nhóm | 6.000 | 3.000 |
| Người tái kích hoạt hợp lệ | 540 | 210 |
| Biên đóng góp trước chi phí chiến dịch | 54.000.000 đồng | 24.000.000 đồng |
| Chi phí chiến dịch | 12.000.000 đồng | 3.000.000 đồng |

Các chi phí không trùng lặp; chưa có chi phí cố định cần phân bổ thêm. **Đầu ra:** Tính mức tăng tỷ lệ và số người tăng thêm; tính biên đóng góp, chi phí và lợi nhuận tăng thêm trên mỗi người. Quy chi phí tăng thêm về quy mô 6.000 người và tính chi phí trên một lượt tăng thêm. Giải thích vì sao không lấy tổng lợi nhuận hai nhóm trừ trực tiếp.

### Bài 3. Xử lý từ chối và thất bại giao nhận

Một thử nghiệm phân 1.000 người mỗi nhóm. Sau phân nhóm, ở nhóm can thiệp có 30 người từ chối trước lượt gửi, 90 người không nhận được vì lỗi giao nhận và năm người gặp đường dẫn hết hiệu lực. Đây là các cờ vận hành, không phải dữ kiện để cộng/trừ vào số người quay lại. Cuối cửa sổ, số người có ít nhất một buổi học hợp lệ là 70 ở nhóm can thiệp và 60 ở đối chứng; số này đã khử trùng và bao gồm mọi trạng thái giao nhận. Giả sử quyền lưu và phân tích các số liệu tổng hợp này vẫn hợp lệ.

**Đầu ra:** Tính tác động tuyệt đối và số người tăng thêm theo nhóm ban đầu. Lập bốn quy tắc xử lý cho: từ chối trước gửi; gửi lỗi; đường dẫn hỏng; người hoàn thành mục tiêu trước lượt hai. Mỗi quy tắc nêu việc gửi và việc giữ nhóm phân tích.

### Bài 4. Thiết kế thử nghiệm tách lời mời và ưu đãi

Một công cụ lập kế hoạch có 12.000 tài khoản cá nhân từng hoàn tất ít nhất hai kế hoạch, nay không hoàn tất kế hoạch nào trong 30 ngày. Phỏng vấn cho thấy một giả thuyết cần kiểm chứng: người dùng không biết cách tái sử dụng kế hoạch cũ. Tất cả cho phép email tại lúc tuyển. Sản phẩm đã sửa luồng mở lại kế hoạch; đội muốn biết tác động của lời mời và phần giá trị bổ sung của một tháng tính năng nâng cao miễn phí. Chưa tính cỡ mẫu, chưa có kết quả; trần tiếp xúc là hai lượt/14 ngày, cách nhau ít nhất bảy ngày trên mọi kênh.

**Đầu ra:** Viết brief gồm: giả thuyết; điều kiện tuyển và đơn vị phân nhóm; các nhánh và hai phép so sánh chính; hành vi đích/cửa sổ/mẫu số; nhịp gửi và điều kiện dừng; kinh tế/chỉ số bảo vệ cần thu; điều kiện sẵn sàng trước triển khai. Nêu cách làm nếu 12.000 tài khoản không đủ cho ba nhánh, không mặc định đủ mẫu vì số người trông lớn.

### Bài 5. Viết quyết định mà dữ liệu thực sự hỗ trợ

Dùng đúng dữ liệu giả lập tại phần 9. Giả sử đội chưa nhận được báo cáo về từ chối liên lạc, khiếu nại và độ bất định của lợi nhuận. Không tự đặt thêm các số liệu này.

**Đầu ra:** Hoàn thành một bản đề xuất ngắn gồm:

1. Một giả thuyết tái kích hoạt có nhóm mục tiêu, rào cản, giá trị đề xuất và hành vi cần thay đổi.
2. Cách phân nhóm, đối chứng và cửa sổ đo lường.
3. Ba con số: mức tăng tuyệt đối của tái kích hoạt, số người tăng thêm ước lượng và lợi nhuận đóng góp tăng thêm sau chi phí chiến dịch trong 28 ngày.
4. Một kết luận có thể đưa ra và một kết luận chưa thể đưa ra.
5. Một vòng thử nghiệm tiếp theo để phân biệt hiệu quả của lời mời với hiệu quả của ưu đãi.
6. Những dữ liệu còn thiếu trước quyết định mở rộng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Hai tỷ lệ là `360/4.000 = 9%` và `280/4.000 = 7%`. Mức tăng tuyệt đối bằng **2 điểm phần trăm**; tương đối bằng `(9% − 7%)/7% ≈ 28,6%`; số tăng thêm ước lượng bằng `4.000 × 0,02 = 80 người`. Có thể báo “ước lượng điểm cho thấy gói can thiệp tăng tỷ lệ hoàn tất buổi học 2 điểm phần trăm trong 14 ngày ở tập đã thử”. Chưa nên duyệt mở rộng chỉ từ con số này vì thiếu bất định tác động, chi phí và chỉ số bảo vệ; 360 không phải số người chắc chắn quay lại nhờ chiến dịch.

**Bài 2.** Tỷ lệ là `540/6.000 = 9%` và `210/3.000 = 7%`, chênh **2 điểm phần trăm**, tương đương **120 người** tăng thêm ước lượng trong 6.000 người can thiệp. Tính trên mỗi người:

| Chỉ tiêu | Can thiệp | Đối chứng | Chênh lệch |
|---|---:|---:|---:|
| Biên đóng góp trước chiến dịch | 9.000 đồng | 8.000 đồng | +1.000 đồng |
| Chi phí chiến dịch | 2.000 đồng | 1.000 đồng | +1.000 đồng |
| Lợi nhuận đóng góp sau chiến dịch | 7.000 đồng | 7.000 đồng | 0 đồng |

Chi phí tăng thêm quy về 6.000 người là `6.000 × 1.000 = 6.000.000 đồng`; chi phí một lượt tăng thêm là `6.000.000/120 = 50.000 đồng`. Lợi nhuận tăng thêm ước lượng bằng 0 trong cửa sổ này. Trừ trực tiếp `(54 − 12) − (24 − 3) = 21 triệu đồng` sẽ nhầm lợi thế quy mô gấp đôi thành hiệu quả chiến dịch. Đây vẫn là ước lượng điểm, chưa chứng minh lợi nhuận thật chính xác bằng 0.

**Bài 3.** Giữ mẫu số 1.000 cho mỗi nhóm: `70/1.000 − 60/1.000 = 1 điểm phần trăm`, tương đương **10 người tăng thêm ước lượng**. Không trừ các cờ vận hành khỏi mẫu số, cũng không trừ chúng khỏi 70 người đã được ghi nhận.

| Ngoại lệ | Xử lý gửi | Xử lý phân tích |
|---|---|---|
| Từ chối trước gửi | Hủy lượt gửi và các lượt tiếp, không lách kênh | Giữ nhóm can thiệp theo giả định dữ liệu còn hợp lệ của đề; từ chối không biến người đó thành đối chứng. |
| Giao nhận lỗi | Chẩn đoán lỗi; chỉ thử lại nếu còn quyền, còn hạn và không vượt trần | Giữ nhóm ban đầu vì thất bại giao nhận thuộc hiệu quả chính sách thực tế; báo thêm phễu để chẩn đoán. |
| Đường dẫn hỏng | Dừng lượt liên quan, sửa và xác nhận điểm đến trước khi cho gửi tiếp | Giữ nhóm, ghi sự cố; xem mức ảnh hưởng tới tính toàn vẹn, không chỉ xóa năm người gặp lỗi. |
| Hoàn thành trước lượt hai | Hủy lượt hai vì mục tiêu đã đạt | Giữ người thành công và kết quả theo nhóm ban đầu; loại họ sẽ xóa chính thành công muốn đo. |

Nếu người dùng rút cả quyền xử lý dữ liệu, tình huống thực tế khác giả định đề: phải tuân thủ quyền đó và công bố giới hạn đo, không viện dẫn phân tích theo nhóm ban đầu để tiếp tục xử lý trái phép.

**Bài 4.** Một brief phù hợp có bảy phần:

1. **Giả thuyết:** Lời mời mở lại kế hoạch cũ giảm công sức khởi đầu, làm tăng hoàn tất kế hoạch trong 14 ngày; ưu đãi có thể tạo tác động bổ sung, cần kiểm chứng riêng.
2. **Tuyển/phân nhóm:** Đóng băng điều kiện hai kế hoạch trước đây, bất hoạt 30 ngày, tài khoản còn truy cập được, quyền email và không trùng luồng; ngẫu nhiên theo tài khoản cá nhân, lưu nhóm ổn định. Không nhận lại trong cùng đợt.
3. **Nhánh:** C là vận hành nền, A là lời mời không ưu đãi, B là cùng lời mời kèm một tháng tính năng nâng cao miễn phí. Luồng mở lại đã sửa áp dụng như nhau cho mọi nhóm. Hai so sánh chính là A−C và B−A; định trước điều chỉnh nhiều phép thử, không chỉ chọn so sánh thắng sau khi chạy.
4. **Kết quả:** Chính là tỷ lệ hoàn tất ít nhất một kế hoạch hợp lệ trong 14 ngày từ phân nhóm; thêm chất lượng là có kế hoạch hợp lệ khác trong ngày 15–28, dùng mẫu số tất cả tài khoản được phân nhóm. Quy định múi giờ, ranh giới cửa sổ và khử trùng trước chạy.
5. **Vận hành:** Tối đa hai lượt/14 ngày, cách ít nhất bảy ngày, kiểm tra quyền và tổng tiếp xúc trước từng lượt; dừng khi hoàn thành, từ chối, gặp lỗi truy cập hoặc hết hạn. Gửi lỗi không làm đổi nhóm.
6. **Kinh tế/bảo vệ:** Thu biên đóng góp, chi phí email, chi phí phục vụ tháng miễn phí và hỗ trợ, tránh trừ lặp; thu từ chối, khiếu nại, lỗi điểm đến và độ bền tới ngày 28. Chốt ngưỡng tác động đáng triển khai và giới hạn tác hại trước khi xem kết quả.
7. **Sẵn sàng:** Tính cỡ mẫu từ tỷ lệ nền, tác động tối thiểu và hai phép so sánh; kiểm tra phân nhóm/ghi sự kiện, duyệt thông điệp và lịch đọc khi đủ 28 ngày. Nếu thiếu mẫu, kéo dài tuyển khi phù hợp hoặc ưu tiên một phép so sánh hai nhóm rồi thử thành phần còn lại ở vòng sau; không chia ba để tạo kết luận yếu.

Thiết kế này cho biết phần tăng thêm của ưu đãi bằng B−A vì hai nhánh có cùng lời mời và điểm đến; nếu thay cả nội dung lẫn ưu đãi, không còn tách được riêng thành phần ưu đãi.

**Bài 5.** Bản đề xuất có thể ghi:

1. **Giả thuyết:** Với người từng hoàn tất ít nhất ba buổi nhưng bất hoạt 28 ngày, gói mời ôn đúng phần cũ giúp vượt rào cản quay lại và tăng hoàn tất buổi học trong 14 ngày, với tác hại liên lạc trong giới hạn đã duyệt.
2. **Thiết kế:** Ngẫu nhiên 20.000 người theo cá nhân thành hai nhóm 10.000; đối chứng không nhận gói mới, vẫn có vận hành nền. Đo tái kích hoạt 14 ngày và chất lượng 28 ngày theo nhóm được giao, cùng quy tắc sự kiện và cửa sổ.
3. **Kết quả:** **3 điểm phần trăm**, **300 người tăng thêm ước lượng**, **2.000.000 đồng lợi nhuận đóng góp tăng thêm ước lượng điểm trong 28 ngày**. Khoản 2 triệu là 24 triệu biên đóng góp tăng thêm trừ 22 triệu chi phí chiến dịch tăng thêm.
4. **Diễn giải:** Gói can thiệp làm tăng tỷ lệ tái kích hoạt trong bối cảnh thử nghiệm theo ước lượng đã báo cáo. Chưa thể kết luận mọi nhóm người dùng đều phản ứng tương tự hoặc lợi nhuận dài hạn chắc chắn dương. Không cộng số tăng thêm của tái kích hoạt với số tăng thêm chất lượng vì hai kết quả lồng nhau.
5. **Vòng tiếp:** Ba nhóm đối chứng, lời mời không ưu đãi, lời mời có ưu đãi; chốt A−C và B−A, cỡ mẫu và phương pháp trước triển khai. Như vậy mới phân biệt được tác động lời mời và giá trị bổ sung của ưu đãi.
6. **Quyết định:** Chưa mở rộng; bổ sung chỉ số bảo vệ, kiểm tra toàn vẹn thử nghiệm, mức bất định kinh tế và theo dõi độ bền phù hợp. Không tự gán “không có khiếu nại” cho dữ liệu chưa nhận được. Nếu mục tiêu trước mắt là lợi nhuận, lượt quay lại hay tỷ lệ nhấn không thể tự làm tiêu chí thắng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng 30 ngày không sử dụng có thể là bất hoạt ở sản phẩm này nhưng chưa phải dấu hiệu rời bỏ ở sản phẩm khác?
2. Nhóm đối chứng không nhận chiến dịch mới có đồng nghĩa ngừng cả thông báo bảo mật và giao dịch không? Vì sao?
3. Tỷ lệ hoàn tất trong số người mở email trả lời câu hỏi gì, và tại sao không thay cho tác động theo nhóm được giao?
4. Nếu đối chứng không có ai tái kích hoạt, còn nhóm can thiệp có người quay lại, có thể báo mức tăng tương đối theo công thức thông thường không?
5. Vì sao tỷ lệ học tiếp trong số người đã quay lại có thể thấp hơn, trong khi chiến dịch vẫn làm tăng số người quay lại có chất lượng trên toàn tập?
6. “Chưa thấy tác hại có ý nghĩa thống kê” khác gì với “đã loại trừ được mức tác hại không chấp nhận được”?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Do nhịp nhu cầu khác nhau.** Ứng dụng học hằng ngày và công cụ báo cáo theo quý không có cùng khoảng cách sử dụng hợp lý; cần đối chiếu hành vi có giá trị, chu kỳ và phân khúc, không chỉ số ngày từ lần mở cuối.
2. **Không.** Đối chứng chỉ thiếu phần can thiệp đang được kiểm chứng; thông báo thiết yếu vẫn cần được cung cấp theo cùng chính sách để không đánh đổi an toàn lấy phép đo và không làm khác biệt ngoài chủ đích.
3. **Đó là tỷ lệ chuyển đổi có điều kiện trong phễu.** Người mở thường khác người không mở về quan tâm và nhu cầu; mở là hành vi sau phân nhóm nên chọn họ sẽ làm mất cơ sở so sánh ngẫu nhiên ban đầu.
4. **Không, vì mẫu số của mức tăng tương đối bằng 0.** Vẫn báo tỷ lệ từng nhóm, chênh lệch tuyệt đối và số tăng thêm ước lượng kèm bất định; không ghi tăng vô hạn hoặc gán một tỷ lệ nền tùy ý.
5. **Vì chiến dịch thay đổi thành phần người quay lại.** Nó có thể đưa thêm cả người khó duy trì vào nhóm này. So hai tập con sau can thiệp không cho cùng suy luận với so số đạt chất lượng chia cho toàn bộ người được phân nhóm.
6. **Thiếu bằng chứng có hại không phải bằng chứng đủ an toàn.** Khoảng bất định rộng có thể còn chứa mức tác hại vượt ngưỡng. Muốn thông qua giới hạn bảo vệ, phải có dữ liệu và phương pháp đủ để đánh giá giới hạn đã định trước, không chỉ nhìn p-value không nhỏ.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa bất hoạt bằng hành vi có giá trị và chu kỳ nhu cầu; hai người chọn độc lập ra cùng tập đủ điều kiện tại cùng mốc.
- [ ] Giả thuyết nêu đủ nhóm mục tiêu, rào cản, điều đã thay đổi, hành vi đích và cửa sổ đo.
- [ ] Đối chứng được mô tả rõ nhận/không nhận gì; thông báo thiết yếu vẫn giữ cùng chính sách.
- [ ] Đơn vị phân nhóm ổn định, không trùng người qua thiết bị và đã xử lý nguy cơ ảnh hưởng chéo trong tài khoản/tổ chức.
- [ ] Nhịp gửi có trần tổng mọi kênh, khoảng chờ, quy tắc tái gia nhập và ưu tiên khi trùng chiến dịch.
- [ ] Kiểm thử từ chối, hoàn thành trước lượt hai, mất quyền và đường dẫn hỏng đều hủy lượt gửi đúng, không tự chuyển nhóm phân tích.
- [ ] Chỉ số chính và chất lượng có sự kiện hợp lệ, mẫu số, múi giờ, ranh giới cửa sổ, khử trùng và quy tắc sự kiện đến muộn.
- [ ] Cỡ mẫu, phép so sánh, ngưỡng kinh doanh, giới hạn tác hại và lịch đọc đã được duyệt trước; người vào cuối đã đủ cửa sổ khi báo cáo cuối kỳ.
- [ ] Đã kiểm tra tỷ lệ phân bổ, mất sự kiện, nhiễm đối chứng và quyền xử lý dữ liệu; lỗi chưa giải thích được được ghi thành giới hạn, không xóa người để làm đẹp kết quả.
- [ ] Chi phí và biên đóng góp cùng phạm vi, không trừ lặp ưu đãi; nhóm khác kích thước đã được chuẩn hóa trước so sánh.
- [ ] Báo cáo có mức tăng tuyệt đối, tương đối khi xác định được, số tăng thêm ước lượng và bất định phù hợp; không cộng kết quả lồng nhau.
- [ ] Quyết định mở rộng/giữ/dừng nêu bằng chứng, dữ liệu còn thiếu và người chịu trách nhiệm bước tiếp; không suy giá trị dài hạn từ một lần quay lại.

## Kết luận

Chiến dịch tái kích hoạt có giá trị khi đưa người dùng trở lại một nhu cầu mà sản phẩm phục vụ tốt hơn, với mức tác động có thể kiểm chứng và chi phí hợp lý. Chuỗi lập luận cần đi từ nguyên nhân bất hoạt đến giá trị quay lại, từ thiết kế đối chứng đến hành vi có ý nghĩa, rồi mới đến quyết định mở rộng.

Câu hỏi cuối cùng không phải “có bao nhiêu người quay lại sau khi gửi”, mà là “chiến dịch tạo thêm bao nhiêu giá trị so với điều vốn sẽ xảy ra, và giá trị ấy có đủ bền, đủ an toàn, đủ đáng chi phí hay không”.

## Tài liệu tham khảo

- [Braze Docs — Capture Lapsing Users](https://braze.com/docs/user_guide/messaging/campaigns/ideas_and_strategies/capturing_lapsing_users): Tra cách xác định nhóm giảm hoạt động và gắn thông điệp quay lại với lợi ích phù hợp; không coi ngưỡng bất hoạt minh họa của công cụ là chuẩn chung cho mọi sản phẩm.
- [Braze Docs — Create a Canvas](https://www.braze.com/docs/user_guide/messaging/canvas/create_a_canvas): Tra điều kiện vào luồng, sự kiện chuyển đổi, biến thể/đối chứng và điều kiện thoát để bàn giao quy tắc chiến dịch cho vận hành.
- [Firebase — About Firebase A/B Testing](https://firebase.google.com/docs/ab-testing/ab-concepts): Tra logic gán biến thể, diễn giải kết quả và đối soát dữ liệu thử nghiệm; khi dùng công cụ cụ thể cần kiểm tra đơn vị định danh và cửa sổ của nó có khớp thiết kế đo hay không.
- [Microsoft Research — Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/): Tra dấu hiệu lệch tỷ lệ mẫu so với cấu hình và nguyên nhân ở khâu phân nhóm, thực thi, ghi log hoặc phân tích trước khi tin kết quả tăng thêm.
