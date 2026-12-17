# Phân tích funnel để tìm bước chuyển đổi bị mất người dùng

> **Trọng tâm bài học:** Dùng funnel để xác định chuyển bước và nhóm người dùng cần điều tra, rồi chuyển phát hiện thành một quyết định sản phẩm có thể kiểm chứng. **Nguyên tắc cốt lõi:** Chốt hợp đồng đo lường và kiểm tra dữ liệu trước khi diễn giải điểm rơi; tỷ lệ thấp là tín hiệu cần giải thích, không phải bằng chứng tự thân về nguyên nhân hay giải pháp.

## Mục tiêu học tập

- Thiết kế funnel có điểm vào, điểm kết thúc, đơn vị đếm và cửa sổ quan sát rõ ràng.
- Tính tỷ lệ chuyển bước, tỷ lệ rơi rụng và tỷ lệ hoàn tất toàn hành trình từ các tập đếm nhất quán.
- Phân biệt điểm rơi thật của trải nghiệm với sai lệch do dữ liệu, thời gian và cách chọn tập người dùng.
- Khoanh vùng theo phân khúc, ước lượng cơ hội và thiết kế bước kiểm chứng tiếp theo.

Một tỷ lệ chuyển đổi toàn sản phẩm giảm không cho biết đội ngũ nên sửa điều gì. Người dùng có thể không tìm thấy lựa chọn phù hợp, gặp khó ở một biểu mẫu, không tin vào mức phí hoặc đã hoàn thành tác vụ nhưng hệ thống đo lường không ghi nhận. Phân tích funnel giúp thu hẹp vị trí cần điều tra bằng cách theo dõi một chuỗi hành vi hướng tới kết quả có giá trị.

Trong quản trị sản phẩm, funnel không chỉ phục vụ báo cáo. Nó nối vấn đề của người dùng với một giả thuyết có thể kiểm chứng, giúp so sánh cơ hội cải thiện và xác định cách đánh giá sau khi ra mắt thay đổi. Tuy nhiên, funnel chỉ mô tả **ai đi tới đâu trong một định nghĩa cụ thể**; nó không tự giải thích động cơ và không chứng minh nguyên nhân.

Các tên sản phẩm, số liệu và tình huống dưới đây đều là ví dụ giả định để học cách phân tích, không phải kết quả của một doanh nghiệp thực tế.

## 1. Bắt đầu từ quyết định sản phẩm, không bắt đầu từ biểu đồ

Funnel là một chuỗi các bước được xác định trước, chẳng hạn:

```text
Xem dịch vụ → Chọn lịch → Mở phần thanh toán → Gửi yêu cầu → Đặt lịch được xác nhận
```

Một funnel hữu ích cần trả lời được bốn câu hỏi:

1. Người dùng đang muốn đạt kết quả gì?
2. Kết quả nào thể hiện sản phẩm đã cung cấp được giá trị đó?
3. Những bước nào thực sự cần thiết trên đường tới kết quả?
4. Đội ngũ sẽ đưa ra quyết định gì nếu một bước có vấn đề?

Ví dụ, ứng dụng đặt lịch **Hẹn Thuận** muốn người dùng đặt được buổi tư vấn đầu tiên. Số lượt bấm nút “Đặt lịch” chưa phải kết quả cuối: người dùng vẫn có thể hết chỗ, lỗi thanh toán hoặc không nhận được xác nhận. Vì vậy, sự kiện cuối nên phản ánh trạng thái đặt lịch được hệ thống nghiệp vụ xác nhận, không chỉ phản ánh một cú bấm trên giao diện.

Câu hỏi phân tích tốt:

> Với những tài khoản đủ điều kiện đang thực hiện luồng đặt lịch đầu tiên, bước nào có tổn thất chuyển đổi đáng điều tra nhất trong vòng 24 giờ, và bằng chứng tiếp theo cần thu thập là gì?

Câu hỏi này tốt hơn “Tại sao conversion thấp?” vì đã làm rõ hành trình, tập phân tích, giới hạn thời gian và mục đích sử dụng kết quả.

### Sơ đồ quy trình từ câu hỏi tới quyết định

```mermaid
flowchart TD
    A["Xác định câu hỏi và quyết định sản phẩm"] --> B["Chốt hợp đồng đo lường"]
    B --> C["Kiểm tra định danh, thứ tự và dữ liệu trễ"]
    C --> D{"Dữ liệu đủ tin cậy?"}
    D -->|Chưa| E["Sửa phép đo và đối soát lại"]
    E --> C
    D -->|Có| F["Tính điểm rơi và phân khúc"]
    F --> G["Lập giả thuyết và ước lượng cơ hội"]
    G --> H["Kiểm chứng bằng vận hành, nghiên cứu hoặc thử nghiệm"]
    H --> I["Quyết định ưu tiên và theo dõi chỉ số bảo vệ"]
```

Nhánh quay lại kiểm tra dữ liệu ngăn đội ngũ thiết kế lại một màn hình chỉ vì sự kiện bị mất. Điểm kết thúc của quy trình là một quyết định có điều kiện, không phải một biểu đồ đã xuất xong.

### Funnel không phải toàn bộ bản đồ hành trình

Hành trình thực tế thường có nhánh rẽ, quay lại và chuyển thiết bị. Funnel là một mô hình đơn giản hóa để trả lời một câu hỏi. Không nên ép mọi người dùng phải đi qua một trang hoặc màn hình chỉ vì trang đó dễ đo.

Chẳng hạn, người đã lưu thẻ có thể đi thẳng đến xác nhận mà không mở biểu mẫu nhập thẻ. Nếu bắt buộc sự kiện “nhập số thẻ” trong funnel chung, đội ngũ sẽ báo người dùng rơi rụng dù họ đã đặt lịch thành công. Hãy dùng một bước nghiệp vụ chung như “gửi yêu cầu đặt lịch”, hoặc tách các nhánh có bản chất khác nhau.

## 2. Viết hợp đồng đo lường trước khi tính tỷ lệ

Một biểu đồ đẹp nhưng không có định nghĩa chung rất dễ dẫn đến quyết định sai. Trước khi truy vấn hoặc mở công cụ phân tích, hãy ghi lại hợp đồng đo lường đủ để người khác tính lại cùng một kết quả.

### 2.1. Hợp đồng của ví dụ Hẹn Thuận

| Thành phần | Quy định trong ví dụ |
|---|---|
| Mục tiêu | Xác định điểm nghẽn của lần đặt lịch đầu để chọn vấn đề cần kiểm chứng |
| Đơn vị báo cáo | Tài khoản; mỗi tài khoản chỉ chọn một luồng đặt lịch đầu tiên đủ điều kiện |
| Điều kiện vào tập | Đã đăng nhập, chưa có lịch đặt được xác nhận trước đó, ở thị trường sản phẩm hỗ trợ, thấy trang chi tiết có khung giờ có thể chọn tại thời điểm vào |
| Điểm bắt đầu | Lần đầu phát sinh `service_detail_viewed` đủ điều kiện trong kỳ vào funnel |
| Điểm kết thúc | `booking_confirmed` hợp lệ, gắn với luồng đã chọn |
| Thứ tự | Các bước phải diễn ra theo thứ tự; được có các sự kiện khác xen giữa và được thử lại trong cùng luồng |
| Cửa sổ chuyển đổi | Từ thời điểm vào luồng đến hết 24 giờ sau đó, không tính theo ngày lịch |
| Kỳ vào funnel | Một tuần; các bước tiếp theo có thể nằm ngoài tuần đó nếu vẫn trong cửa sổ |
| Điều kiện chốt báo cáo | Mọi tài khoản trong kỳ đã có đủ 24 giờ quan sát, cộng thời gian chờ dữ liệu về trễ |
| Liên kết hành trình | Dùng `booking_flow_id` và định danh tài khoản để tránh nối nhầm các lần đặt khác nhau |
| Phân khúc thiết bị | Thiết bị tại điểm vào luồng; giữ nguyên nhãn này xuyên suốt báo cáo |
| Loại trừ | Tài khoản thử nghiệm nội bộ, bot đã nhận diện, bản ghi trùng và sự kiện không hợp lệ theo quy tắc đã thống nhất |

**Giới hạn cần ghi ngay cạnh kết quả:** báo cáo này đo việc hoàn tất **luồng đầu tiên đã chọn**, không đo “tài khoản cuối cùng có đặt được lịch ở bất kỳ lần thử nào hay không”. Người chuyển sang một luồng khác rồi thành công có thể không được tính hoàn tất trong funnel này. Nếu câu hỏi kinh doanh là chuyển đổi của tài khoản qua mọi lần thử, phải thiết kế một funnel khác và đặt tên khác.

