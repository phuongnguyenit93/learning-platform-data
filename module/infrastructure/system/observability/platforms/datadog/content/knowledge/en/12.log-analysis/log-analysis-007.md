# Tạo saved view và chia sẻ ngữ cảnh truy vấn

Một đồng nghiệp gửi đường dẫn logs và nói “xem lỗi ở đây”. Khi mở, người nhận có thể đang ở organization khác, dùng múi giờ khác hoặc xem một khoảng tương đối đã trôi sang thời điểm mới. Query vẫn giống nhau nhưng câu hỏi điều tra đã không còn được tái hiện đầy đủ.

Saved view giúp sử dụng lại một cách xem logs, còn việc chia sẻ ngữ cảnh giúp người khác hiểu dữ liệu đang đại diện cho điều gì. Cần xác định những thành phần được lưu thật sự, những phần vẫn phụ thuộc trạng thái giao diện và giới hạn quyền truy cập của người nhận.

Bài học hướng dẫn chuẩn bị, tạo, kiểm tra và bảo trì một saved view trong Datadog Logs. Tên thao tác cùng những trạng thái được lưu có thể khác theo nơi sử dụng hoặc phiên bản giao diện; hãy kiểm tra bằng cách mở lại thay vì mặc định mọi lựa chọn đều được giữ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt saved view động với bằng chứng của một thời điểm.
- Chuẩn bị query cùng phạm vi dữ liệu trước khi lưu.
- Chọn tên, mục đích và cách hiển thị để người khác hiểu nhanh.
- Kiểm tra những thành phần thực sự được khôi phục khi mở view.
- Chia sẻ đủ organization, thời gian, timezone, query và giới hạn.
- Xử lý khác biệt quyền hoặc dữ liệu thiếu ở phía người nhận.
- Bảo trì view khi service, field hoặc chính sách dữ liệu thay đổi.

Bạn nên biết cách lọc logs theo service, env, status và khoảng thời gian. Bài học không yêu cầu gửi thông báo tới người khác hoặc thay quyền truy cập thực tế.

## 2. Saved view lưu cách xem, không tự đóng băng dữ liệu

Saved view thường lưu một tập cấu hình tìm kiếm hoặc hiển thị theo khả năng của công cụ. Khi mở lại, nó truy vấn tập dữ liệu mà người mở có thể truy cập tại thời điểm đó.

Những thành phần có thể liên quan gồm:

- Query và các bộ lọc.
- Cách trình bày, cột hoặc nhóm.
- Lựa chọn phạm vi dữ liệu theo chức năng.
- Thời gian nếu trạng thái đó được hỗ trợ lưu trong cách sử dụng tương ứng.

Không mặc định mọi mục trên đều được giữ ở mọi nơi. Sau khi tạo, mở lại để xác nhận.

### Một view có thể cho kết quả khác vào ngày sau

- Khoảng tương đối đã chuyển theo thời gian hiện tại.
- Có logs mới.
- Dữ liệu cũ đã hết phạm vi lưu giữ.
- Pipeline hoặc tag thay đổi.
- Quyền hoặc index mà người mở được xem khác.
- Bản thân view đã được cập nhật.

Saved view là điểm bắt đầu có thể dùng lại. Để bảo toàn bằng chứng một sự cố, cần ghi thêm thời gian tuyệt đối, query, record tham chiếu và giới hạn theo chính sách dữ liệu.

## 3. Chọn mục đích trước khi lưu

| Mục đích | Phạm vi thời gian thường có ích | Điều cần nhấn mạnh |
| --- | --- | --- |
| Theo dõi lỗi gần đây | Khoảng tương đối phù hợp | Dữ liệu luôn thay đổi khi mở |
| Điều tra một sự cố | Khoảng tuyệt đối | Ngày, múi giờ và phạm vi dữ liệu |
| Bàn giao một hướng điều tra | Khoảng cùng query đã dùng | Điều quan sát được và bước tiếp theo |
| Kiểm tra chất lượng pipeline | Khoảng có probe hoặc rollout | Source, field và giới hạn dữ liệu |

