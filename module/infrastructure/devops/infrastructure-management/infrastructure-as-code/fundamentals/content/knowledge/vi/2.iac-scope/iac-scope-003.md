# Vai trò của điều phối, tự động hóa và Infrastructure as Code

Khi quản lý hạ tầng bằng mã, ba năng lực thường xuất hiện cùng nhau: **Infrastructure as Code (IaC)** mô tả hạ tầng cần có, **tự động hóa** thực hiện các thao tác lặp lại, còn **điều phối** kết nối các thao tác thành một quy trình có thứ tự và điều kiện rõ ràng. Chúng phối hợp để tạo, thay đổi và kiểm tra hạ tầng một cách nhất quán.

Hiểu đúng vai trò của từng năng lực giúp nhóm tránh hai vấn đề phổ biến: dùng nhiều tập lệnh rời rạc khiến khó biết trạng thái hạ tầng mong muốn nằm ở đâu, hoặc xây dựng một quy trình tự động nhưng thiếu bước kiểm tra và kiểm soát thay đổi.

## 1. Ba khái niệm và câu hỏi chúng giải quyết

### Infrastructure as Code: hạ tầng cần ở trạng thái nào?

IaC biểu diễn tài nguyên hạ tầng và cấu hình của chúng bằng các tệp mã hoặc định nghĩa có thể quản lý theo phiên bản. Thay vì tạo mạng, máy chủ, quyền truy cập hay dịch vụ bằng các thao tác thủ công trên giao diện quản trị, nhóm mô tả trạng thái mong muốn rồi dùng công cụ IaC để đối chiếu và đưa môi trường về trạng thái đó.

Một định nghĩa IaC thường thể hiện:

- **Tài nguyên:** mạng, mạng con, bộ cân bằng tải, máy ảo, cơ sở dữ liệu, chính sách truy cập và các thành phần liên quan.
- **Thuộc tính mong muốn:** kích thước, vùng triển khai, cấu hình mạng, nhãn, quyền và các tham số vận hành.
- **Quan hệ phụ thuộc:** tài nguyên nào cần tồn tại trước hoặc cần thông tin từ tài nguyên nào.
- **Đầu vào và đầu ra:** giá trị thay đổi theo môi trường và thông tin được xuất ra để thành phần khác sử dụng.

Nhiều công cụ IaC sử dụng cách mô tả khai báo: người viết nêu trạng thái đích, công cụ xác định các thao tác cần thiết. Một số công cụ cho phép mô tả hạ tầng bằng chương trình hoặc kết hợp nhiều cách tiếp cận. Điểm cốt lõi vẫn là định nghĩa hạ tầng được lưu trữ, xem xét và tái sử dụng như mã nguồn.

IaC tạo ra nguồn tham chiếu có thể kiểm tra cho cấu hình hạ tầng. Khi mã được quản lý trong hệ thống kiểm soát phiên bản, nhóm có thể xem ai thay đổi điều gì, vì sao thay đổi được đề xuất và phiên bản nào đã được áp dụng.

### Tự động hóa: thao tác nào có thể được thực hiện nhất quán?

Tự động hóa (automation) dùng chương trình, tập lệnh hoặc công cụ để thực hiện một hay nhiều thao tác mà trước đây con người phải làm thủ công. Tự động hóa có thể được kích hoạt bởi một sự kiện, lịch chạy hoặc yêu cầu của người vận hành.

Trong quy trình IaC, tự động hóa có thể:

- định dạng và kiểm tra cú pháp mã;
- xác thực cấu hình, kiểm tra chính sách và quét rủi ro bảo mật;
- tạo kế hoạch thay đổi để xem trước tài nguyên sẽ được thêm, sửa hoặc xóa;
- gọi công cụ IaC để áp dụng kế hoạch đã được chấp thuận;
- chạy kiểm tra sau triển khai và thu thập kết quả;
- phát hiện thay đổi ngoài quy trình quản lý mã.

Tự động hóa giúp thao tác có thể lặp lại, giảm lỗi do nhập liệu và cung cấp kết quả nhất quán. Tuy nhiên, tự động hóa một thao tác không tự động bảo đảm thao tác đó đúng hoặc an toàn. Lệnh xóa tài nguyên chạy tự động vẫn có thể gây gián đoạn nếu thiếu kiểm tra, giới hạn quyền và bước phê duyệt phù hợp.

### Điều phối: các thao tác cần diễn ra theo trình tự nào?

Điều phối (orchestration) tổ chức nhiều thao tác hoặc hệ thống thành một quy trình thống nhất. Nó xác định thứ tự thực hiện, điều kiện chuyển bước, cách xử lý lỗi, thời điểm chờ và những điểm cần con người quyết định.