Không có một cửa sổ 24 giờ đúng cho mọi sản phẩm. Đặt đồ ăn, mua phần mềm doanh nghiệp và hoàn tất khóa học có nhịp sử dụng khác nhau. Chọn cửa sổ dựa trên chu kỳ tác vụ và phân bố thời gian hoàn tất, rồi giữ ổn định khi so sánh hoặc công bố rõ thay đổi.

### 2.2. Chọn đơn vị đếm đúng câu hỏi

- **Người dùng hoặc tài khoản:** phù hợp khi hỏi bao nhiêu người đạt được kết quả. Cần quy tắc gộp định danh và cách xử lý nhiều lần thử.
- **Phiên:** phù hợp với hiệu quả trong một lần truy cập. Một người quay lại ba phiên có thể xuất hiện ba lần.
- **Luồng hoặc lần thử:** phù hợp để phân tích tác vụ và lỗi trên từng lần thực hiện. Cần một mã luồng ổn định.
- **Đơn hàng hoặc giao dịch:** phù hợp với hoàn tất xử lý nghiệp vụ, không thay thế cho số người.

Không lấy 1.000 lượt mở biểu mẫu chia cho 800 người xem trang rồi gọi đó là tỷ lệ chuyển đổi người dùng. Tử số và mẫu số phải cùng đơn vị và cùng quy tắc chọn tập. Trong ví dụ này, các số đếm vừa đại diện cho số tài khoản vừa đại diện cho số luồng được chọn vì mỗi tài khoản đóng góp đúng một luồng.

### 2.3. Funnel đóng, funnel mở và thứ tự

**Funnel đóng** chỉ nhận người bắt đầu từ bước đầu đã định nghĩa. Nó phù hợp để đo mức hoàn tất của một hành trình cụ thể. **Funnel mở** cho phép người dùng đi vào ở bước sau, hữu ích để khám phá nhiều điểm vào nhưng không có cùng mẫu số với funnel đóng.

Cũng cần phân biệt:

- **Có thứ tự:** phải chọn lịch trước khi gửi yêu cầu, nhưng giữa hai bước có thể xem chính sách hủy.
- **Liền kề nghiêm ngặt:** hai sự kiện phải đứng sát nhau trong nhật ký. Cách này thường quá chặt với hành vi giao diện vì có nhiều sự kiện phụ xen giữa.
- **Không xét thứ tự:** chỉ cần từng sự kiện đã xảy ra. Cách này có thể đếm một hành trình không hề tồn tại, chẳng hạn dùng một lần thanh toán cũ để ghép với một lần xem dịch vụ mới.

Tên các chế độ có thể khác nhau giữa công cụ. Điều quan trọng là mô tả chính xác quy tắc tính, thay vì cho rằng mọi biểu đồ mang tên “funnel” đều tương đương.

## 3. Thiết kế sự kiện để đo hành vi thật

Một sự kiện nên tương ứng với một hành vi hoặc thay đổi trạng thái rõ ràng, có điều kiện phát sinh có thể kiểm tra.

| Bước | Sự kiện minh họa | Khi nào được ghi nhận? |
|---|---|---|
| 1 | `service_detail_viewed` | Trang chi tiết đã hiển thị hợp lệ và có ít nhất một khung giờ có thể chọn |
| 2 | `slot_selected` | Người dùng chọn một khung giờ hợp lệ trong luồng |
| 3 | `checkout_started` | Phần kiểm tra thông tin và thanh toán sẵn sàng để dùng, không chỉ vừa nhận yêu cầu mở |
| 4 | `booking_submitted` | Ứng dụng đã gửi yêu cầu đặt lịch hợp lệ cho hệ thống xử lý |
| 5 | `booking_confirmed` | Hệ thống nghiệp vụ chuyển lịch đặt sang trạng thái xác nhận thành công |

Đừng trộn `confirm_button_clicked` với `booking_confirmed`. Sự kiện đầu đo ý định gửi; sự kiện sau đo kết quả. Tên gọi gần giống nhau có thể che giấu một khoảng cách lớn về ý nghĩa.

### Thuộc tính tối thiểu cần cân nhắc

- `event_id`: nhận diện bản ghi để loại trùng khi truyền lại.
- `occurred_at` và `received_at`: phân biệt lúc sự kiện xảy ra với lúc hệ thống nhận được.
- Định danh tài khoản, `booking_flow_id` và mã yêu cầu hoặc giao dịch khi phù hợp.
- `service_id`, thị trường, phiên bản ứng dụng, nền tảng và phiên bản lược đồ sự kiện.
- Mã lỗi, trạng thái xử lý, phương thức thanh toán hoặc thời gian phản hồi nếu thực sự cần để kiểm chứng giả thuyết.

Mã bản ghi chỉ giúp loại trùng vận chuyển. Nếu cùng một thay đổi nghiệp vụ bị phát sinh thành hai sự kiện có hai `event_id` khác nhau, vẫn cần quy tắc nhận diện theo đối tượng và trạng thái nghiệp vụ. Ngược lại, không được xóa nhầm những lần thử lại hợp lệ chỉ vì chúng có cùng người dùng.

Giữ mã luồng ổn định qua thao tác quay lại hoặc thử lại nếu chúng vẫn thuộc cùng tác vụ. Nếu mã luồng đổi ở mỗi màn hình, funnel có thể đứt giả dù trải nghiệm không đứt. Nếu một tài khoản dùng nhiều thiết bị, cần biết hệ thống có nối được luồng đó hay không trước khi so sánh thiết bị.

Chỉ thu thập thuộc tính cần thiết, áp dụng quy định đồng ý và quyền truy cập của sản phẩm. Không đưa số thẻ, nội dung tư vấn, số điện thoại hoặc thông tin nhạy cảm vào tên sự kiện, URL hay trường lỗi chỉ để tiện phân tích.

## 4. Tính đúng ba loại tỷ lệ

Với funnel gồm các bước từ 1 đến k, gọi `Nᵢ` là số đơn vị đã tới bước i **sau khi đã thỏa các bước trước theo đúng hợp đồng**. Khi đó các tập lồng nhau và:

```text
Tỷ lệ chuyển bước i → i+1 = Nᵢ₊₁ / Nᵢ

Số rơi rụng ở bước i → i+1 = Nᵢ − Nᵢ₊₁

Tỷ lệ rơi rụng ở bước i → i+1 = (Nᵢ − Nᵢ₊₁) / Nᵢ

Tỷ lệ hoàn tất toàn funnel = Nₖ / N₁

Tỷ lệ tới bước i tính từ điểm vào = Nᵢ / N₁
```

Tỷ lệ chuyển bước và tỷ lệ tới bước tính từ điểm vào trả lời hai câu hỏi khác nhau. Nếu chỉ 42% người vào funnel tới bước gửi yêu cầu, điều đó không có nghĩa tỷ lệ từ mở thanh toán sang gửi yêu cầu là 42%.

Nếu mẫu số bằng 0, ghi “không có dữ liệu để tính” thay vì hiển thị 0%. Với funnel đóng, cùng đơn vị và cùng chuỗi điều kiện, số lượng không được tăng ở bước sau. Nếu tăng, cần kiểm tra định nghĩa, cách đếm hoặc thực tế công cụ đang hiển thị funnel mở.

### Ví dụ tính toán đầy đủ

Giả sử dữ liệu đã được kiểm tra và mọi luồng đều đủ thời gian quan sát:

| Bước đạt được | Số tài khoản | Chuyển từ bước trước | Rơi từ bước trước | Rơi / số ở bước trước | Tới bước / số vào |
|---|---:|---:|---:|---:|---:|
| Xem chi tiết đủ điều kiện | 10.000 | Không áp dụng | Không áp dụng | Không áp dụng | 100% |
| Chọn lịch | 8.200 | 82% | 1.800 | 18% | 82% |
| Mở thanh toán | 6.000 | 73,17% | 2.200 | 26,83% | 60% |
| Gửi yêu cầu | 4.200 | 70% | 1.800 | 30% | 42% |
| Được xác nhận | 2.100 | 50% | 2.100 | 50% | 21% |

Ba nhận xét đúng nhưng khác nhau:

1. **Chọn lịch → Mở thanh toán** mất nhiều tài khoản nhất về số tuyệt đối: 2.200.
2. **Gửi yêu cầu → Được xác nhận** có tỷ lệ rơi cao nhất: 50%.
3. Toàn funnel hoàn tất ở mức **21%** trong 24 giờ.

Không thể từ ba nhận xét này kết luận ngay rằng phải sửa bước cuối. Cần kiểm tra dữ liệu, nguyên nhân và khả năng can thiệp.

Tỷ lệ toàn funnel cũng bằng tích các tỷ lệ chuyển bước, khi dùng giá trị chưa làm tròn:

```text
(8.200/10.000) × (6.000/8.200) × (4.200/6.000) × (2.100/4.200)
= 2.100/10.000
= 21%
```

Đây là đẳng thức do các tỷ số triệt tiêu, **không đòi hỏi giả định các bước độc lập**. Giả định mạnh hơn chỉ xuất hiện khi dùng các tỷ lệ hiện tại để dự báo hiệu quả của một thay đổi tương lai.

### Điểm phần trăm không phải phần trăm tương đối

Nếu tỷ lệ xác nhận tăng từ 50% lên 60%:

- Tăng **10 điểm phần trăm**.
- Tăng tương đối `(60% − 50%) / 50% = 20%`.

Viết “tăng 10%” mà không nói rõ loại thay đổi sẽ khiến ước lượng cơ hội và mục tiêu bị hiểu sai.

## 5. Kiểm tra xem điểm rơi có phải do cách đo

Trước khi đưa một hạng mục vào lộ trình, hãy làm các kiểm tra sau.

### 5.1. Không trộn kỳ vào với kỳ xảy ra sự kiện

Giả sử một người mở thanh toán lúc gần cuối ngày Chủ nhật và được xác nhận sáng thứ Hai. Nếu báo cáo lấy số mở thanh toán trong tuần này chia cho số xác nhận cũng chỉ trong tuần này, hành trình đó bị cắt đôi.

Cách làm đúng cho câu hỏi hoàn tất hành trình là:

1. Chọn cohort theo thời điểm vào funnel, tức một nhóm cùng bắt đầu trong kỳ.
2. Theo dõi từng luồng trong 24 giờ tiếp theo, kể cả khi qua tuần mới.
3. Chờ thêm độ trễ thu thập dữ liệu trước khi chốt.

Đếm riêng sự kiện của mỗi bước trong một tuần vẫn có ích để quan sát lưu lượng vận hành, nhưng không tự tạo thành tỷ lệ chuyển đổi cohort.

### 5.2. Đừng kết luận với cohort chưa trưởng thành

Người mới vào cách đây 10 phút chưa có cùng cơ hội hoàn tất với người đã vào từ hôm qua. Đặt hai nhóm vào cùng một biểu đồ cuối ngày có thể tạo ra “sụt giảm” giả.

Có thể báo cáo riêng:

- Cohort đã đủ toàn bộ cửa sổ quan sát để so sánh chính thức.
- Cohort đang hình thành, được gắn nhãn tạm tính.
- Chuyển đổi tích lũy sau 10 phút, 1 giờ, 24 giờ cho các cohort có cùng tuổi quan sát.

Không tùy ý kéo dài cửa sổ chỉ để một chỉ số trông tốt hơn. Nếu cần đổi định nghĩa, tính lại chuỗi lịch sử tương thích hoặc hiển thị rõ điểm gãy phương pháp.

### 5.3. Đối soát với hệ thống nghiệp vụ

Nếu số xác nhận giảm đột ngột, hãy so sánh với số lịch đặt được xác nhận trong hệ thống xử lý, theo cùng mã luồng và khoảng thời gian tương ứng. Một số khả năng cần phân biệt:

- Lịch đặt thật vẫn ổn nhưng sự kiện phân tích bị thiếu sau khi phát hành phiên bản mới.
- Sự kiện đến chậm, đang xếp hàng hoặc bị loại do sai phiên bản lược đồ.
- Đồng hồ thiết bị sai làm thứ tự sự kiện đảo ngược.
- Bộ lọc chỉ giữ được một nền tảng hoặc một thị trường.
- Tỷ lệ kết nối định danh thay đổi sau màn hình đăng nhập.
- Dịch vụ thật gặp lỗi khiến người dùng không hoàn tất được.

Kiểm tra một số hành trình mẫu đã loại thông tin nhạy cảm: người thành công, người thất bại và người bị công cụ phân loại rơi rụng dù hệ thống nghiệp vụ xác nhận thành công. Mục tiêu là xác nhận phép đo trước khi giải thích trải nghiệm.

### 5.4. Đọc đúng nghĩa của “rơi rụng”

Trong funnel này, rơi rụng nghĩa là **không quan sát được bước tiếp theo theo các điều kiện đã chọn**. Nó có thể là:

- Người dùng từ bỏ do khó khăn.
- Người dùng đổi ý hợp lý hoặc đang so sánh.
- Hoàn tất sau 24 giờ hoặc ở một luồng khác.
- Chưa đủ điều kiện tiếp tục do hết chỗ.
- Đã đi tiếp nhưng hệ thống không nối hoặc ghi nhận được.

Không gọi tất cả những người này là “không hài lòng” hay “bị lỗi thanh toán” khi chưa có bằng chứng.

## 6. Phân khúc để tìm nơi vấn đề tập trung

Tỷ lệ tổng thể là điểm bắt đầu, không phải kết thúc. Phân khúc nên xuất phát từ giả thuyết có thể dẫn tới hành động, chẳng hạn:

- Nền tảng và phiên bản: nghi ngờ lỗi giao diện hoặc hồi quy sau phát hành.
- Người mới và người quay lại: nghi ngờ mức độ quen thuộc khác nhau.
- Nguồn thu hút: nghi ngờ lời hứa quảng cáo không khớp trải nghiệm.
- Phương thức thanh toán: nghi ngờ đường xử lý có vấn đề.
- Thị trường, loại dịch vụ hoặc tình trạng nguồn cung: nghi ngờ thiếu lựa chọn phù hợp.

### Phân khúc ví dụ theo thiết bị tại điểm vào

| Nhóm | Xem chi tiết | Chọn lịch | Mở thanh toán | Gửi yêu cầu | Xác nhận |
|---|---:|---:|---:|---:|---:|
| Di động | 8.000 | 6.400 | 4.600 | 3.000 | 1.200 |
| Máy tính | 2.000 | 1.800 | 1.400 | 1.200 | 900 |
| Tổng | 10.000 | 8.200 | 6.000 | 4.200 | 2.100 |

Ở bước cuối:

- Di động: `1.200 / 3.000 = 40%`.
- Máy tính: `900 / 1.200 = 75%`.
- Tổng: `2.100 / 4.200 = 50%`.

Không lấy trung bình đơn giản `(40% + 75%) / 2 = 57,5%`. Hai nhóm có mẫu số khác nhau. Tỷ lệ tổng phải lấy tổng tử số chia tổng mẫu số, tương đương trung bình có trọng số theo số gửi yêu cầu.

Khoảng cách giữa thiết bị là một tín hiệu cần điều tra, chưa chứng minh giao diện di động gây lỗi. Hai nhóm có thể khác phương thức thanh toán, mức giá, loại dịch vụ, chất lượng mạng hoặc mức sẵn sàng mua.

### Giữ mẫu số phù hợp khi chia nhóm

Thiết bị tại điểm vào có thể dùng để phân khúc toàn hành trình. Nhưng một thuộc tính chỉ biết ở bước thanh toán, chẳng hạn phương thức thanh toán đã chọn, không tự nhiên tồn tại cho người chưa tới bước đó.

Nếu muốn so sánh phương thức thanh toán, hãy nêu rõ mẫu số là nhóm đã đến bước lựa chọn và có lựa chọn hợp lệ. Không gán người chưa tới đó thành nhóm “không chọn” rồi diễn giải như một nguyên nhân thất bại từ đầu funnel.

### Cẩn thận với thay đổi cơ cấu và mẫu nhỏ

Tỷ lệ tổng có thể giảm vì tỷ trọng nhóm có chuyển đổi thấp tăng, ngay cả khi từng nhóm không xấu đi. Do đó, khi so sánh hai kỳ, xem cả tỷ lệ trong nhóm lẫn tỷ trọng của nhóm. Nếu cần một so sánh cùng cơ cấu, có thể tính thêm tỷ lệ chuẩn hóa theo một bộ trọng số cố định và ghi rõ đây không phải tỷ lệ thực tế của kỳ.