Một saved view “lỗi gần đây” không tự thay thế ghi chú cho một incident tuần trước. Một view incident có thời gian cố định cũng không nên được người khác hiểu là tình trạng hiện tại.

Đặt mục đích rõ trong tên hoặc mô tả để tránh hai cách sử dụng bị trộn.

## 4. Chuẩn bị query đúng trước khi tạo view

Ví dụ câu hỏi:

```text
Xem logs error hoặc critical của checkout-api ở production.
```

Query minh họa:

```text
service:checkout-api env:production (status:error OR status:critical)
```

Trước khi lưu, kiểm tra:

- Service và env có đúng giá trị trong record sau xử lý không?
- `env` đang là tag hay cần truy cập một custom attribute khác?
- Status có được chuẩn hóa đúng không?
- OR có nằm trong dấu ngoặc theo ý định không?
- Phạm vi index và quyền có đúng với nhu cầu không?
- Có một record đại diện để xác nhận query không?

Đừng dùng việc lưu view như bước sửa một query chưa hiểu. Một cấu hình dùng lại nhiều lần sẽ nhân rộng cả sai sót ban đầu.

### Giữ query có thể giải thích

Nếu query chứa nhiều điều kiện loại trừ, hãy viết một câu mô tả nó giữ lại tập nào. Nếu khó viết câu đó, xem lại phạm vi hoặc tách mục đích trước khi lưu.

## 5. Chuẩn bị thời gian và timezone

Với incident minh họa:

```text
Ngày: 29/11/2026.
Giờ Việt Nam: 16:00–16:15, UTC+07:00.
UTC tương ứng: 09:00–09:15.
```

Khi công cụ lưu được khoảng tuyệt đối theo cách sử dụng, kiểm tra view mở lại đúng mốc. Nếu khoảng thời gian không được giữ trong view, ghi nó trong mô tả hoặc ngữ cảnh chia sẻ và yêu cầu người mở áp dụng đúng khoảng.

### Khoảng tương đối cần được gọi đúng tên

Một view vận hành có thể dùng “15 phút gần nhất”. Người mở lúc khác sẽ xem dữ liệu khác. Ghi rõ điều đó để họ không coi kết quả hiện tại là bằng chứng của lần điều tra trước.

### Timestamp sự kiện và dữ liệu muộn

Log tới muộn hoặc được remap timestamp có thể làm kết quả lịch sử thay đổi khi truy vấn lại. Không xem hai lần mở view khác nhau là mâu thuẫn trước khi kiểm tra độ mới và thời điểm dữ liệu.

Khi chia sẻ, ghi cả mốc đã quan sát và khoảng dữ liệu. Một ảnh chụp không có timezone thường khó dùng cho đối chiếu.

## 6. Chọn cách hiển thị phục vụ hành động

Với một view đọc lỗi checkout, các cột có thể gồm:

| Cột hoặc trường | Mục đích |
| --- | --- |
| Thời gian | Theo dõi trình tự sự kiện |
| Service và status | Xác nhận phạm vi cùng severity |
| Message | Đọc nội dung chính |
| Version | Liên hệ rollout nếu field đã có |
| Request ID hoặc trace context phù hợp | Điều tra một lần xử lý |
| Loại lỗi | Nhóm những biểu hiện liên quan |
| Thời lượng số theo đơn vị đã xác nhận | Đối chiếu chậm và timeout |

Chỉ thêm những field có giá trị cho mục đích. Một bảng nhiều cột không tự cung cấp nhiều ngữ cảnh nếu những field quan trọng không được chuẩn hóa.

### Cột không làm dữ liệu tồn tại

