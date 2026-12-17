# Sử dụng gateway độc quyền, song song, bao hàm và dựa trên sự kiện

Khi mô tả quy trình bằng BPMN, Business Analyst (BA) cần làm rõ không chỉ các công việc mà cả cách luồng xử lý đi qua chúng. Một phiếu có thể được chuyển đến đúng một cấp duyệt; một báo cáo có thể cần hai phần dữ liệu được thu thập độc lập; một thông báo có thể được gửi qua nhiều kênh; một bước có thể phải chờ phản hồi hoặc hết thời gian. Các tình huống này cần những loại gateway khác nhau.

Chọn sai gateway có thể làm quy trình chuyển đến cả hai cấp duyệt, chờ một nhánh không bao giờ được kích hoạt hoặc thực hiện bước tiếp theo nhiều lần. Bài học giải thích bốn loại gateway thường gặp, cách đọc khi tách và hợp luồng, rồi áp dụng vào quy trình duyệt phiếu đề nghị chi.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chọn gateway độc quyền, song song, bao hàm hoặc dựa trên sự kiện theo ý nghĩa nghiệp vụ.
- Phân biệt điều kiện dữ liệu với sự kiện cần chờ trong tương lai.
- Đọc được sự khác nhau giữa hợp luồng và đồng bộ các nhánh.
- Viết điều kiện rẽ nhánh đầy đủ, không chồng lấn khi quy tắc chỉ cho phép một lựa chọn.
- Nhận diện các lỗi gây chờ vô hạn hoặc làm bước sau chạy nhiều lần.
- Mô hình hóa quy tắc kiểm tra đầu vào và chọn cấp duyệt đúng thứ tự, có dữ liệu phục vụ đo thời gian chờ và tỷ lệ sai cấp.

## 2. Hiểu gateway qua luồng điều khiển

### 2.1. Gateway không phải một công việc

Gateway là phần tử điều khiển luồng: nó quyết định đường đi, tạo các nhánh hoặc đồng bộ những nhánh đi vào theo ngữ nghĩa của từng loại. Gateway không tự thực hiện việc kiểm tra hồ sơ, gọi API hoặc ra quyết định phê duyệt khoản chi.

Ví dụ, task **Kiểm tra chứng từ** tạo kết quả đủ hoặc thiếu. Gateway **Đủ chứng từ?** dùng kết quả đó để chọn hướng tiếp theo. Nếu chỉ đặt một hình thoi mà không chỉ rõ ai hoặc hệ thống nào tạo dữ liệu điều kiện, mô hình vẫn thiếu phần thực hiện nghiệp vụ.

Tương tự, gateway **Số tiền thuộc ngưỡng nào?** định tuyến phiếu đến cấp tương ứng. Nó không thay cho task **Xem xét và quyết định phiếu** của cấp có trách nhiệm.

### 2.2. Token là cách theo dõi sự tiến triển

Có thể hình dung một token như dấu hiệu cho biết một phiên quy trình đang tiến triển đến vị trí nào. Đây là cách đọc luồng điều khiển, không phải một chứng từ hay bản ghi vật lý bắt buộc phải tồn tại trong cơ sở dữ liệu.

- Tách độc quyền: một token đi ra đúng một nhánh được chọn.
- Tách song song: tạo đường tiến triển cho tất cả nhánh đi ra.
- Tách bao hàm: tạo đường tiến triển cho từng nhánh có điều kiện đúng.
- Dựa trên sự kiện loại độc quyền trong bài này: thiết lập các lựa chọn chờ, sự kiện thắng cuộc xác định một đường đi tiếp.

Khi nhiều nhánh gặp lại, phải hỏi thêm: gateway có chờ các nhánh khác không, và nếu có thì chờ những nhánh nào? Không thể kết luận chỉ từ việc các đường vẽ cùng đi vào một hình thoi.

### 2.3. Tách và hợp luồng là hai câu hỏi khác nhau

| Khi tách luồng | Khi các nhánh gặp lại |
|---|---|
| Chạy đúng một nhánh hay nhiều nhánh? | Token đến có được đi tiếp ngay hay phải chờ? |
| Chọn theo dữ liệu hay chờ sự kiện? | Phải chờ tất cả nhánh hay chỉ các nhánh đã được kích hoạt? |
| Nếu không có điều kiện nào đúng thì đi đâu? | Nhánh không được chọn có khiến quy trình bị kẹt không? |

Để dễ đọc, có thể dùng gateway riêng cho điểm hợp và điểm tách. Việc một phần tử có nhiều đường vào và nhiều đường ra cần được đọc đúng ngữ nghĩa, không nên dùng hình vẽ gộp để che khuất hai vấn đề cần giải thích.

Các đường qua gateway trong một process là **sequence flow**. Không dùng message flow để nối gateway với các task trong cùng pool. Thông điệp giữa các participant được thể hiện bằng message flow đến hoặc đi từ phần tử gửi/nhận phù hợp, không phải nối trực tiếp đến gateway để thay cho bước tiếp nhận.

## 3. So sánh nhanh bốn loại gateway