Ngược lại, một phân khúc có 4 người và 0 người thành công không đủ để kết luận nó là vấn đề ưu tiên của toàn sản phẩm. Luôn để số đếm cạnh tỷ lệ, quan sát qua nhiều cohort tương đương và dùng khoảng bất định khi ra quyết định. Việc mở hàng chục phân khúc cũng làm tăng khả năng gặp một chênh lệch ngẫu nhiên; các phát hiện khám phá cần được kiểm chứng lại.

## 7. Từ “bước rơi lớn” đến giả thuyết kiểm chứng được

Một bảng funnel chỉ ra vị trí. Để tìm vấn đề, cần kết hợp ít nhất ba lớp bằng chứng:

1. **Hành vi:** người dùng thường dừng hoặc lặp lại ở đâu?
2. **Vận hành:** lỗi, độ trễ, điều kiện nguồn cung hay thay đổi hệ thống nào cùng xuất hiện?
3. **Định tính:** người dùng đang cố làm gì và điều gì khiến họ không đi tiếp?

Ví dụ, tỷ lệ thấp ở “Mở thanh toán → Gửi yêu cầu” có thể liên quan tới phí phát sinh, biểu mẫu khó điền, thiếu phương thức thanh toán hoặc đơn giản là người dùng mở để xem tổng giá. Mỗi giả thuyết cần một phép kiểm tra riêng.

| Quan sát | Giả thuyết có thể kiểm chứng | Bằng chứng cần bổ sung |
|---|---|---|
| Rơi nhiều sau khi mở thanh toán | Tổng phí khác kỳ vọng hình thành trước đó | Thời điểm hiển thị phí, hành vi quay lại, phỏng vấn người không gửi yêu cầu |
| Bước cuối giảm riêng trên một phiên bản di động | Lỗi xử lý phản hồi khiến một số yêu cầu không hoàn tất hoặc không được ghi nhận | Đối soát trạng thái nghiệp vụ, log lỗi, tái hiện trên phiên bản liên quan |
| Nhiều người đổi khung giờ liên tục | Chỗ trống hiển thị không còn giữ được khi xác nhận | Tỷ lệ hết chỗ, thời gian từ chọn tới gửi, quy tắc cập nhật nguồn cung |
| Nhiều lần gửi lại trong cùng luồng | Phản hồi chậm hoặc trạng thái xử lý không rõ | Độ trễ, số yêu cầu lặp, quan sát tác vụ và phản hồi hỗ trợ |

Một phát biểu hữu ích có cấu trúc:

> Với nhóm X ở bước Y, chúng tôi nghi ngờ vấn đề Z vì thấy bằng chứng A. Nếu Z đúng, dữ liệu hoặc nghiên cứu B phải xuất hiện. Chúng tôi sẽ kiểm tra bằng C trước khi đầu tư giải pháp D.

Ví dụ:

> Với người dùng di động đã gửi yêu cầu, chúng tôi nghi ngờ một số luồng xử lý phản hồi không hoàn tất ổn định. Trước khi thiết kế lại toàn bộ thanh toán, cần đối soát mã yêu cầu với trạng thái đặt lịch và tỷ lệ lỗi theo phiên bản.

Tách rõ **quan sát**, **diễn giải**, **giả thuyết** và **quyết định**. Không đổi nhãn giả thuyết thành nguyên nhân chỉ vì nó nghe hợp lý.

## 8. Ước lượng cơ hội trước khi ưu tiên

Bước có tỷ lệ rơi cao chưa chắc mang lại giá trị cải thiện lớn nhất. Cần xét số người còn ở đó, mức cải thiện khả thi, giá trị của kết quả cuối, chi phí thực hiện và độ chắc chắn của bằng chứng.

Một phép ước lượng ban đầu:

```text
Số hoàn tất tăng thêm kỳ vọng
≈ Số người tới đầu chuyển bước đang xét
  × Mức tăng tỷ lệ chuyển bước, ở dạng thập phân
  × Tích tỷ lệ đi tiếp của các bước phía sau
```

### So sánh hai cơ hội trong ví dụ

**Phương án A:** tăng “Mở thanh toán → Gửi yêu cầu” từ 70% lên 80%, tức tăng 10 điểm phần trăm.

```text
Gửi yêu cầu tăng thêm = 6.000 × 0,10 = 600

Xác nhận tăng thêm kỳ vọng = 600 × 0,50 = 300

Tổng xác nhận dự kiến = 2.100 + 300 = 2.400
Tỷ lệ hoàn tất dự kiến = 2.400 / 10.000 = 24%
```

**Phương án B:** tăng “Gửi yêu cầu → Xác nhận” từ 50% lên 60%.

```text
Xác nhận tăng thêm kỳ vọng = 4.200 × 0,10 = 420

Tổng xác nhận dự kiến = 2.520
Tỷ lệ hoàn tất dự kiến = 25,2%
```

Nếu chỉ nhìn số hoàn tất tăng thêm theo các giả định này, B lớn hơn A. Nhưng chưa thể quyết định B là ưu tiên cao hơn: tăng 10 điểm phần trăm ở B có thể đòi hỏi sửa hệ thống khó hơn nhiều, hoặc phần rơi là do giao dịch không hợp lệ cần bị chặn.

### Những giả định phải ghi cạnh con số

- Số người đi vào không đổi trong kỳ dự báo.
- Thay đổi chỉ tác động bước đang xét.
- Người được kéo qua bước này có xác suất đi tiếp giống nhóm hiện tại.
- Nguồn cung và năng lực vận hành đáp ứng được lượng hoàn tất tăng.
- Chất lượng kết quả không giảm và không phát sinh chi phí hoặc rủi ro vượt lợi ích.

Trong thực tế, người được thuyết phục thêm có thể có nhu cầu yếu hơn nên tỷ lệ ở bước sau thấp hơn. Vì vậy, đây là **kịch bản ước lượng**, không phải lời hứa về tác động. Nên có kịch bản thận trọng và thuận lợi thay vì chỉ trình một con số chắc chắn.

Khi ưu tiên, có thể lập bảng ngắn gồm: nhóm bị ảnh hưởng, cơ hội đầu ra, bằng chứng về nguyên nhân, giải pháp nhỏ nhất cần thử, công sức dự kiến và chỉ số cần bảo vệ. Nếu bằng chứng yếu, hạng mục ưu tiên có thể là điều tra hoặc sửa đo lường, chưa phải xây tính năng.

Không cộng cơ học hiệu quả của nhiều thay đổi ở các bước khác nhau. Các thay đổi có thể tương tác và thay đổi mẫu số của bước sau; cần tính lại toàn funnel trong một kịch bản chung.

## 9. Kiểm chứng giải pháp và theo dõi sau ra mắt

Funnel giúp chọn nơi thử nghiệm; kết quả thử nghiệm mới giúp đánh giá tác động của giải pháp.

Giả sử nghiên cứu cho thấy người dùng không hiểu trạng thái xử lý và gửi lại nhiều lần. Đội ngũ đề xuất hiển thị trạng thái chờ rõ ràng hơn. Kế hoạch đánh giá không nên chỉ là “lượt bấm xác nhận tăng”. Có thể xác định:

- **Giả thuyết:** trạng thái chờ rõ ràng giúp người dùng hoàn tất yêu cầu hợp lệ mà không bỏ dở hoặc gửi lặp.
- **Chỉ số chính:** tỷ lệ tài khoản hoàn tất xác nhận trong 24 giờ trên các luồng đủ điều kiện đã chọn, theo cùng hợp đồng đo lường.
- **Chỉ số chẩn đoán:** chuyển đổi từng bước, số yêu cầu lặp, thời gian xử lý và tỷ lệ lỗi.
- **Chỉ số bảo vệ:** lịch đặt trùng, tỷ lệ hủy trong một khoảng thời gian đã định, phản ánh hỗ trợ, chi phí xử lý và chất lượng trải nghiệm.

Nếu chạy thử nghiệm ngẫu nhiên, chọn đơn vị phân nhóm nhất quán với trải nghiệm, chẳng hạn tài khoản, và giữ tài khoản trong cùng nhóm qua các lần quay lại. Xác định trước tiêu chí đủ điều kiện, cửa sổ quan sát, thời gian chạy, cách xử lý dữ liệu trễ và ngưỡng ra quyết định.

Nếu thay đổi xuất hiện ở một bước giữa funnel, nên gán nhóm trước khi biến thể có thể ảnh hưởng hành vi. Không chỉ so sánh người đã đi qua bước đó giữa hai nhóm rồi coi đó là tác động toàn hành trình: chính giải pháp có thể làm thay đổi ai được lọt vào tập so sánh.