Chọn một cột không tạo field cho record chưa có. Ẩn cột cũng không xóa field khỏi dữ liệu. Khi cần xác nhận nội dung, mở đầy đủ record.

Nếu view dùng tổng hợp, ghi rõ đang xem số record, số giá trị khác nhau hoặc thống kê số. Không gọi số logs là số request nếu chưa có hợp đồng dữ liệu phù hợp.

## 7. Đặt tên và mô tả có thể nhận diện

Ví dụ view vận hành:

```text
Production | checkout-api | lỗi gần đây
```

Ví dụ view cho một khoảng điều tra:

```text
2026-11-29 | checkout-api | điều tra timeout thanh toán
```

Tên nên cho biết ít nhất dịch vụ, môi trường hoặc mục đích đủ phân biệt. Tránh những tên như “test”, “new view” hoặc “lỗi” khi view được dùng chung lâu dài.

Một mô tả ngắn có thể gồm:

```text
Mục đích: khoanh vùng error/critical của checkout production.
Thời gian mặc định hoặc khoảng incident: ghi rõ.
Nguồn dữ liệu: phạm vi đã xác nhận.
Giới hạn: không phải tỷ lệ request lỗi toàn dịch vụ.
Người phụ trách: nhóm hoặc vai trò quản lý view.
```

Không đưa API key, token hoặc dữ liệu người dùng vào tên và mô tả. Query cũng có thể chứa thông tin nhạy cảm nếu bạn dán ID hoặc nội dung payload không cần thiết.

## 8. Quy trình tạo saved view

Thực hiện trong đúng organization và site:

1. Chọn phạm vi logs cần tìm.
2. Áp query đã kiểm tra.
3. Chọn thời gian cùng timezone phù hợp mục đích.
4. Chọn cách hiển thị và các cột cần dùng.
5. Dùng chức năng lưu view của nơi đang thao tác.
6. Đặt tên cùng mô tả theo quy ước.
7. Chọn phạm vi hoặc quyền quản lý view theo khả năng được hỗ trợ và chính sách tổ chức.
8. Mở lại view để xác nhận trạng thái được khôi phục.

Tên nút và khả năng lưu riêng hoặc dùng chung có thể khác theo sản phẩm, quyền và cấu hình. Xác nhận phạm vi thật trước khi giới thiệu view là tài sản dùng chung của nhóm.

Việc tạo saved view không tự bắt đầu thu logs, tạo monitor hoặc cấp thêm quyền dữ liệu. Những chức năng đó cần cấu hình riêng nếu thuộc mục tiêu công việc.

## 9. Kiểm tra mở lại thay vì chỉ nhìn thông báo lưu

Dùng một lần mở mới phù hợp để kiểm tra:

| Thành phần | Điều cần xác nhận |
| --- | --- |
| Organization và site | Đúng ngữ cảnh tài khoản |
| Query | Không mất điều kiện hoặc sai dấu ngoặc |
| Thời gian | Giữ đúng hoặc được ghi rõ là phụ thuộc trạng thái khác |
| Phạm vi dữ liệu | Index hoặc lựa chọn tương ứng đúng nhu cầu |
| Cách hiển thị | Cột, nhóm và sắp xếp phù hợp những gì được hỗ trợ lưu |
| Record đại diện | Có thể tìm lại theo cùng khoảng và quyền |
| Mô tả | Giải thích đủ mục đích cùng giới hạn |

Nếu một mục không được view lưu, đừng coi thao tác tạo đã thất bại hoàn toàn. Xác định cơ chế chia sẻ bổ sung phù hợp và ghi rõ điều người mở cần chọn.

Không giả định tab đang mở có trạng thái đúng chỉ vì view đã lưu. Nó có thể còn những lựa chọn cục bộ chưa thuộc cấu hình được lưu.

## 10. Chia sẻ đường dẫn cần đi cùng ngữ cảnh