Ví dụ, một quy trình triển khai có thể yêu cầu kiểm tra mã thành công trước khi tạo kế hoạch; kế hoạch phải được người có thẩm quyền duyệt trước khi áp dụng; kiểm tra sau triển khai phải đạt trước khi đánh dấu quy trình hoàn tất. Công cụ điều phối quản lý các quan hệ và điều kiện này.

Điều phối thường xuất hiện trong pipeline CI/CD, workflow engine hoặc hệ thống vận hành nhiều bước. Một công cụ có thể vừa cung cấp tính năng tự động hóa vừa điều phối quy trình; hãy phân biệt theo trách nhiệm mà nó đảm nhận.

| Năng lực | Câu hỏi chính | Trách nhiệm điển hình |
|---|---|---|
| IaC | Hạ tầng mong muốn được mô tả ra sao? | Khai báo tài nguyên, thuộc tính, phụ thuộc và cấu hình cần quản lý |
| Tự động hóa | Thao tác cần thực hiện là gì? | Chạy kiểm tra, tạo kế hoạch, áp dụng thay đổi và xác minh kết quả |
| Điều phối | Khi nào và theo điều kiện nào thì chạy từng thao tác? | Sắp xếp thứ tự, quản lý luồng công việc, phê duyệt, lỗi và thử lại |

## 2. Cách ba năng lực phối hợp

Có thể hình dung mối quan hệ này qua ba câu hỏi liên tiếp:

1. **IaC xác định trạng thái đích.** Mã mô tả những tài nguyên cần có và cách chúng liên kết với nhau.
2. **Tự động hóa thực hiện công việc.** Các công cụ kiểm tra mã, tính toán thay đổi, áp dụng cấu hình và xác minh hạ tầng.
3. **Điều phối quản lý toàn bộ luồng.** Quy trình quyết định bước nào chạy trước, bước nào phụ thuộc bước nào, khi nào cần phê duyệt và khi nào phải dừng.

Ba vai trò bổ trợ lẫn nhau. IaC có thể được áp dụng thủ công nếu chưa có pipeline; tự động hóa có thể chạy mà không cần IaC, chẳng hạn gửi báo cáo định kỳ; điều phối có thể kết nối các hệ thống khác nhau. Khi kết hợp, nhóm có một quy trình có thể kiểm tra từ định nghĩa ban đầu đến kết quả sau triển khai.

Ví dụ, một ứng dụng web cần mạng riêng, mạng con, quy tắc tường lửa, máy chủ và bộ cân bằng tải. Mã IaC mô tả các thành phần đó và quan hệ phụ thuộc. Các tác vụ tự động kiểm tra định nghĩa, tạo kế hoạch và triển khai tài nguyên. Pipeline điều phối các tác vụ theo trình tự, yêu cầu phê duyệt trước thay đổi có ảnh hưởng lớn và chỉ báo thành công sau khi kiểm tra dịch vụ đạt yêu cầu.

## 3. Ví dụ qua vòng đời của một thay đổi hạ tầng

Giả sử nhóm cần tăng số lượng máy chủ cho môi trường thử nghiệm. Một quy trình được tổ chức tốt có thể diễn ra như sau:

| Giai đoạn | Vai trò của IaC | Vai trò của tự động hóa | Vai trò của điều phối |
|---|---|---|---|
| Đề xuất thay đổi | Người phát triển sửa tham số trong mã | Công cụ định dạng và kiểm tra cú pháp | Kích hoạt quy trình khi có thay đổi được gửi lên hệ thống quản lý mã |
| Xác thực | Cung cấp định nghĩa cần kiểm tra | Chạy kiểm tra cấu hình, chính sách và bảo mật | Chỉ cho phép tạo kế hoạch khi các bước kiểm tra đạt |
| Xem trước | Là đầu vào để tính toán trạng thái đích | Tạo kế hoạch, thể hiện tài nguyên sẽ thay đổi | Gửi kết quả đến người có thẩm quyền và chờ quyết định nếu cần |
| Áp dụng | Là căn cứ để công cụ tạo hoặc cập nhật tài nguyên | Chạy lệnh áp dụng bằng danh tính có quyền phù hợp | Chỉ chạy sau khi đáp ứng điều kiện phê duyệt; dừng luồng nếu có lỗi |
| Xác minh | Mô tả trạng thái mong muốn để đối chiếu | Chạy kiểm tra kết nối, tình trạng dịch vụ và cấu hình | Tổng hợp kết quả, thông báo hoàn tất hoặc chuyển sang quy trình xử lý lỗi |