| Loại | Dấu hiệu ký pháp thường gặp | Khi tách luồng | Khi hợp luồng hoặc tiếp tục | Trường hợp phù hợp |
|---|---|---|---|---|
| Độc quyền — exclusive, XOR | Hình thoi; có thể có dấu X | Chọn đúng một nhánh theo dữ liệu | Không đồng bộ; token đến được đi tiếp | Chọn trưởng bộ phận hoặc giám đốc |
| Song song — parallel, AND | Hình thoi có dấu cộng | Kích hoạt tất cả nhánh | Chờ token trên từng đường vào cần đồng bộ | Thu thập độc lập hai phần dữ liệu đều bắt buộc |
| Bao hàm — inclusive, OR | Hình thoi có vòng tròn | Kích hoạt một hoặc nhiều nhánh có điều kiện đúng | Đồng bộ các nhánh có thể còn đưa token đến điểm hợp trong phiên đang xét | Gửi thông báo qua một hoặc nhiều kênh được chọn |
| Dựa trên sự kiện — event-based | Hình thoi chứa ký hiệu sự kiện | Chờ các sự kiện cạnh tranh; loại độc quyền chọn sự kiện xảy ra trước | Tiếp tục theo đường gắn với sự kiện thắng cuộc | Chờ khách hàng phản hồi hoặc bộ định thời hết hạn |

Tên OR ở đây không có nghĩa chỉ chọn một nhánh tùy ý. Tại điểm tách bao hàm, mọi nhánh có điều kiện đúng đều được kích hoạt. Tên AND cũng không có nghĩa các task phải bắt đầu hay hoàn tất cùng một thời điểm; nó có nghĩa các nhánh đều cần được thực hiện, còn lịch chạy thực tế phụ thuộc nguồn lực và cách triển khai.

Bài học sử dụng event-based gateway loại độc quyền trong một quy trình đang chạy. Các biến thể dùng để khởi tạo quy trình hoặc chờ nhiều sự kiện theo cơ chế khác cần được phân tích riêng, không được suy ra từ ví dụ chờ phản hồi trong bài.

## 4. Gateway độc quyền: một lựa chọn tại một thời điểm

### 4.1. Tách XOR theo dữ liệu đã có

Dùng XOR khi tại điểm rẽ nhánh, một lần đi qua gateway chỉ được tiếp tục trên một nhánh. Dữ liệu cần thiết phải có trước khi đánh giá điều kiện.

Ví dụ với phiếu đã có số tiền hợp lệ và đủ chứng từ:

| Nhánh | Điều kiện | Công việc tiếp theo |
|---|---|---|
| 1 | Số tiền < 20.000.000 đồng | Phân công trưởng bộ phận |
| 2 | Số tiền >= 20.000.000 đồng | Phân công giám đốc |

Hai điều kiện không giao nhau và bao phủ toàn bộ tập số tiền đã hợp lệ. Giá trị đúng 20.000.000 đồng đi nhánh thứ hai.

Không viết một nhánh “dưới 20 triệu” và một nhánh “trên 20 triệu”, vì số tiền bằng đúng 20 triệu bị bỏ sót. Không viết “từ 20 triệu” ở cả hai nhánh vì tạo điều kiện chồng lấn.

### 4.2. Chồng lấn điều kiện không có nghĩa chạy cả hai

Nếu nhiều điều kiện đúng tại XOR, gateway vẫn không mang ý nghĩa thực hiện tất cả các nhánh đó. Mô hình đã diễn đạt không rõ cách chọn một nhánh. Không nên dựa vào thứ tự đường vẽ, vị trí trên trang hoặc cách một công cụ cụ thể xử lý điều kiện trùng để thay cho quy tắc nghiệp vụ.

BA nên làm rõ điều kiện sao cho loại trừ nhau khi nghiệp vụ chỉ có một lựa chọn. Nếu nghiệp vụ thực sự cần nhiều nhánh đồng thời có điều kiện, hãy cân nhắc inclusive gateway thay vì cố dùng XOR.

### 4.3. Nhánh mặc định là đường dự phòng có chủ đích

Một sequence flow được đánh dấu là nhánh mặc định có thể được dùng khi không nhánh điều kiện nào được chọn. Mặc định không phải một điều kiện “luôn đúng” được đánh giá cùng các nhánh khác.

Ví dụ độc lập, giả định yêu cầu hỗ trợ có ba loại đã biết và còn có giá trị không nhận diện được. Nhánh mặc định có thể dẫn đến task **Làm rõ loại yêu cầu**, thay vì tự coi giá trị lạ là một loại hợp lệ.

Nếu không có nhánh nào đúng và cũng không có nhánh mặc định phù hợp, mô hình chưa chỉ ra đường đi tiếp. Khi triển khai, đây có thể trở thành lỗi thực thi. Không mặc nhiên coi trường hợp đó là kết thúc thành công.

Trong quy trình duyệt chi, không dùng nhánh mặc định để bỏ qua kiểm tra số tiền hoặc chứng từ. Nhánh chọn cấp duyệt chỉ được xét sau khi đầu vào đã đạt điều kiện.

### 4.4. XOR hợp luồng không chờ đủ các nhánh

Khi các nhánh thay thế nhau gặp lại tại XOR, token đi vào được tiếp tục mà không chờ token từ các đường còn lại. Điều này phù hợp sau bước chọn đúng một trong hai cấp duyệt.