Tăng chuyển đổi cục bộ có thể không làm tăng kết quả cuối. Một nút nổi bật hơn có thể kéo thêm người chưa sẵn sàng sang thanh toán, khiến tỷ lệ gửi yêu cầu trên số mở thanh toán giảm dù số đặt lịch thành công không đổi. Hãy đọc cả số tuyệt đối, tỷ lệ từng bước và kết quả cuối.

Không có thử nghiệm ngẫu nhiên thì có thể quan sát trước và sau, nhưng phải ghi rõ hạn chế. Chiến dịch thu hút, mùa vụ, thay đổi nguồn cung hoặc một bản phát hành khác có thể cùng tác động. Đừng dùng từ “do giải pháp tạo ra” khi chỉ có sự trùng hợp theo thời gian.

Sau ra mắt, tiếp tục theo dõi các cohort đã trưởng thành và các chỉ số bảo vệ. Nếu chỉ số hủy được đo trong 7 ngày, không kết luận chất lượng giữ nguyên ngay sau một ngày chỉ vì chuyển đổi 24 giờ đã có kết quả.

## 10. Đưa kết quả phân tích vào một quyết định có thể hành động

Một bản kết luận ngắn nên chứa được:

- **Câu hỏi và phạm vi:** đo hành trình nào, ai đủ điều kiện, đơn vị gì, cửa sổ bao lâu.
- **Chất lượng dữ liệu:** đã kiểm tra điều gì, hạn chế nào còn tồn tại.
- **Phát hiện:** số đếm, tỷ lệ và phân khúc đáng chú ý.
- **Giả thuyết:** điều gì có thể giải thích, điều gì chưa biết.
- **Đề xuất:** kiểm chứng gì trước, ai phụ trách và quyết định nào sẽ thay đổi theo kết quả.
- **Cách đánh giá:** chỉ số kết quả, chỉ số bảo vệ và lúc dữ liệu đủ trưởng thành để xem lại.

Ví dụ kết luận từ bảng minh họa:

> Trong cohort một tuần của các tài khoản thực hiện luồng đặt lịch đầu tiên, 2.100/10.000 tài khoản được xác nhận trong 24 giờ, đạt 21%. Bước chọn lịch sang thanh toán mất nhiều tài khoản nhất về số tuyệt đối; bước gửi yêu cầu sang xác nhận có tỷ lệ rơi cao nhất. Ở bước cuối, di động đạt 40% so với 75% trên máy tính. Chênh lệch này chưa chứng minh nguyên nhân thuộc giao diện. Đề xuất trước tiên đối soát yêu cầu và xác nhận theo thiết bị, phiên bản và phương thức thanh toán; nếu có lỗi thật, khoanh vùng bản sửa nhỏ nhất. Nếu dữ liệu và vận hành đều bình thường, tiếp tục nghiên cứu trải nghiệm của nhóm không được xác nhận.

Đây là một kết luận phục vụ quyết định, không chỉ nhắc lại biểu đồ. Nó tránh hứa chắc một mức tăng chuyển đổi và chỉ rõ bằng chứng cần có trước khi đưa giải pháp lớn vào lộ trình.

## 11. Sản phẩm mẫu: hồ sơ quyết định của Hẹn Thuận

### Bối cảnh và đầu vào

PM phải chọn việc cần điều tra trước khi đưa thay đổi thanh toán vào lộ trình. Hồ sơ này dùng đúng cohort 10.000 tài khoản ở mục 4 và bảng thiết bị ở mục 6, không phải hai tập cộng dồn. Các số là giả định; coi kiểm tra chất lượng dữ liệu ở mục 5 đã đạt để thực hành ra quyết định, nhưng chưa có bằng chứng xác nhận nguyên nhân rơi rụng.

### Đầu ra hoàn chỉnh: phiếu điều tra được giao việc

| Trường | Nội dung đã chốt trong ví dụ |
|---|---|
| Câu hỏi quyết định | Cần kiểm chứng vấn đề nào trước khi xây lại trải nghiệm thanh toán của lần đặt lịch đầu? |
| Phạm vi đo | Funnel đóng 5 bước ở mục 3; mỗi tài khoản chọn luồng đầu đủ điều kiện; cùng `booking_flow_id`; có thứ tự nhưng cho phép sự kiện xen giữa; hoàn tất đến hết 24 giờ từ điểm vào |
| Thời điểm chốt | Sau khi tài khoản cuối của tuần đủ 24 giờ và qua thời gian chờ dữ liệu trễ đã thống nhất với đội dữ liệu; chưa chốt nếu chưa xác nhận dữ liệu đầy đủ |
| Phát hiện chính | 2.100/10.000 hoàn tất, đạt 21%; chọn lịch → mở thanh toán mất nhiều nhất: 2.200; gửi yêu cầu → xác nhận rơi cao nhất: 50% |
| Nhóm cần khoanh vùng | Ở bước cuối, di động 1.200/3.000 = 40%, máy tính 900/1.200 = 75%; thiết bị được cố định theo điểm vào, chưa coi chênh lệch là quan hệ nhân quả |
| Giả thuyết ưu tiên kiểm tra | Một số yêu cầu di động có thể gặp vấn đề xử lý hoặc ghi nhận xác nhận; giả thuyết thay thế là khác cơ cấu thanh toán, dịch vụ hoặc điều kiện nguồn cung |
| Việc giao ngay | Chuyên viên phân tích đối soát các mã yêu cầu với trạng thái nghiệp vụ theo phiên bản và thiết bị; kỹ sư kiểm tra lỗi/độ trễ của nhóm lệch; PM tổng hợp phát hiện và lên nghiên cứu tác vụ nếu chưa có lỗi rõ ràng |
| Cổng quyết định | Nếu xác nhận nghiệp vụ có nhưng thiếu sự kiện: sửa đo lường, tính lại trước khi so sánh. Nếu yêu cầu hợp lệ thực sự thất bại: khoanh vùng lỗi và sửa nhỏ nhất. Nếu chưa có hai bằng chứng này: nghiên cứu nhóm dừng lại, chưa phê duyệt xây lại toàn bộ thanh toán |
| Quy mô cơ hội có điều kiện | Tăng 10 điểm phần trăm ở bước cuối cho 420 xác nhận tăng thêm; tăng tương đương ở mở thanh toán → gửi cho 300. Đây là hai kịch bản riêng với tỷ lệ phía sau không đổi, không cộng thành 720 hay cam kết đạt được |
| Đánh giá sau can thiệp | Chỉ số chính là xác nhận trong 24 giờ trên toàn cohort đủ điều kiện; chẩn đoán bằng chuyển từng bước và lỗi; bảo vệ bằng đặt trùng, hủy trong 7 ngày và chi phí xử lý |
| Điều kiện mở rộng | Chỉ xem xét khi phép đo đã ổn, cohort chuyển đổi đã trưởng thành, chỉ số bảo vệ đủ tuổi và bằng chứng đánh giá đáp ứng tiêu chí định trước; nếu chưa có thiết kế thử nghiệm thì chưa tuyên bố tác động nhân quả |

**Quy tắc nghiệm thu phép tính, viết theo Given–When–Then:**

| Mã | Given — điều kiện | When — xử lý | Then — kết quả phải có |
|---|---|---|---|
| AC1 | Một tài khoản có luồng được chọn đi đủ 5 bước, đúng thứ tự trong 24 giờ | Tính funnel cohort | Mỗi bước tăng đúng 1 tài khoản, dù có nhiều lần gửi lại sự kiện |
| AC2 | Tài khoản gửi yêu cầu ở luồng F1 nhưng được xác nhận ở F2 | Tính kết quả của luồng F1 | Không nối xác nhận F2 vào F1; ghi nhận giới hạn “luồng đầu” khi diễn giải |
| AC3 | Xác nhận xảy ra sau 23 giờ, đến hệ thống phân tích sau 26 giờ | Chốt sau khi đã thu đủ dữ liệu trễ | Tính hoàn tất nếu các điều kiện khác đạt; cửa sổ dùng thời điểm xảy ra, không dùng thời điểm nhận |
| AC4 | Xác nhận hợp lệ xảy ra sau 25 giờ từ điểm vào | Tính chỉ số chính 24 giờ | Không tính hoàn tất trong cửa sổ này; có thể ghi riêng nhóm hoàn tất muộn, không gọi họ là chưa từng thành công |
| AC5 | Một phân khúc không có tài khoản gửi yêu cầu | Tính tỷ lệ xác nhận / gửi yêu cầu | Hiển thị “không có dữ liệu để tính”, không gán 0% và xếp hạng kém nhất |

### Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Gắn đầu ra với trạng thái nghiệp vụ:** `booking_confirmed` đo giá trị đặt lịch, tránh chọn giải pháp chỉ làm tăng cú bấm. Đối soát theo mã yêu cầu giúp tách lỗi thật khỏi lỗi ghi nhận.
2. **Giữ cùng luồng và điểm vào:** đây là câu hỏi về luồng đầu nên không ghép thành công của lần thử sau vào lần đầu. Nếu cần đo thành công của tài khoản qua mọi lần thử, tạo chỉ số khác thay vì sửa ngầm định nghĩa hiện tại.
3. **Dùng cổng quyết định thay cho kết luận nguyên nhân:** khoảng cách 40% với 75% chỉ định hướng điều tra. Giao việc đối soát trước giúp tránh đầu tư lớn khi bằng chứng vẫn yếu.
4. **Bảo vệ chất lượng dài hơn chuyển đổi:** hủy 7 ngày chưa trưởng thành khi mới có kết quả chuyển đổi 24 giờ. Ngoại lệ này giữ quyết định mở rộng ở trạng thái chờ, thay vì báo “thành công” quá sớm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn bước có phần trăm rơi cao nhất để làm ngay | Bỏ qua quy mô, khả năng can thiệp và chi phí; sửa bước nhỏ có thể ít giá trị hơn bước đông người | Sai: “50% rơi nên làm ngay” → Đúng: ước lượng đầu ra tăng thêm, xác minh nguyên nhân và công sức trước khi ưu tiên |
| Dùng số sự kiện thay số người mà không ghi rõ | Một người thử lại tạo nhiều bản ghi, khiến tử số và mẫu số không cùng đơn vị | Sai: lượt gửi / người xem → Đúng: đếm tài khoản trong cùng luồng đã chọn, loại trùng vận chuyển theo `event_id` |
| Chia các số sự kiện trong cùng ngày | Các số thuộc cohort khác nhau, cắt đôi hành trình qua nửa đêm | Sai: xác nhận thứ Hai / mở thanh toán thứ Hai → Đúng: chọn theo lúc vào rồi theo dõi đủ cửa sổ từng luồng |
| Tính người vừa vào như người đã có đủ thời gian | Tạo giảm chuyển đổi giả vì một nhóm chưa có cơ hội hoàn tất | Sai: gộp luồng mới 10 phút vào kết luận 24 giờ → Đúng: tách cohort tạm tính và chỉ so cohort cùng tuổi |
| Coi không đi tiếp là không hài lòng | Không phân biệt đổi ý, lỗi, chờ đợi và thiếu dữ liệu; giải pháp có thể xử lý sai nhu cầu | Sai: “mọi người dừng đều ghét phí” → Đúng: đối soát trạng thái, quan sát tác vụ và hỏi nhóm phù hợp để kiểm chứng |
| Lấy trung bình tỷ lệ phân khúc không có trọng số | Nhóm nhỏ và lớn bị coi ngang nhau, sai tỷ lệ tổng | Sai: `(40% + 75%)/2` → Đúng: `(1.200 + 900)/(3.000 + 1.200) = 50%` |
| Chỉ tối ưu bước giữa | Có thể tăng thao tác nhưng không tăng giá trị, hoặc làm tăng đặt trùng và hủy | Sai: tuyên bố thắng vì mở thanh toán tăng → Đúng: kiểm tra xác nhận cuối, số tuyệt đối và chỉ số bảo vệ đủ tuổi |
| Coi phân khúc kém là bằng chứng nguyên nhân | Nhóm khác nhau cả nhu cầu, phương thức thanh toán và nguồn cung; dễ quy lỗi nhầm cho giao diện | Sai: “di động gây lỗi vì tỷ lệ thấp” → Đúng: so cơ cấu nhóm, đối soát log theo phiên bản và kiểm chứng giả thuyết |
| Đổi định nghĩa rồi so trực tiếp với lịch sử | Hai phép đo khác cửa sổ, đơn vị hoặc quy tắc vào nên tạo tăng trưởng giả | Sai: so 24 giờ cũ với 7 ngày mới → Đúng: tính lại lịch sử cùng định nghĩa hoặc ghi rõ điểm gãy, không quy đổi thành tác động sản phẩm |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả định riêng. Giải theo thứ tự từ tính toán cơ bản đến xử lý ngoại lệ, đối soát dữ liệu và thiết kế quyết định; không cộng số giữa các bài.

### Bài 1 — Chọn điểm cần điều tra

Một nhóm sản phẩm thu thập cohort giả định sau. Mỗi tài khoản đóng góp đúng một luồng đầu đủ điều kiện; các luồng đã đủ 24 giờ quan sát, dữ liệu đã về đầy đủ và đã đối soát cơ bản. Các bước có thứ tự, dùng cùng quy tắc như ví dụ Hẹn Thuận.

| Bước | Số tài khoản |
|---|---:|
| Xem chi tiết | 1.000 |
| Chọn lịch | 800 |
| Mở thanh toán | 600 |
| Gửi yêu cầu | 360 |
| Được xác nhận | 180 |

Thông tin bổ sung:

- Nhóm di động có 600 tài khoản ở điểm vào, 72 tài khoản được xác nhận.
- Nhóm máy tính có 400 tài khoản ở điểm vào, 108 tài khoản được xác nhận.
- Chưa có số đếm trung gian chia theo thiết bị.
- Chưa có bằng chứng về nguyên nhân rơi rụng hoặc chi phí sửa từng bước.

### Yêu cầu

1. Tính tỷ lệ chuyển từng bước, số rơi từng bước và tỷ lệ hoàn tất toàn funnel.
2. Chỉ ra bước rơi lớn nhất theo số tuyệt đối và theo tỷ lệ. Hai đáp án có giống nhau không?
3. So sánh hai kịch bản: tăng 10 điểm phần trăm ở “Mở thanh toán → Gửi yêu cầu” hoặc ở “Gửi yêu cầu → Xác nhận”. Giữ mọi tỷ lệ khác không đổi. Mỗi kịch bản tăng bao nhiêu xác nhận?
4. Tính tỷ lệ hoàn tất theo thiết bị. Có thể kết luận bước cuối trên di động có lỗi hay không?
5. Viết một giả thuyết cùng phép kiểm chứng phù hợp. Nêu ít nhất một chỉ số bảo vệ nếu sau đó triển khai giải pháp.

### Bài 2 — Kiểm tra cửa sổ, trùng sự kiện và nối luồng

Một cohort có 4 tài khoản U1–U4, mỗi tài khoản một luồng đầu đủ điều kiện. Dùng A = xem chi tiết, B = chọn lịch, C = mở thanh toán, D = gửi yêu cầu, E = xác nhận. Thời gian dưới đây tính bằng giờ kể từ A; cửa sổ gồm cả mốc 24 giờ, đúng thứ tự, cho phép xen sự kiện khác. Dữ liệu đã đầy đủ và không có hành trình nào khác cần tính.

| Tài khoản | Nhật ký của luồng được chọn | Ngoại lệ cần xét |
|---|---|---|
| U1, F1 | A(0), B(1), C(2), D(3), E(6) | Không có |
| U2, F2 | A(0), B(1), C(2), D(3), E(25) | Hoàn tất sau cửa sổ |
| U3, F3 | A(0), B(1), C(2), D(3) | E(5) thuộc F99, không thuộc F3 |
| U4, F4 | A(0), B(1), C(2), C(2), D(3), E(24) | Hai bản ghi C có cùng `event_id`, là truyền lại cùng sự kiện |

**Đầu ra:** Lập bảng số tài khoản ở A–E, tính tỷ lệ hoàn tất; giải thích cách xử lý từng ngoại lệ và vì sao không được gọi mọi tài khoản không hoàn tất là “chưa từng đặt được lịch”.

### Bài 3 — Phân biệt rơi thật với lỗi phép đo

Trong một cohort đã trưởng thành, có 1.000 tài khoản xem chi tiết đủ điều kiện, 700 chọn lịch, 500 mở thanh toán. Hệ thống nhận 640 bản ghi gửi yêu cầu nhưng đối soát còn 400 tài khoản/luồng hợp lệ vì có truyền lại. Công cụ phân tích ghi 180 tài khoản xác nhận. Hệ thống nghiệp vụ có 200 tài khoản xác nhận, tất cả thuộc đúng 400 luồng đã gửi, thỏa thứ tự và cửa sổ 24 giờ; 20 xác nhận thiếu ở phân tích đã được nối mã chính xác và đều ở ứng dụng phiên bản v9. Mỗi tài khoản chỉ đóng góp một luồng; không có sai lệch khác.