Luồng tổng quát có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Thay đổi mã IaC] --> B[Kiểm tra và xác thực]
    B --> C[Tạo kế hoạch thay đổi]
    C --> D{Kế hoạch được chấp thuận?}
    D -- Chưa --> E[Điều chỉnh hoặc từ chối thay đổi]
    D -- Rồi --> F[Áp dụng hạ tầng]
    F --> G[Kiểm tra sau triển khai]
    G --> H{Kết quả đạt yêu cầu?}
    H -- Không --> I[Dừng và xử lý sự cố]
    H -- Có --> J[Hoàn tất và tiếp tục giám sát]
```

Điều phối không thay thế bước đánh giá của con người. Với thay đổi có thể xóa dữ liệu, mở rộng quyền truy cập hoặc gây gián đoạn dịch vụ, quy trình nên yêu cầu xem xét kế hoạch và xác nhận trước khi thực hiện. Mức kiểm soát cần tương xứng với phạm vi ảnh hưởng của thay đổi.

## 4. Phụ thuộc, state và sai lệch cấu hình trong quy trình

Ba năng lực trên cần phối hợp với cách IaC quản lý phụ thuộc và state.

**Đồ thị phụ thuộc** mô tả quan hệ giữa các tài nguyên. Chẳng hạn, máy chủ có thể cần mạng con tồn tại trước, còn bộ cân bằng tải cần biết nhóm máy chủ đích. Công cụ IaC thường dựa trên quan hệ này để xác định thứ tự tạo, cập nhật hoặc xóa tài nguyên. Điều phối quy trình ở cấp cao hơn, chẳng hạn yêu cầu kiểm tra mạng thành công trước khi chạy kiểm tra ứng dụng.

**State** là dữ liệu mà công cụ IaC sử dụng để liên kết định nghĩa trong mã với các tài nguyên thực tế đã được quản lý. State hỗ trợ công cụ xác định tài nguyên hiện có và tính toán kế hoạch thay đổi. Nó không thay thế mã mô tả trạng thái mong muốn, cũng không nên được xem là tệp thông thường để sửa tùy ý.

Vì state có thể chứa thông tin nhạy cảm hoặc dữ liệu quan trọng cho việc quản lý tài nguyên, nhóm cần bảo vệ quyền truy cập, mã hóa nơi lưu trữ, sao lưu và sử dụng cơ chế khóa khi nhiều người hoặc pipeline có thể thao tác cùng lúc. Quy trình điều phối cần tránh để nhiều lượt áp dụng xung đột trên cùng một state.

**Sai lệch cấu hình (configuration drift)** xảy ra khi hạ tầng thực tế thay đổi mà mã IaC chưa phản ánh, ví dụ người vận hành chỉnh quy tắc tường lửa trực tiếp trên giao diện quản trị. Tự động hóa có thể chạy kiểm tra định kỳ để phát hiện sai lệch và tạo báo cáo. Nhóm cần đánh giá nguyên nhân rồi quyết định cập nhật mã để tiếp nhận thay đổi hợp lệ hoặc áp dụng lại cấu hình đã được phê duyệt. Không nên tự động ghi đè mọi sai lệch mà không xem xét tác động.

## 5. Xác định đúng phạm vi của từng năng lực

Không phải mọi công việc vận hành đều cần được mô tả thành tài nguyên IaC. Có thể dùng các câu hỏi sau để xác định trách nhiệm chính:

- **Dùng IaC** khi cần quản lý vòng đời của tài nguyên hạ tầng hoặc cấu hình nền tảng theo cách có thể xem xét, tái tạo và đối chiếu, chẳng hạn mạng, máy chủ, quyền truy cập, cơ sở dữ liệu được quản lý và chính sách hạ tầng.
- **Dùng tự động hóa** khi cần thực hiện một thao tác lặp lại hoặc có quy tắc rõ ràng, chẳng hạn kiểm tra mã, tạo bản dựng, chạy kiểm thử, thu thập số liệu hoặc thực hiện tác vụ bảo trì.
- **Dùng điều phối** khi công việc gồm nhiều bước, có phụ thuộc, nhánh điều kiện, thời gian chờ, phê duyệt hoặc cần phối hợp nhiều hệ thống và nhóm.

Một thao tác có thể nằm ở ranh giới giữa các nhóm. Ví dụ, một công cụ quản lý cấu hình có thể tự động cài đặt gói phần mềm trên máy chủ; một pipeline có thể gọi công cụ IaC để cấp phát máy chủ rồi gọi công cụ cấu hình để chuẩn bị hệ điều hành. Hãy phân loại theo mục tiêu và nguồn quản lý trạng thái, thay vì chỉ dựa vào tên sản phẩm.

Đặc biệt, nếu một tập lệnh thay đổi trực tiếp tài nguyên đang do IaC quản lý, mã IaC có thể không còn phản ánh hạ tầng thực tế. Khi thay đổi có tính lâu dài, hãy cập nhật định nghĩa IaC và đưa thay đổi qua quy trình kiểm tra phù hợp. Với thao tác vận hành tạm thời, cần xác định rõ thời hạn, người chịu trách nhiệm và cách đưa môi trường về trạng thái được quản lý.

## 6. Nguyên tắc thiết kế quy trình an toàn và có thể lặp lại

Một quy trình kết hợp IaC, tự động hóa và điều phối nên tuân theo các nguyên tắc sau:

1. **Quản lý mã và thay đổi theo phiên bản.** Lưu định nghĩa IaC trong hệ thống kiểm soát phiên bản, yêu cầu mô tả mục đích thay đổi và cho phép xem lại lịch sử.
2. **Xem trước trước khi áp dụng.** Tạo kế hoạch thay đổi, làm rõ tài nguyên sẽ thêm, sửa hoặc xóa. Đặt bước phê duyệt cho thay đổi có tác động lớn.
3. **Giới hạn quyền thực thi.** Mỗi pipeline hoặc tác vụ chỉ nên có quyền cần thiết cho phạm vi công việc. Tách quyền đọc, lập kế hoạch và áp dụng khi quy trình yêu cầu.
4. **Bảo vệ bí mật.** Không ghi khóa truy cập, mật khẩu hoặc token trực tiếp vào mã, đầu ra pipeline hay nhật ký. Dùng hệ thống quản lý bí mật và thông tin xác thực ngắn hạn khi có thể; kiểm soát cả quyền đọc state vì state có thể chứa dữ liệu nhạy cảm.
5. **Thiết kế thao tác có thể thử lại an toàn.** Xác định bước nào có thể chạy lại, bước nào cần kiểm tra trạng thái trước khi chạy và cách xử lý khi một phần quy trình đã hoàn tất nhưng bước sau thất bại.
6. **Kiểm soát truy cập đồng thời vào state.** Sử dụng lưu trữ state phù hợp và khóa thao tác để tránh hai lượt triển khai cùng cập nhật một trạng thái quản lý.
7. **Xác minh sau khi thay đổi.** Kiểm tra tài nguyên và dịch vụ thực tế, ghi nhận kết quả, đồng thời duy trì khả năng phát hiện sai lệch về sau.
8. **Làm rõ cách xử lý lỗi.** Xác định điều kiện dừng, người nhận thông báo, cách khôi phục hoặc thao tác bù. Không giả định rằng mọi thay đổi hạ tầng đều có thể hoàn tác tự động.

## 7. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Có tập lệnh tự động nghĩa là đã có IaC | Tập lệnh có thể thực hiện thao tác nhưng không nhất thiết mô tả trạng thái đích, phụ thuộc và state của hạ tầng. |
| Có mã IaC thì không cần điều phối | IaC mô tả hạ tầng; quy trình vẫn cần quyết định khi nào kiểm tra, phê duyệt, áp dụng và xác minh. |
| Điều phối và tự động hóa là một khái niệm | Tự động hóa thực hiện thao tác; điều phối quản lý mối quan hệ và luồng giữa nhiều thao tác. Một sản phẩm có thể cung cấp cả hai. |
| Kế hoạch thay đổi thành công đồng nghĩa triển khai an toàn | Kế hoạch chỉ cho biết các thay đổi dự kiến theo thông tin hiện có. Cần xem xét quyền, tác động, điều kiện môi trường và xác minh sau khi áp dụng. |
| Phát hiện drift thì luôn phải ghi đè hạ tầng thực tế | Sai lệch cần được điều tra. Có thể cần cập nhật mã để tiếp nhận thay đổi hợp lệ hoặc khôi phục cấu hình đã thống nhất. |

## 8. Tự kiểm tra

Với một thay đổi hạ tầng cụ thể, hãy thử trả lời:

- Trạng thái hạ tầng mong muốn được mô tả ở đâu và được quản lý phiên bản như thế nào?
- Những thao tác nào có thể tự động hóa, và kết quả nào chứng minh chúng đã thành công?
- Các bước phụ thuộc nhau ra sao, điểm nào cần phê duyệt và khi nào quy trình phải dừng?
- State được lưu trữ, khóa, sao lưu và bảo vệ quyền truy cập như thế nào?
- Nếu hạ tầng thực tế khác mã IaC hoặc một bước triển khai thất bại, nhóm sẽ điều tra và khôi phục ra sao?

Khi trả lời rõ các câu hỏi này, nhóm có thể thiết kế quy trình trong đó IaC giữ vai trò mô tả và quản lý hạ tầng, tự động hóa thực hiện công việc lặp lại, còn điều phối bảo đảm các công việc diễn ra đúng thứ tự và dưới những điều kiện đã xác định.