Nếu hai nhánh song song đều đưa token đến một XOR hợp luồng, mỗi token có thể đi tiếp riêng. Task phía sau vì thế có thể được kích hoạt hai lần. XOR không biến hai token thành một lần tiếp tục bằng cách chờ cả hai.

## 5. Gateway song song: tất cả các nhánh đều cần thực hiện

### 5.1. Tách AND không chọn theo điều kiện

Dùng parallel gateway khi các nhánh đi ra đều phải được kích hoạt. Không gắn điều kiện để lựa chọn một phần các nhánh của một điểm tách AND.

Ví dụ minh họa độc lập, giả định một bản tổng hợp cần hai phần dữ liệu có thể thu thập riêng:

- Nhánh A: Thu thập số liệu doanh thu.
- Nhánh B: Thu thập số liệu chi phí.

Sau đó mới có đủ đầu vào để **Lập bảng tổng hợp**. Hai nhánh đều bắt buộc và không phụ thuộc kết quả của nhau, nên có thể tách AND rồi hợp AND.

Sơ đồ chữ sau chỉ minh họa logic, không phải bản vẽ đầy đủ ký pháp BPMN:

```text
                 +--> Thu thập số liệu doanh thu --+
AND tách --------+                                 +--> AND hợp --> Lập bảng tổng hợp
                 +--> Thu thập số liệu chi phí ----+
```

Việc tách AND không khẳng định tổ chức có đủ nhân sự để hai task chạy cùng lúc. Nó cho biết process cho phép các nhánh tiến triển độc lập và cần cả hai kết quả trước khi đi tiếp.

### 5.2. AND hợp luồng chờ từng đường vào

Tại điểm hợp AND của ví dụ có hai đường vào, phải có token trên cả đường doanh thu và đường chi phí thì mới tạo lần tiếp tục tương ứng. Một nhánh làm xong sớm phải chờ nhánh còn lại.

Không hiểu thành “nhận tổng cộng hai token từ đâu cũng được”. Hai token trên cùng một đường vào không thay thế việc thiếu token của đường vào còn lại. Khi có vòng lặp hoặc nhiều lần chạy chồng nhau, việc xác định đúng phiên đồng bộ cần được thiết kế cẩn thận.

### 5.3. Không dùng AND hợp sau hai nhánh loại trừ nhau

Nếu XOR chỉ kích hoạt nhánh trưởng bộ phận hoặc nhánh giám đốc, nhưng cuối hai nhánh lại đặt AND hợp, điểm hợp có thể chờ một token không bao giờ đến. Sơ đồ đang yêu cầu cả hai nhánh, trong khi điểm tách chỉ chọn một.

Cách sửa phải dựa trên nghiệp vụ:

- Nếu chỉ một cấp duyệt cần thực hiện, giữ XOR tách và dùng cách hợp không đồng bộ phù hợp như XOR hợp.
- Nếu thực sự cả hai hoạt động đều bắt buộc, phải làm rõ lại quy tắc và điểm tách. Không tự đổi sang AND chỉ để làm sơ đồ chạy tiếp.

Trong dữ kiện duyệt chi của bài, hai cấp duyệt là lựa chọn theo ngưỡng tiền, vì vậy không đổi thành cả hai cùng duyệt.

## 6. Gateway bao hàm: một hoặc nhiều nhánh theo điều kiện

### 6.1. Tách OR đánh giá các điều kiện độc lập

Dùng inclusive gateway khi một hoặc nhiều nhánh có thể được kích hoạt tùy dữ liệu. Các điều kiện được phép cùng đúng vì nghiệp vụ có thể cần nhiều kết quả.

Ví dụ minh họa độc lập, giả định người nhận có hai lựa chọn kênh thông báo:

| Nhánh | Điều kiện giả định | Công việc |
|---|---|---|
| Email | Người nhận đã chọn email và có địa chỉ hợp lệ | Gửi thông báo email |
| SMS | Người nhận đã chọn SMS và có số điện thoại hợp lệ | Gửi thông báo SMS |
| Mặc định | Không kênh điều kiện nào được chọn | Ghi nhận không có kênh phù hợp |

Đây là quy ước của ví dụ thông báo, không phải chính sách được thêm vào quy trình duyệt chi.

- Chỉ email đủ điều kiện: chạy nhánh email.
- Chỉ SMS đủ điều kiện: chạy nhánh SMS.
- Cả hai đủ điều kiện: chạy cả hai.
- Không kênh nào đủ điều kiện: dùng nhánh mặc định đã được mô tả.

Nhánh mặc định không chạy thêm khi email hoặc SMS đã được chọn. Nếu không có nhánh điều kiện nào đúng, mô hình cũng không có mặc định, BA chưa mô tả đầy đủ đường tiếp tục cho trường hợp đó.

### 6.2. OR hợp không chờ tất cả đường vẽ vào trong mọi trường hợp

Với cấu trúc đơn giản được ghép cặp rõ ràng từ OR tách đến OR hợp:

- Nếu chỉ email được kích hoạt, điểm hợp không chờ một token SMS vốn không được tạo ra.
- Nếu email và SMS cùng được kích hoạt, điểm hợp chờ cả hai nhánh hoàn tất trước khi tiếp tục.
- Nếu nhánh mặc định được chọn, điểm hợp chờ nhánh mặc định tương ứng, không chờ email hoặc SMS.