**Đầu ra:** Tính funnel theo nguồn nghiệp vụ đã đối soát, tỷ lệ chuyển từng bước và toàn funnel; so với tỷ lệ hoàn tất đang hiển thị. Viết hai hành động cần làm trước khi kết luận nên thiết kế lại bước xác nhận. Nêu cách ngăn việc đếm thành 380 xác nhận khi kết hợp hai nguồn.

### Bài 4 — Thiết kế hồ sơ kiểm chứng sản phẩm

Ứng dụng học trực tuyến Mây Học có cohort đăng ký gói đầu tiên: 2.400 tài khoản đủ điều kiện xem gói, 1.800 chọn gói, 1.200 mở thanh toán, 600 được kích hoạt thuê bao. Sự kiện kích hoạt do hệ thống nghiệp vụ phát; tất cả luồng đã đủ 24 giờ và đối soát đạt. Một đợt phỏng vấn có 5/8 người được hỏi nhắc phí phát sinh, nhưng đây là mẫu thuận tiện, chưa đại diện cho toàn cohort. Đội ngũ đề xuất hiển thị tổng phí ngay trên trang xem gói. Chưa chạy thử nghiệm, chưa có ước lượng độ bất định hay dữ liệu hoàn tiền đủ 7 ngày.

**Đầu ra:** Viết phiếu ngắn gồm: (a) hợp đồng funnel tài khoản qua luồng đầu, cùng mã luồng, 24 giờ; (b) phát hiện số học và giả thuyết không đánh đồng phỏng vấn với tỷ lệ toàn bộ; (c) phương án thử nghiệm có đơn vị gán nhóm và thời điểm gán; (d) chỉ số chính, ít nhất hai chỉ số bảo vệ và điều kiện xem lại quyết định. Thêm một quy tắc Given–When–Then xử lý tài khoản đổi gói trong cùng luồng.

## Câu hỏi tự kiểm tra

1. Funnel đóng và funnel mở khác nhau ở quy tắc nhận người như thế nào? Vì sao không so trực tiếp tỷ lệ của chúng khi chưa đồng nhất mẫu số?
2. “Có thứ tự” khác “liền kề nghiêm ngặt” ra sao nếu người dùng mở chính sách hủy giữa hai bước?
3. Vì sao tích các tỷ lệ chuyển bước bằng tỷ lệ hoàn tất nhưng dự báo tác động của việc cải thiện một bước vẫn cần giả định?
4. Nếu tỷ lệ từng phân khúc không đổi nhưng tỷ trọng nhóm chuyển đổi thấp tăng, tỷ lệ tổng có thể giảm không? Cần kiểm tra gì trước khi kết luận sản phẩm xấu đi?
5. Nếu lịch đặt đã được xác nhận sau 23 giờ nhưng sự kiện về sau 26 giờ, cần phân biệt hai loại thời gian nào khi chốt báo cáo 24 giờ?
6. Vì sao một biến thể làm tăng số người mở thanh toán chưa đủ để kết luận đã tăng giá trị sản phẩm?

## Đáp án gợi ý

<details>
<summary>Đối chiếu 4 bài thực hành</summary>

### Bài 1 — Chọn điểm cần điều tra

| Chuyển bước | Tỷ lệ chuyển | Số rơi | Tỷ lệ rơi |
|---|---:|---:|---:|
| Xem chi tiết → Chọn lịch | 80% | 200 | 20% |
| Chọn lịch → Mở thanh toán | 75% | 200 | 25% |
| Mở thanh toán → Gửi yêu cầu | 60% | 240 | 40% |
| Gửi yêu cầu → Xác nhận | 50% | 180 | 50% |

- Hoàn tất toàn funnel: `180 / 1.000 = 18%`.
- Rơi lớn nhất theo số tuyệt đối: mở thanh toán sang gửi yêu cầu, mất 240 tài khoản.
- Rơi lớn nhất theo tỷ lệ: gửi yêu cầu sang xác nhận, mất 50% số đã gửi.
- Cải thiện chuyển từ mở thanh toán sang gửi yêu cầu: `600 × 0,10 × 0,50 = 30` xác nhận tăng thêm kỳ vọng, đưa tổng lên 210.
- Cải thiện chuyển từ gửi yêu cầu sang xác nhận: `360 × 0,10 = 36` xác nhận tăng thêm kỳ vọng, đưa tổng lên 216.
- Hoàn tất trên di động: `72 / 600 = 12%`; máy tính: `108 / 400 = 27%`.

Không thể suy ra tỷ lệ bước cuối theo thiết bị vì thiếu số tài khoản đã gửi yêu cầu của từng nhóm. Chênh lệch toàn funnel có thể hình thành từ bước đầu, nhiều bước cộng lại hoặc cơ cấu người dùng khác nhau. Cũng chưa thể chọn chắc giải pháp ưu tiên chỉ từ 30 so với 36 xác nhận dự kiến, vì khả năng cải thiện và công sức vẫn chưa được biết.

Một giả thuyết hợp lệ là: “Biểu mẫu trên di động có thể gây khó khăn ở bước trước gửi yêu cầu”. Phép kiểm chứng là bổ sung số đếm trung gian theo thiết bị, kiểm tra lỗi nhập liệu và quan sát người dùng hoàn thành tác vụ trên di động. Đây là giả thuyết cần kiểm tra, không phải nguyên nhân đã được dữ liệu xác nhận. Nếu sửa biểu mẫu, có thể bảo vệ tỷ lệ thông tin hợp lệ và số yêu cầu hỗ trợ, đồng thời theo dõi kết quả xác nhận cuối cùng.

### Bài 2 — Kiểm tra cửa sổ, trùng sự kiện và nối luồng

| Bước | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| Số tài khoản | 4 | 4 | 4 | 4 | 2 |

Hoàn tất `2/4 = 50%`. U1 hợp lệ; U2 chỉ được tính tới D vì E ngoài 24 giờ; U3 không được ghép E của F99 vào F3. U4 hoàn tất vì mốc 24 giờ thuộc cửa sổ; loại một bản ghi C truyền lại theo `event_id`, vẫn chỉ đếm tài khoản này một lần tại C. U2 thực sự đã hoàn tất muộn, còn U3 có sự kiện ở luồng khác, nên “không hoàn tất luồng đầu trong 24 giờ” không đồng nghĩa “chưa từng đặt lịch thành công”.

### Bài 3 — Phân biệt rơi thật với lỗi phép đo

| Bước | Tài khoản/luồng đã đối soát | Chuyển từ bước trước |
|---|---:|---:|
| Xem chi tiết | 1.000 | Không áp dụng |
| Chọn lịch | 700 | 70% |
| Mở thanh toán | 500 | 71,43% |
| Gửi yêu cầu | 400 | 80% |
| Xác nhận | 200 | 50% |

Hoàn tất đúng là `200/1.000 = 20%`, trong khi công cụ hiển thị `180/1.000 = 18%`, thấp hơn 2 điểm phần trăm vì thiếu 20 xác nhận. Không dùng 640 làm số người gửi: đó là số bản ghi trước xử lý truyền lại. Hai việc cần làm là sửa và kiểm thử luồng phát/nhận sự kiện v9; tái tính báo cáo bằng tập xác nhận chuẩn đã đối soát, đồng thời ghi rõ thời gian và phạm vi dữ liệu được sửa. Không thiết kế lại giao diện chỉ từ độ giảm trên biểu đồ trước khi xác minh lỗi đo lường. Kết hợp nguồn bằng mã yêu cầu/luồng và trạng thái, lấy tập hợp không trùng hoặc nguồn nghiệp vụ làm nguồn chuẩn; không cộng `180 + 200` vì 180 đã nằm trong 200.

### Bài 4 — Thiết kế hồ sơ kiểm chứng sản phẩm