Lấy đường dẫn từ chức năng chia sẻ hoặc cơ chế được giao diện cung cấp. Không tự xây URL bằng cách nối query tùy ý rồi mặc định mọi ký tự, timezone và state đã được mã hóa đúng.

Một ngữ cảnh chia sẻ ngắn cho incident có thể là:

```text
Mục đích: điều tra timeout checkout production.
Organization / site: ghi giá trị đã xác nhận.

Khoảng UTC: 2026-11-29 09:00–09:15.
Giờ Việt Nam tương ứng: 16:00–16:15, UTC+07:00.

Query:
service:checkout-api env:production (status:error OR status:critical)

Điểm đã quan sát:
Có record timeout trong phạm vi này; cần đối chiếu phụ thuộc thanh toán.

Giới hạn:
Đây là tập logs có thể truy vấn theo quyền và chính sách dữ liệu,
chưa phải tổng request lỗi hoặc kết luận nguyên nhân.

Bước tiếp theo:
Mở record đại diện và kiểm tra trace hoặc request context nếu có.
```

Đường dẫn được gắn vào ngữ cảnh theo công cụ hoặc kênh được phép. Bài học không yêu cầu gửi thông báo thật.

### Một kết luận vừa đủ

Nêu điều dữ liệu hỗ trợ. “Có logs timeout ở checkout trong khoảng X” cụ thể hơn một khẳng định chưa kiểm chứng rằng “payment là nguyên nhân”.

Người nhận cần biết điều gì đã làm và câu hỏi nào còn mở để không lặp lại mọi bước hoặc tiếp tục một giả thuyết như thể đã được xác nhận.

## 11. Link không tự cấp quyền dữ liệu

Người nhận có thể cần:

- Quyền vào đúng organization.
- Quyền dùng chức năng logs liên quan.
- Quyền xem tập index hoặc dữ liệu phù hợp.
- Quyền mở hoặc quản lý view theo mô hình được hỗ trợ.

Quyền sửa view và quyền đọc dữ liệu là những câu hỏi khác nhau. Không mở rộng quyền dữ liệu chỉ để một link hết báo lỗi khi chưa xác định nhu cầu.

### Khi người nhận thấy kết quả khác

Kiểm tra lần lượt:

1. Organization và site.
2. Khoảng thời gian cùng timezone.
3. Query cùng các state được khôi phục.
4. Phạm vi dữ liệu được chọn.
5. Quyền cùng chính sách lưu giữ.
6. Dữ liệu đến muộn hoặc view đã được sửa.

Không kết luận pipeline mất log chỉ từ việc hai tài khoản thấy số kết quả khác nhau.

Nếu cần kiểm tra từ góc người nhận, dùng người nhận tự xác nhận hoặc tài khoản kiểm thử đã được cấp phù hợp. Không dùng phiên truy cập của người khác ngoài phạm vi được phép.

## 12. Saved view và bằng chứng của một thời điểm

| Tài sản | Nó giúp giữ gì? | Giới hạn cần biết |
| --- | --- | --- |
| Saved view | Cách tìm hoặc trình bày dữ liệu theo khả năng lưu | Dữ liệu và cấu hình có thể đổi |
| Link query | Một cách mở trạng thái được mã hóa hoặc tham chiếu | Cần kiểm tra state và quyền khi mở |
| Ghi chú truy vấn tuyệt đối | Câu hỏi, thời gian, query và kết luận | Không tự giữ toàn bộ logs |
| Bằng chứng được lưu theo quy trình | Record tham chiếu, ảnh hoặc bản xuất được phép | Có yêu cầu dữ liệu và phạm vi riêng |

Nếu cần lưu bằng chứng, thực hiện theo chính sách được phép và chọn lượng dữ liệu cần thiết. Không xuất mọi payload hoặc secret chỉ để chắc rằng “không mất gì”.