Cách nói “chờ những nhánh được kích hoạt” giúp đọc ví dụ có cấu trúc này. Về tổng quát, inclusive join phải xét liệu còn token ở nhánh khác có thể đến điểm hợp hay không. Nó không chỉ đếm số đường trên hình hoặc nhìn xem ngay lúc đó đường nào có token.

Vì vậy, khi mô hình có vòng lặp, nhánh nối chéo hoặc đường đi vòng qua điểm hợp, không nên suy luận ngữ nghĩa OR bằng mắt một cách đơn giản. BA cần làm rõ cấu trúc, lần theo các đường đi và dùng khả năng kiểm tra/mô phỏng của công cụ phù hợp trong bước xác minh mô hình.

### 6.3. OR không cần thiết cho hai cấp duyệt loại trừ nhau

Điều kiện dưới 20 triệu và từ 20 triệu được thiết kế loại trừ nhau. XOR diễn đạt trực tiếp ý nghĩa “một cấp”. Dùng OR có thể khiến người đọc nghĩ các điều kiện có khả năng cùng được chọn hoặc mô hình còn cho phép nhiều cấp cùng chạy.

Không chọn OR chỉ vì câu mô tả tiếng Việt có chữ “hoặc”. Hãy hỏi một lần xử lý có thể hợp lệ khi chạy nhiều nhánh hay không.

## 7. Gateway dựa trên sự kiện: chờ điều gì xảy ra trước

### 7.1. Khác biệt với chọn nhánh theo dữ liệu

XOR theo dữ liệu trả lời: **Với thông tin hiện có, đi nhánh nào?**

Event-based gateway loại độc quyền trả lời: **Trong các sự kiện đang chờ, sự kiện nào xảy ra trước để xác định hướng đi?**

Ví dụ minh họa độc lập, giả định doanh nghiệp đã gửi yêu cầu xác nhận lịch hẹn cho khách hàng. Quy trình cần chờ:

- Một thông điệp phản hồi xác nhận từ khách hàng.
- Hoặc bộ định thời hết hạn sau 15 phút kể từ lúc bắt đầu chờ.

Khoảng 15 phút là giả định của ví dụ, không phải thời hạn được cung cấp cho quy trình duyệt chi.

Sơ đồ chữ minh họa logic:

```text
Gửi yêu cầu xác nhận
          |
          v
Event-based gateway
          |
          +--> Bắt thông điệp phản hồi --> Ghi nhận phản hồi
          |
          +--> Bắt sự kiện timer 15 phút --> Ghi nhận quá hạn phản hồi

Hai đường thay thế nhau có thể hợp lại bằng XOR ở bước tiếp theo phù hợp.
```

### 7.2. Các nhánh đi đến phần tử chờ phù hợp

Sau event-based gateway, dùng phần tử nhận/chờ được BPMN cho phép, chẳng hạn intermediate catching message event, intermediate catching timer event hoặc receive task thích hợp. Trong ví dụ này, hai nhánh đi đến hai catching event: thông điệp và timer.

Không vẽ trực tiếp hai task thông thường **Phản hồi** và **Hết hạn** rồi kỳ vọng gateway tự biết sự kiện nào thắng. Phải diễn đạt điểm nhận thông điệp hoặc điểm bắt timer.

Các đường đi ra từ gateway loại này không mang điều kiện dữ liệu như “số tiền < 20 triệu”. Lựa chọn được xác định bởi sự kiện, không phải kết quả đánh giá các biểu thức ngưỡng tiền.

### 7.3. Sự kiện thắng cuộc hủy các chờ cạnh tranh trong lần chờ đó

Với event-based gateway loại độc quyền:

- Phản hồi đến sau 3 phút: đường phản hồi tiếp tục; chờ timer cạnh tranh của lần chờ đó bị hủy.
- Không phản hồi trước lúc timer 15 phút được kích hoạt: đường quá hạn tiếp tục; chờ phản hồi cạnh tranh của lần đó bị hủy.

Điều này không có nghĩa mọi phản hồi đến muộn đều bị xóa khỏi hệ thống hoặc tự động bị xử lý theo một chính sách nào đó. Nếu khách hàng phản hồi ở phút 18 sau khi nhánh quá hạn đã chạy, cách tiếp nhận phản hồi muộn phải được xác định trong phạm vi nghiệp vụ và thiết kế liên quan.

Nếu hai sự kiện gần như đồng thời, BA không nên tự đặt một thứ tự ưu tiên không có trong dữ kiện. Cần làm rõ yêu cầu và cách hệ thống ghi nhận, xử lý tranh chấp tại ranh giới thời gian khi trường hợp đó có ý nghĩa.

### 7.4. Thông điệp phải đến đúng phiên chờ

Thông điệp phản hồi cần được liên kết với yêu cầu và phiên quy trình phù hợp, chẳng hạn bằng mã yêu cầu xác nhận. Một thông điệp hợp lệ về nội dung nhưng thuộc yêu cầu khác không được coi là phản hồi cho phiên hiện tại.

Mô hình gateway cũng không tự bảo đảm cách lưu giữ thông điệp đến trước khi quy trình bắt đầu chờ. Nếu tình huống đó có thể xảy ra, cần làm rõ cơ chế tiếp nhận và liên kết thông điệp. Không mặc định rằng ký hiệu gateway đã giải quyết lưu trữ, chống gửi trùng hay mọi vấn đề tích hợp.