- **Hợp đồng:** tài khoản chưa có thuê bao được chọn luồng đăng ký đầu đủ điều kiện; funnel đóng xem gói → chọn gói → mở thanh toán → kích hoạt; cùng mã luồng, đúng thứ tự, cho phép xen sự kiện và đổi gói trong luồng. Cửa sổ từ lần xem đủ điều kiện đến hết 24 giờ; cohort theo thời điểm vào, chỉ chốt sau đủ cửa sổ và độ trễ dữ liệu. Mỗi tài khoản được đếm một lần; loại tài khoản thử nghiệm và sự kiện trùng theo quy tắc ghi trước.
- **Phát hiện:** các tỷ lệ là 75%, 66,67%, 50%; toàn funnel `600/2.400 = 25%`. Bước chọn gói → mở thanh toán và mở thanh toán → kích hoạt cùng mất 600 tài khoản, nhưng bước cuối rơi theo tỷ lệ cao hơn. “5/8 người được phỏng vấn nhắc phí” là bằng chứng định tính gợi ý giả thuyết, không phải “62,5% toàn bộ người dùng rơi do phí”.
- **Giả thuyết và phép thử:** hiển thị tổng phí sớm giúp người đủ điều kiện ra quyết định rõ hơn và tăng kích hoạt hợp lệ, không chỉ chuyển thêm người tới thanh toán. Gán ngẫu nhiên theo tài khoản trước lần hiển thị trang xem gói đầu tiên có biến thể; giữ cùng nhóm khi đổi gói hoặc quay lại. Chốt trước cỡ mẫu, thời gian chạy, tiêu chí ra quyết định và xử lý trễ; chưa có các thông tin này thì chưa tuyên bố biến thể thắng.
- **Đánh giá:** chỉ số chính là kích hoạt trong 24 giờ / tài khoản đủ điều kiện được gán nhóm ở đầu hành trình. Bảo vệ bằng tỷ lệ hoàn tiền trong 7 ngày trên thuê bao kích hoạt và số phản ánh về phí trên tài khoản đủ điều kiện, báo cả số đếm và mẫu số. Xem thêm doanh thu ròng/chi phí phục vụ theo cùng kỳ để tránh tăng thuê bao kém chất lượng. Chờ cohort chính và cohort bảo vệ đủ tuổi, đánh giá độ bất định theo kế hoạch; không kết luận chỉ từ so sánh trước–sau hay từ nhóm đã vào thanh toán.
- **Quy tắc biên:** Given tài khoản đã chọn gói A trong luồng F và chưa kích hoạt; When họ đổi sang gói B nhưng tiếp tục cùng tác vụ F; Then giữ một luồng, một tài khoản trong funnel, giữ nguyên thời điểm vào và nhóm thử nghiệm, ghi gói cuối để chẩn đoán và không tạo thêm một chuyển đổi. Quy tắc này tránh làm tăng giả mẫu số và tránh trộn trải nghiệm giữa hai nhóm.

</details>

<details>
<summary>Đối chiếu 6 câu hỏi tự kiểm tra</summary>

1. Funnel đóng yêu cầu bắt đầu ở bước đầu; funnel mở cho phép vào ở bước sau. Tập đủ điều kiện và mẫu số khác nên chênh lệch tỷ lệ có thể chỉ đến từ định nghĩa, không phải chất lượng trải nghiệm.
2. Có thứ tự cho phép mở chính sách hủy xen giữa; liền kề nghiêm ngặt có thể loại hành trình vì hai sự kiện không sát nhau. Chọn chế độ theo câu hỏi, không để sự kiện phụ tạo rơi rụng giả.
3. Với các tập lồng nhau, mẫu số và tử số trung gian triệt tiêu nên tích tỷ lệ là một đẳng thức. Dự báo tương lai lại giả định lượng vào, cơ cấu và tỷ lệ đi tiếp không đổi; người được kéo thêm qua một bước có thể không giống nhóm hiện tại.
4. Có. Nhóm chuyển đổi thấp chiếm tỷ trọng cao hơn có thể kéo tỷ lệ tổng xuống dù từng nhóm không đổi. Kiểm tra số đếm, tỷ trọng và tỷ lệ trong từng nhóm qua các cohort tương đương trước khi kết luận; nếu chuẩn hóa trọng số thì phải gắn nhãn rõ.
5. Phân biệt `occurred_at` với `received_at`. Nếu xảy ra trong 24 giờ, đúng luồng/thứ tự và sự kiện đã về trước khi chốt sau độ trễ, vẫn tính hoàn tất; báo cáo chốt quá sớm có thể bỏ sót xác nhận hợp lệ.
6. Tăng bước giữa có thể chỉ thu hút người chưa sẵn sàng hoặc đổi mẫu số phía sau, trong khi xác nhận cuối không tăng và hủy có thể xấu đi. Cần xem đầu ra cuối, số tuyệt đối, chỉ số bảo vệ và bằng chứng đánh giá tác động thay vì chỉ một cú bấm.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi phân tích nêu rõ quyết định sẽ thay đổi sau khi xem funnel.
- [ ] Đơn vị đếm, điều kiện đủ, điểm vào và quy tắc chọn một hay nhiều lần thử đã được ghi lại.
- [ ] Funnel đóng/mở, thứ tự, sự kiện xen giữa và quy tắc nối cùng luồng được cấu hình đúng hợp đồng.
- [ ] Cửa sổ chuyển đổi, kỳ vào và thời gian chờ dữ liệu trễ được chốt; cohort báo cáo đã đủ tuổi.
- [ ] Sự kiện kết thúc đã đối soát với trạng thái nghiệp vụ; đã thử trường hợp trùng, thiếu và đến trễ.
- [ ] Các tập đếm lồng nhau, không tăng ở bước sau; mẫu số 0 được hiển thị là không có dữ liệu để tính.
- [ ] Mỗi tỷ lệ có số đếm và mẫu số; phân biệt tỷ lệ từng bước, tỷ lệ từ điểm vào và điểm phần trăm.
- [ ] Phân khúc dùng thuộc tính đúng thời điểm và mẫu số phù hợp; tỷ lệ tổng dùng trọng số, có cảnh báo mẫu nhỏ.
- [ ] Quan sát, giả thuyết và nguyên nhân đã xác nhận được tách biệt; có phép kiểm chứng và người phụ trách cụ thể.
- [ ] Ước lượng cơ hội ghi giả định, tỷ lệ phía sau và giới hạn khả năng can thiệp; không cộng hai kịch bản độc lập.
- [ ] Kế hoạch đánh giá có kết quả cuối và chỉ số bảo vệ đủ thời gian quan sát, không chỉ tối ưu bước giữa.
- [ ] Dữ liệu dùng phân tích đã tối thiểu hóa; báo cáo không chứa thông tin nhạy cảm không cần thiết.

## Kết luận

Phân tích funnel tốt đi theo chuỗi: **câu hỏi sản phẩm → hợp đồng đo lường → kiểm tra dữ liệu → xác định điểm rơi → phân khúc → giả thuyết → kiểm chứng → quyết định**.

Đừng dừng ở câu “mất nhiều người tại bước này”. Một PM cần nói rõ ai đang gặp vấn đề gì, bằng chứng nào đủ tin cậy, phần nào còn là giả thuyết, cơ hội cải thiện lớn đến đâu và phải quan sát kết quả nào trước khi mở rộng giải pháp. Khi đó, funnel mới trở thành công cụ ưu tiên và học hỏi, thay vì chỉ là một biểu đồ chuyển đổi.

## Tài liệu tham khảo

1. [Google Analytics — Funnel exploration](https://support.google.com/analytics/answer/9327974): Tra cứu cách định nghĩa bước và phân biệt funnel mở/đóng khi thiết lập báo cáo, tránh mặc định các mẫu số tương đương nhau.
2. [Amplitude — Build a funnel analysis](https://www.amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-build): Tra cứu chọn sự kiện, tập người dùng và chế độ thứ tự; đối chiếu cấu hình công cụ với hợp đồng đo lường của bài.
3. [Amplitude — Funnel Analysis FAQ](https://amplitude.com/docs/analytics/charts/funnel-analysis/faq): Tra cứu cửa sổ tính từ lúc vào đến khi hoàn tất toàn funnel và yêu cầu thuộc tính khi giữ cố định qua các sự kiện.
4. [Amplitude — Hold properties constant in a Funnel Analysis chart](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-hold-properties-constant): Tra cứu cách công cụ đổi đơn vị đếm khi giữ thuộc tính cố định; không mặc định số cặp người dùng–thuộc tính bằng số tài khoản trong báo cáo này.

Các tài liệu mô tả quy tắc của từng công cụ, không thay thế hợp đồng “mỗi tài khoản một luồng đầu” của ví dụ. Cần kiểm thử bằng hành trình mẫu để bảo đảm cấu hình thực tế tái lập được định nghĩa mong muốn.