Một screenshot cho thấy hình dạng nhưng có thể không đủ query và field để tái hiện. Một link động giúp mở dữ liệu nhưng không bảo đảm record còn được giữ mãi.

Kết hợp những phần phù hợp với mục đích, ghi rõ hạn chế thay vì gọi mọi tài sản là một snapshot đầy đủ.

## 13. Retention và indexing ảnh hưởng view đã lưu

View có thể vẫn mở được trong khi record của incident đã ra ngoài thời gian lưu của index. Query đúng không làm dữ liệu được lưu trở lại.

Nếu có archive hoặc cơ chế tìm dữ liệu cũ, cần xác nhận đã được cấu hình, có phạm vi phù hợp và người dùng có quyền thực hiện theo quy trình. Không mặc định saved view đã lưu bản sao dữ liệu vào archive.

Index exclusion hoặc phạm vi quyền cũng có thể làm view chỉ phản ánh một tập con. Mô tả giới hạn trong ngữ cảnh chia sẻ khi nó ảnh hưởng kết luận.

Việc lưu query không thay đổi chính sách ingest, index hoặc chi phí thu thập. Những quyết định dữ liệu cần được đánh giá riêng.

## 14. Bảo trì view khi schema hoặc service đổi

Các thay đổi cần kiểm tra:

| Thay đổi | View có thể bị ảnh hưởng thế nào? |
| --- | --- |
| Service đổi tên | Query cũ không còn nhận dữ liệu mới |
| Env đổi nhãn | Tập kết quả bị chia hoặc trống |
| Field đổi tên hoặc kiểu | Cột, range hoặc tổng hợp không còn đúng |
| Status remapping đổi | Tập severity thay đổi |
| Index hoặc retention đổi | Phạm vi tìm kiếm thay đổi |
| Format log đổi | Field có thể thiếu hoặc parser fallback tăng |

Với view vận hành, cập nhật theo hợp đồng mới và xác nhận dữ liệu hiện tại. Với ngữ cảnh incident lịch sử, giữ lại query cùng mốc đã dùng thay vì âm thầm thay thành cách nhìn mới.

Nếu view được nhiều người sử dụng, cần có người phụ trách và mô tả thay đổi đủ để họ hiểu. Tránh nhiều bản sao tên gần giống nhưng khác query mà không có mục đích rõ.

### View dùng chung là cấu hình có phụ thuộc

Một người sửa filter để điều tra riêng có thể làm mục đích chung bị đổi nếu thao tác cập nhật trực tiếp view. Phân biệt điều chỉnh tạm thời, tạo một view mới và cập nhật view dùng chung theo khả năng công cụ.

Không mặc định mọi link cũ giữ một phiên bản bất biến của view. Nếu cần tái hiện chính xác, ghi query và thời gian trong ngữ cảnh đi kèm.

## 15. Hai view có query giống nhau nhưng mục đích khác

| Thuộc tính | View vận hành | View điều tra incident |
| --- | --- | --- |
| Query nền | Checkout production error/critical | Có thể cùng query nền |
| Thời gian | Khoảng gần hiện tại theo mục tiêu | Mốc tuyệt đối đã ghi nhận |
| Mục đích | Nhìn tình trạng mới nhất | Tái hiện một cuộc điều tra |
| Mô tả | Nhịp dữ liệu và hướng kiểm tra | Quan sát, giả thuyết và giới hạn |
| Kiểm tra bảo trì | Theo schema hiện hành | Giữ bối cảnh lịch sử rõ ràng |

Cùng một query không làm hai tài sản tương đương. Tên, thời gian và kết luận đi kèm quyết định người mở nên sử dụng kết quả thế nào.

## 16. Quy trình bàn giao một hướng điều tra

Một bàn giao có thể theo cấu trúc:

1. Nêu tác động hoặc câu hỏi đang kiểm tra.
2. Cung cấp view hoặc link đã mở lại để xác nhận.
3. Ghi thời gian tuyệt đối và timezone nếu liên quan incident.
4. Nêu query, phạm vi dữ liệu và quyền cần thiết ở mức phù hợp.
5. Chọn một vài record đại diện hoặc mã tham chiếu được phép.
6. Phân biệt quan sát với giả thuyết.
7. Nêu bước kiểm tra tiếp theo và giới hạn còn thiếu.

Không cần kể mọi thao tác đã bấm. Tập trung những điều người nhận cần để tái hiện và tiếp tục công việc.

Ví dụ một giới hạn quan trọng: “chưa xác nhận mọi replica đều gửi logs”. Người nhận có thể ưu tiên kiểm tra độ bao phủ thay vì xem một query trống là không có lỗi.

## 17. Danh sách kiểm chứng trước khi giới thiệu view

- Mục đích và tên đủ rõ.
- Query đã được thử với record đại diện.
- Organization, site và tập dữ liệu đúng.
- Thời gian cùng timezone đã được xác nhận hoặc ghi rõ phần cần chọn lại.
- View mở lại khôi phục những trạng thái đã dự kiến.
- Severity, field số và cột không gây hiểu sai.
- Link không chứa secret hoặc dữ liệu không cần thiết.
- Người nhận có cách xác nhận quyền và phạm vi của mình.
- Kết luận không vượt bằng chứng.
- Có người phụ trách và mốc cần đánh giá lại khi cấu hình đổi.

Các mục này phục vụ chất lượng tài sản chia sẻ, không tạo một quy trình xin quyền mới cho việc đọc hoặc lưu cấu hình trong phạm vi đã được giao.

## 18. Bài tập thực hành tư duy

Một view tên “Lỗi” dùng thời gian 15 phút gần nhất và query chỉ tìm từ ERROR. Nó được gửi hai giờ sau incident. Người nhận ở organization khác mở link, thấy ít kết quả và kết luận hệ thống đã phục hồi. Tuần sau, một người sửa view thành staging để kiểm thử nhưng vẫn giữ tên cũ.

Hãy đề xuất:

1. Tên cùng mục đích rõ hơn cho view vận hành và incident.
2. Query nền cần lọc service, env và status ra sao?
3. Những mốc thời gian nào cần được ghi để tái hiện incident?
4. Khi mở lại view, cần kiểm tra những state nào thực sự được lưu?
5. Người nhận cần xác nhận những ngữ cảnh và quyền nào?
6. Vì sao ít kết quả chưa chứng minh phục hồi?
7. Cách cập nhật hoặc tạo bản riêng để không làm mục đích dùng chung đổi âm thầm?
8. Những thông tin nào cần đi cùng link để bàn giao tiếp tục điều tra?

Bài làm đạt yêu cầu khi phân biệt view động với bằng chứng lịch sử, giữ query cùng thời gian rõ và không coi đường dẫn là quyền truy cập.

## 19. Tự kiểm tra

1. Saved view lưu gì và không tự đóng băng điều gì?
2. Vì sao phải mở lại sau khi lưu?
3. View vận hành và view incident khác nhau ở ngữ cảnh nào?
4. Khi chia sẻ, query cùng link chưa đủ nếu thiếu những thông tin gì?
5. Quyền sửa view khác quyền đọc logs ra sao?
6. Dữ liệu retention hoặc đến muộn có thể làm hai lần mở view khác nhau thế nào?
7. Một cột bị ẩn có nghĩa field đã bị xóa không?
8. Khi service hoặc field đổi, cần kiểm tra những phụ thuộc nào?
9. Làm sao bàn giao một giả thuyết mà không trình bày nó như nguyên nhân đã xác nhận?

Hãy trả lời bằng mục đích, query, thời gian và phạm vi người nhận có thể xem. Một saved view hữu ích khi người khác không chỉ mở được mà còn hiểu chính xác nó trả lời câu hỏi nào và còn giới hạn gì.