Trong mô hình cộng tác, khách hàng có thể được thể hiện bằng pool riêng. Message flow từ khách hàng đi đến phần tử nhận thông điệp của doanh nghiệp; gateway vẫn được nối với các phần tử trong process bằng sequence flow.

## 8. Áp dụng vào quy trình duyệt phiếu đề nghị chi

### 8.1. Dữ kiện bắt buộc

Dùng quy tắc sau cho bài thực hành duyệt chi:

1. Kiểm tra trước tiên: số tiền phải là **số nguyên dương**. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt qua kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận duyệt.
   - Từ **20.000.000 đồng**, kể cả đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Các dữ kiện này chưa quy định người kiểm tra là ai, cơ chế ủy quyền, nội dung quyết định chấp thuận/từ chối hoặc cách thanh toán. Không bổ sung chúng như chính sách mặc định.

### 8.2. Giả định phục vụ mô hình

Để minh họa trách nhiệm, bài học giả định:

- Các vai trò nằm trong một pool doanh nghiệp, phân thành lane Người đề nghị, Kế toán tiếp nhận, Trưởng bộ phận và Giám đốc.
- Kế toán tiếp nhận thực hiện kiểm tra và phân công.
- Phiếu sai số tiền được trả lại để sửa rồi gửi kiểm tra lại.
- Phiếu thiếu chứng từ được bổ sung rồi kiểm tra lại đầu vào trước khi chọn cấp.
- Mô hình kết thúc khi cấp phù hợp hoàn tất quyết định; chưa mô tả thanh toán.

Đây là các lựa chọn để dựng bài tập, không phải nội dung nghiệp vụ bổ sung đã được xác nhận.

### 8.3. Ba điểm tách độc quyền liên tiếp

| Điểm | Dữ liệu trước gateway | Các đường đi |
|---|---|---|
| G1: Số tiền hợp lệ? | Kết quả task Kiểm tra số tiền | Không: trả sửa số tiền; Có: kiểm tra chứng từ |
| G2: Đủ chứng từ? | Kết quả task Kiểm tra chứng từ | Không: trả bổ sung; Có: đến G3 |
| G3: Số tiền thuộc ngưỡng nào? | Số tiền đã hợp lệ; hồ sơ đã đủ chứng từ | < 20.000.000: trưởng bộ phận; >= 20.000.000: giám đốc |

Cả ba điểm dùng XOR vì một lần đi qua mỗi điểm chỉ có một kết quả tương ứng. G1 và G2 không thể đổi thành AND để “kiểm tra nhanh hơn”, vì dữ kiện yêu cầu kiểm tra số tiền trước và chỉ xử lý bước chứng từ tiếp theo khi số tiền hợp lệ.

Sơ đồ chữ dưới đây minh họa logic, không thay thế bản vẽ BPMN đầy đủ:

```text
Người đề nghị gửi phiếu
          |
          v
Kiểm tra số tiền --> XOR G1: Số tiền nguyên dương?
                          |
                          +-- Không --> Trả sửa số tiền --> Gửi kiểm tra lại
                          |
                          +-- Có --> Kiểm tra chứng từ
                                           |
                                           v
                                  XOR G2: Đủ chứng từ?
                                           |
                                           +-- Không --> Trả bổ sung --> Gửi kiểm tra lại
                                           |
                                           +-- Có --> XOR G3: Ngưỡng tiền?
                                                          |
                                                          +-- < 20.000.000
                                                          |   --> Phân công trưởng bộ phận
                                                          |   --> Trưởng bộ phận quyết định
                                                          |
                                                          +-- >= 20.000.000
                                                              --> Phân công giám đốc
                                                              --> Giám đốc quyết định

Hai nhánh cấp duyệt --> XOR hợp --> Hoàn tất quyết định
```

Hai đường gửi kiểm tra lại quay về task Kiểm tra số tiền. Bước chọn cấp chưa được tạo khi đầu vào không đạt. Đối với phiếu đúng 20.000.000 đồng nhưng thiếu chứng từ, quy trình dừng ở nhánh bổ sung của G2 trong lần gửi hiện tại; không đi trước đến nhánh giám đốc của G3.

### 8.4. Vì sao không dùng ba loại còn lại để chọn cấp duyệt?

| Lựa chọn không phù hợp tại G3 | Vấn đề |
|---|---|
| AND | Kích hoạt cả trưởng bộ phận và giám đốc, trái quy tắc một cấp theo ngưỡng |
| OR | Không diễn đạt trực tiếp việc hai nhánh loại trừ nhau; dễ làm người đọc nghĩ có trường hợp cần cả hai |
| Event-based | Cấp duyệt đã được xác định từ dữ liệu số tiền, không do ai phản hồi trước hoặc sự kiện nào xảy ra trước |

Cũng không dùng AND hợp ở cuối hai nhánh duyệt: mỗi phiếu chỉ có token từ một nhánh, nên việc chờ cả hai không phù hợp. XOR hợp cho phép nhánh được chọn đi tiếp mà không chờ cấp không được phân công.

Nếu sau này có quy tắc mới yêu cầu hai thẩm định độc lập hoặc chờ phản hồi trong một thời hạn, BA phải khảo sát và thêm đúng cấu trúc tương ứng. Không suy ra các quy tắc đó từ tên gateway hoặc tự thêm vào bài toán hiện tại.

## 9. Nối gateway với dữ liệu đo lường

Gateway G3 thể hiện cấp phải được chọn; dữ liệu thực tế cho biết cấp nào đã được phân công. So sánh hai bên giúp phát hiện sai cấp. Thời điểm phân công và thời điểm bắt đầu xem xét giúp phân biệt chờ hàng đợi với thời gian xử lý.

Bài thực hành dùng quy ước:

```text
Thời gian chờ tại hàng đợi duyệt
  = Thời điểm thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa phiếu vào hàng đợi

Tỷ lệ sai cấp
  = Số phiếu đủ điều kiện bị phân công sai ở lần phân công đầu
    / Số phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

“Đủ điều kiện” nghĩa là số tiền nguyên dương và đủ chứng từ tại lúc phân công. Việc sửa cấp sau đó không xóa lỗi lần phân công đầu. Phiếu chưa đủ điều kiện mà đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số này.

| Dữ liệu cần có | Nơi gắn với mô hình | Mục đích |
|---|---|---|
| Số tiền và kết quả kiểm tra | Trước G1 | Xác định đầu vào hợp lệ |
| Kết quả chứng từ tại thời điểm liên quan | Trước G2 | Xác định được phép chọn cấp hay chưa |
| Cấp theo quy tắc | Nhánh đúng của G3 | Căn cứ đối chiếu |
| Cấp và thời điểm phân công lần đầu | Task phân công sau G3 | Đánh giá sai cấp và bắt đầu khoảng chờ |
| Thời điểm thực tế bắt đầu xem xét | Bắt đầu task xem xét của cấp được phân công | Kết thúc khoảng chờ |
| Thời điểm hoàn tất quyết định | Kết thúc task xem xét/quyết định | Phân tích thời gian xử lý, không thay thế lúc bắt đầu xem xét |

Phiếu đang chờ tại thời điểm chốt cần được báo số lượng và tuổi hàng đợi, không coi là thời gian chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu dấu thời gian là lỗi dữ liệu khác với chưa bắt đầu. Nếu không có phiếu đủ điều kiện đã phân công, tỷ lệ sai cấp chưa xác định vì mẫu số bằng 0.

Thời gian chuẩn bị, sửa số tiền hoặc bổ sung chứng từ không nằm trong khoảng chờ duyệt đã định nghĩa. Nếu cần đo, hãy tạo chỉ tiêu riêng. Không dùng timer trong event-based gateway chỉ để biểu diễn một phép đo thời gian; timer là sự kiện làm thay đổi đường đi khi thời hạn được kích hoạt.

## 10. Cách chọn gateway khi khảo sát yêu cầu

Trước khi vẽ, BA có thể dùng chuỗi câu hỏi sau:

1. **Quyết định dựa trên dữ liệu hiện có hay sự kiện chưa xảy ra?** Nếu phải chờ thông điệp hoặc timer cạnh tranh, xem xét event-based gateway với các phần tử chờ phù hợp.
2. **Nếu dựa trên dữ liệu, một lần xử lý có thể chạy nhiều nhánh không?** Nếu chỉ một nhánh, xem xét XOR.
3. **Nếu nhiều nhánh, tất cả đều bắt buộc hay chỉ các nhánh có điều kiện đúng?** Tất cả bắt buộc gợi ý AND; tập nhánh thay đổi theo điều kiện gợi ý OR.
4. **Sau khi tách, bước tiếp theo cần chờ những kết quả nào?** Chọn cách hợp theo ngữ nghĩa, không theo hình thức đối xứng.
5. **Có trường hợp không nhánh nào đúng hoặc không sự kiện mong đợi nào đến không?** Làm rõ nhánh mặc định, thời hạn hoặc cách xử lý tương ứng nếu nghiệp vụ yêu cầu.

Không phải điểm tách nào cũng bắt buộc phải có một gateway hợp đối xứng ngay phía sau. Tuy nhiên, mỗi đường đi phải có ý nghĩa rõ ràng, nhất là khi có nhiều token có thể đến cùng một task.

Đối với điều kiện dữ liệu, nên ghi biểu thức hoặc mô tả có thể kiểm tra được. “Phiếu nhỏ” kém rõ hơn “số tiền < 20.000.000 đồng”. Với điều kiện thời gian, cần xác định mốc bắt đầu và đơn vị. “Đợi một lúc” không đủ để đặc tả timer.

## 11. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Lần theo gateway trong duyệt chi

Dùng đúng quy tắc ở mục 8.1. Mỗi phiếu là một trường hợp độc lập tại lần gửi hiện tại.

| Mã phiếu | Số tiền, đồng | Chứng từ |
|---|---:|---|
| P01 | 0 | Đủ |
| P02 | 19.500.000,5 | Thiếu |
| P03 | 19.999.999 | Đủ |
| P04 | 20.000.000 | Đủ |
| P05 | 20.000.000 | Thiếu |
| P06 | 25.000.000 | Đủ |

Yêu cầu:

1. Chỉ ra các gateway mà mỗi phiếu thực sự đi đến.
2. Nêu hướng xử lý tiếp theo và cấp duyệt nếu đã được phép chọn.
3. Giải thích tại sao P02 không được đi thẳng sang nhánh bổ sung chứng từ.
4. Giải thích sự khác nhau giữa P04 và P05.
5. Chọn loại gateway hợp cuối hai nhánh duyệt và giải thích có phải chờ cả hai cấp hay không.

### Bài 2. Chọn loại gateway và dự đoán số lần đi tiếp

Các tình huống sau độc lập với nhau và không bổ sung quy tắc cho duyệt chi.

| Tình huống | Dữ kiện |
|---|---|
| A | Bảng tổng hợp bắt buộc có cả số liệu doanh thu và chi phí; hai phần có thể thu thập độc lập |
| B | Thông báo gửi email nếu email đủ điều kiện, SMS nếu SMS đủ điều kiện; cả hai có thể cùng đủ điều kiện |
| C | Sau khi gửi yêu cầu xác nhận lịch hẹn, chờ phản hồi hoặc timer 15 phút, sự kiện xảy ra trước quyết định hướng đi |
| D | Chỉ một trong hai nhánh nghiệp vụ được chọn, nhưng điểm hợp lại là AND với hai đường vào |
| E | Hai nhánh đều được kích hoạt bằng AND, nhưng điểm hợp lại là XOR; mỗi nhánh trả về một token |

Với A, B và C, chọn gateway tách và cách hợp/tiếp tục phù hợp. Với B, nêu cách xử lý nếu không kênh nào đủ điều kiện theo ví dụ đã cho. Với D và E, dự đoán hậu quả thay vì chỉ nêu “sai gateway”.

### Bài 3. Chạy các trường hợp bao hàm và dựa trên sự kiện

Phần kênh thông báo:

| Trường hợp | Email đủ điều kiện | SMS đủ điều kiện |
|---|---|---|
| K01 | Có | Không |
| K02 | Không | Có |
| K03 | Có | Có |
| K04 | Không | Không |

Hãy liệt kê các nhánh được kích hoạt và những nhánh cần chờ tại OR hợp. Sử dụng nhánh mặc định **Ghi nhận không có kênh phù hợp** cho K04.

Phần chờ xác nhận lịch hẹn, giả định bộ chờ bắt đầu tại thời điểm 0:

- C01: phản hồi được tiếp nhận ở phút 3.
- C02: không có phản hồi trước khi timer phút 15 được kích hoạt.
- C03: timer đã được kích hoạt ở phút 15, phản hồi đến ở phút 18.

Nêu nhánh thắng của mỗi lần chờ. Với C03, chỉ rõ điều gì có thể kết luận từ gateway và điều gì cần yêu cầu bổ sung.

### Bài 4. Đối chiếu cấp duyệt và hàng đợi

Các thời điểm thuộc cùng ngày, tính theo giờ lịch; chốt báo cáo lúc **10:00**. Dữ liệu này độc lập với Bài 1.

| Mã | Số tiền, đồng | Chứng từ lúc phân công | Cấp phân công lần đầu | Lúc phân công | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| H04 | 12.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa bắt đầu tại 10:00 |
| H05 | 20.000.000 | Thiếu | Giám đốc | 09:30 | Chưa bắt đầu tại 10:00 |

Yêu cầu:

1. Tính tỷ lệ sai cấp theo quy ước mục 9.
2. Tính thời gian chờ cho các phiếu đủ điều kiện có đủ dữ liệu và trung bình trên tập đó.
3. Báo riêng phiếu đủ điều kiện đang chờ và lỗi kiểm soát đầu vào.
4. Nêu vì sao không thể thêm H04 và H05 vào trung bình bằng cách gán thời gian chờ bằng 0.

## 12. Tự đối chiếu

### Đối chiếu Bài 1

| Phiếu | Đường đi qua các điểm kiểm soát | Xử lý tiếp |
|---|---|---|
| P01 | G1: không hợp lệ | Trả sửa số tiền theo giả định bài học; chưa kiểm tra tiếp để chọn cấp |
| P02 | G1: không hợp lệ vì có phần thập phân | Trả sửa số tiền; chưa đến G2 hoặc G3 |
| P03 | G1: hợp lệ → G2: đủ → G3: dưới 20 triệu | Phân công trưởng bộ phận |
| P04 | G1: hợp lệ → G2: đủ → G3: từ 20 triệu | Phân công giám đốc |
| P05 | G1: hợp lệ → G2: thiếu | Trả bổ sung chứng từ; chưa đến G3 |
| P06 | G1: hợp lệ → G2: đủ → G3: từ 20 triệu | Phân công giám đốc |

P02 không vượt qua điều kiện số nguyên dương. Không ưu tiên xử lý chứng từ trước và không làm tròn 19.500.000,5 đồng thành số nguyên để chọn cấp.

P04 đủ điều kiện nên đúng 20.000.000 đồng thuộc giám đốc. P05 có cùng số tiền nhưng thiếu chứng từ, vì vậy chưa được phân công giám đốc trong lần gửi này.

Cuối hai nhánh duyệt có thể dùng XOR hợp. Một phiếu chỉ đi một nhánh nên không đợi cả trưởng bộ phận và giám đốc.

### Đối chiếu Bài 2

| Tình huống | Cách xử lý phù hợp hoặc hậu quả |
|---|---|
| A | AND tách kích hoạt cả hai phần thu thập; AND hợp chờ đủ hai đường rồi mới lập bảng tổng hợp |
| B | OR tách chọn tất cả kênh có điều kiện đúng; OR hợp chờ các nhánh được kích hoạt trong cấu trúc này; không kênh nào đúng thì đi nhánh mặc định |
| C | Event-based gateway loại độc quyền, theo sau là catching message event và catching timer event; sau xử lý của nhánh thắng có thể hợp bằng XOR nếu cần cùng đi tiếp |
| D | AND hợp chờ token trên đường không được XOR kích hoạt, nên luồng có thể không tiếp tục; với quy tắc một nhánh, cần cách hợp không đồng bộ phù hợp |
| E | XOR hợp không chờ, mỗi token đến đều đi tiếp; task phía sau có thể chạy hai lần thay vì một lần sau khi đủ hai kết quả |

Đối xứng hình vẽ không phải mục tiêu cuối cùng. A cần đủ hai kết quả nên đồng bộ; B cần chờ tập kết quả được chọn; C chỉ có một sự kiện thắng trong lần chờ.

### Đối chiếu Bài 3

| Trường hợp | Nhánh được kích hoạt | OR hợp cần chờ |
|---|---|---|
| K01 | Email | Email, không chờ SMS |
| K02 | SMS | SMS, không chờ email |
| K03 | Email và SMS | Cả email và SMS |
| K04 | Nhánh mặc định ghi nhận không có kênh phù hợp | Nhánh mặc định, không chờ email hoặc SMS |

K03 thể hiện lý do dùng OR thay vì XOR. K01 và K02 thể hiện lý do không dùng AND tách hoặc AND hợp cho toàn bộ các đường kênh trong ví dụ.

Với phần sự kiện:

- C01: phản hồi ở phút 3 thắng, nhánh phản hồi tiếp tục; chờ timer cạnh tranh của lần đó bị hủy.
- C02: timer phút 15 thắng, nhánh quá hạn tiếp tục; chờ phản hồi cạnh tranh của lần đó bị hủy.
- C03: nhánh quá hạn đã thắng ở phút 15. Gateway này không tự mở lại nhánh phản hồi ở phút 18. Cần làm rõ yêu cầu xử lý phản hồi muộn, cách liên kết thông điệp và trạng thái của yêu cầu; không tự kết luận phản hồi bị xóa hoặc vẫn được xử lý như đúng hạn.

### Đối chiếu Bài 4

H01 đến H04 là bốn phiếu đủ điều kiện đã được phân công lần đầu. H02 sai cấp vì đúng 20.000.000 đồng phải thuộc giám đốc:

```text
Tỷ lệ sai cấp = 1 / 4 × 100% = 25%
```

H05 thiếu chứng từ tại lúc phân công nên là một lỗi kiểm soát đầu vào. Theo quy ước đã cho, H05 không thuộc tử số hoặc mẫu số tỷ lệ sai cấp.

Thời gian chờ đã quan sát đủ hai mốc của nhóm đủ điều kiện:

| Phiếu | Thời gian chờ |
|---|---:|
| H01 | 10 phút |
| H02 | 20 phút |
| H03 | 30 phút |

Trung bình trên ba phiếu có đủ hai mốc là **(10 + 20 + 30) / 3 = 20 phút**. Việc tính thời gian cho H02 không xóa lỗi phân công sai cấp của phiếu đó.

H04 là một phiếu đủ điều kiện đang chờ tại 10:00, tuổi hàng đợi **40 phút**. Chưa có thời điểm bắt đầu xem xét nên chưa có khoảng chờ kết thúc để đưa vào trung bình trên. Gán bằng 0 sẽ làm sai số đo.

H05 phải được báo ở nhóm lỗi đầu vào, thay vì gộp vào nhóm đủ điều kiện đang chờ hoặc trung bình chờ duyệt. Cách phân nhóm này giúp phân biệt lỗi đi sai qua G2 với lỗi chọn sai nhánh tại G3.

## 13. Từ gateway đến yêu cầu có thể nghiệm thu

Trong tài liệu BA, mỗi điểm rẽ nhánh nên đi kèm nguồn dữ liệu, điều kiện chọn, trường hợp biên và hướng xử lý khi không có lựa chọn hợp lệ. Với điểm hợp, cần nêu rõ có đồng bộ hay không và kết quả nào phải hoàn tất trước khi đi tiếp. Với event-based gateway, cần nêu sự kiện đang chờ, mốc timer, dữ liệu liên kết thông điệp và cách xử lý trường hợp ngoài phiên chờ nếu có yêu cầu.

Nhờ đó, nhóm triển khai và nghiệm thu có thể kiểm tra hành vi cụ thể: phiếu thiếu chứng từ chưa được phân công, số tiền đúng 20 triệu đi giám đốc, hai nhánh bắt buộc không bị bỏ sót, bước sau không chạy lặp vì hợp luồng sai, và phản hồi muộn không bị diễn giải tùy ý. Gateway lúc này trở thành phần diễn đạt logic nghiệp vụ có thể kiểm chứng của quy trình.
