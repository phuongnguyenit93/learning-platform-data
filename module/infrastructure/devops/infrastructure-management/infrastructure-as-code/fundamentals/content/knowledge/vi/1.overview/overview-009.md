# Những khái niệm cần phân biệt trước khi học công cụ cụ thể

Infrastructure as Code (IaC) giúp mô tả, tạo lập và thay đổi hạ tầng bằng các tệp có thể đọc, rà soát và quản lý như mã nguồn. Khi mới học IaC, rất dễ nhầm lẫn giữa cấu hình mong muốn, hạ tầng đang tồn tại, dữ liệu state mà công cụ lưu lại, hay giữa việc tạo máy chủ và cấu hình phần mềm bên trong máy chủ. Nếu không phân biệt được các khái niệm này, người học có thể hiểu sai kế hoạch thay đổi, vô tình ghi đè tài nguyên đang chạy hoặc tạo ra những môi trường khó tái tạo.

Bài học này xây dựng một mô hình tư duy chung, độc lập với cú pháp và tên gọi của từng công cụ. Khi đã hiểu các khái niệm, người học có thể áp dụng chúng khi tìm hiểu bất kỳ nền tảng IaC nào.

## 1. Infrastructure as Code là gì?

Hạ tầng của một hệ thống có thể bao gồm mạng ảo, subnet, máy chủ, bộ cân bằng tải, cơ sở dữ liệu, lưu trữ, DNS, tường lửa, quyền truy cập và các dịch vụ được quản lý. Trước đây, kỹ sư thường tạo và cấu hình các thành phần này bằng giao diện quản trị hoặc thao tác thủ công. IaC đưa mô tả hạ tầng vào các tệp có cấu trúc, sau đó dùng công cụ tự động để chuyển mô tả đó thành tài nguyên thực tế.

Một quy trình IaC điển hình có các thành phần:

- **Mã cấu hình** mô tả tài nguyên cần có, thuộc tính của chúng và mối quan hệ giữa chúng.
- **Công cụ IaC** đọc cấu hình, so sánh với thông tin đã biết về hạ tầng và tính toán những thay đổi cần thực hiện.
- **Provider hoặc bộ tích hợp** giao tiếp với API của nền tảng đích, chẳng hạn nhà cung cấp cloud, nền tảng ảo hóa hoặc hệ thống quản lý cấu hình.
- **Hạ tầng thực tế** là các tài nguyên đang tồn tại và phục vụ hệ thống.
- **State** là dữ liệu công cụ dùng để ghi nhận mối liên hệ giữa các đối tượng được khai báo và tài nguyên thực tế, cùng một số thông tin cần cho các lần chạy tiếp theo.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A["Mã IaC trong hệ thống quản lý phiên bản"] --> B["Công cụ IaC"]
    B --> C["Tính toán kế hoạch thay đổi"]
    C --> D["Provider hoặc API tích hợp"]
    D --> E["Hạ tầng thực tế"]
    B <--> F["State"]
    E -. "Thông tin quan sát được" .-> B
    C --> G["Rà soát và phê duyệt"]
    G --> D
~~~

IaC không đơn thuần là lưu một tập lệnh tạo máy chủ vào Git. Giá trị của IaC nằm ở việc mô tả hạ tầng một cách có cấu trúc, có thể xem lại lịch sử, tái sử dụng, kiểm tra thay đổi và thực thi nhất quán. Một tập lệnh thủ công vẫn có thể hữu ích, nhưng nếu không thể xác định rõ tài nguyên nào được quản lý, trạng thái mong muốn là gì và lần chạy tiếp theo sẽ làm gì, tập lệnh đó chưa cung cấp đầy đủ các đặc tính thường kỳ vọng ở một quy trình IaC.

IaC cũng không tự động bảo đảm hạ tầng an toàn hoặc chất lượng. Mã cấu hình vẫn có thể mở cổng mạng quá rộng, cấp quyền dư thừa, tạo tài nguyên tốn kém hoặc chứa thông tin bí mật. Kết quả phụ thuộc vào cách tổ chức mã, cách kiểm tra kế hoạch, quản lý state, kiểm soát quyền và quy trình triển khai.

## 2. Trạng thái mong muốn, trạng thái thực tế và state

Đây là ba khái niệm có liên quan nhưng không đồng nghĩa.

### Trạng thái mong muốn (desired state)

Trạng thái mong muốn là điều người vận hành muốn hệ thống có. Nó được thể hiện qua mã cấu hình và các giá trị đầu vào. Ví dụ, một dịch vụ cần có hai máy chủ cùng loại, đặt trong subnet riêng, có bộ cân bằng tải ở phía trước và chỉ cho phép lưu lượng ứng dụng từ bộ cân bằng tải.

Mô tả này thể hiện ý định. Nó không chứng minh rằng các tài nguyên đã được tạo thành công hoặc hiện vẫn tồn tại.

### Trạng thái thực tế (actual state)

Trạng thái thực tế là những gì đang tồn tại trên nền tảng đích tại một thời điểm. Máy chủ có thể đã bị xóa bằng giao diện quản trị, quy tắc tường lửa có thể bị chỉnh sửa thủ công hoặc một tài nguyên có thể được tạo ngoài quy trình IaC.

Trạng thái thực tế có thể thay đổi mà không có commit mới trong kho mã. Vì vậy, chỉ đọc mã cấu hình không đủ để kết luận hạ tầng đang chạy đúng như mô tả.

### State của công cụ IaC

State là dữ liệu công cụ duy trì để theo dõi các tài nguyên mà nó quản lý. State thường liên kết tên hoặc địa chỉ logic trong mã với định danh của tài nguyên trên nền tảng đích. Nó có thể lưu thêm thuộc tính, thông tin phụ thuộc và dữ liệu cần thiết để tính toán thay đổi.

State không phải bản sao đầy đủ, cập nhật tức thời của toàn bộ hạ tầng. Nó cũng không phải mã cấu hình. Có thể hình dung:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Desired state | Ta muốn có gì? | Hai máy chủ, một mạng riêng, một bộ cân bằng tải |
| Actual state | Hiện có gì trên nền tảng? | Một máy chủ đã bị xóa, quy tắc mạng đã thay đổi |
| State | Công cụ đang ghi nhận và liên kết những gì? | Địa chỉ logic của máy chủ được liên kết với ID tài nguyên trên cloud |

Ba trạng thái có thể không đồng bộ. Ví dụ, mã yêu cầu hai máy chủ, state ghi nhận hai máy chủ, nhưng một máy chủ đã bị xóa trực tiếp trên cloud. Khi đó, desired state và state có thể vẫn thể hiện hai máy chủ trong khi actual state chỉ còn một. Công cụ cần quan sát lại nền tảng để phát hiện khác biệt và lập kế hoạch khôi phục.

Một trường hợp khác là tài nguyên vẫn tồn tại nhưng state bị mất. Công cụ có thể không biết tài nguyên đó thuộc về cấu hình nào. Nếu chạy tạo mới một cách thiếu kiểm soát, người vận hành có thể tạo tài nguyên trùng lặp. Trường hợp này thường cần khôi phục state từ bản sao lưu hoặc đưa tài nguyên hiện có vào phạm vi quản lý bằng cơ chế import/adopt phù hợp với công cụ.

**Điểm cần nhớ:** mã cấu hình mô tả ý định; nền tảng nắm giữ hạ tầng thực tế; state giúp công cụ theo dõi các tài nguyên được quản lý. Không nên tùy tiện sửa hoặc xóa state để giải quyết một sai lệch mà chưa hiểu quan hệ giữa ba phần này.

## 3. Drift là gì?

Configuration drift (sai lệch cấu hình) xảy ra khi hạ tầng thực tế khác với trạng thái được mô tả hoặc kỳ vọng trong mã IaC. Drift có thể xuất hiện do:

- Người vận hành sửa tài nguyên trực tiếp trên giao diện hoặc bằng CLI.
- Một nhóm hoặc công cụ khác thay đổi tài nguyên mà không cập nhật mã IaC.
- Một tài nguyên bị xóa, thay thế hoặc thay đổi ngoài dự kiến.
- Một thay đổi tự động từ nền tảng làm thuộc tính thực tế khác với cấu hình.
- Mã cấu hình được cập nhật nhưng chưa được áp dụng.

Ví dụ, mã quy định chỉ cho phép máy chủ ứng dụng nhận kết nối từ bộ cân bằng tải. Một người vận hành tạm thời mở cổng quản trị ra Internet để xử lý sự cố rồi quên đóng lại. Hạ tầng có thể vẫn hoạt động, nhưng đã lệch khỏi cấu hình mong muốn và tạo ra rủi ro bảo mật.

Drift không nhất thiết có nghĩa là hệ thống đang hỏng. Nó có nghĩa là có sự khác biệt cần được hiểu và xử lý. Cách xử lý phụ thuộc vào việc thay đổi ngoài mã có chủ đích hay không:

1. Nếu thay đổi thủ công là không mong muốn, cập nhật lại hạ tầng để đưa nó về trạng thái được phê duyệt.
2. Nếu thay đổi là yêu cầu mới, cập nhật mã IaC, rà soát kế hoạch rồi áp dụng để mã và hạ tầng cùng phản ánh quyết định đó.
3. Nếu chưa rõ thay đổi có chủ đích hay không, dừng việc áp dụng tự động và xác minh với người sở hữu hệ thống.

Không nên mặc định mọi drift đều phải bị ghi đè. Một thay đổi ngoài mã có thể là biện pháp khắc phục khẩn cấp hoặc yêu cầu vận hành hợp lệ. Trước khi đồng bộ, cần xác định đâu là trạng thái được chấp nhận.

## 4. Khai báo (declarative) và mệnh lệnh (imperative)

Hai cách tiếp cận này mô tả cách yêu cầu hệ thống thực hiện công việc.

**Khai báo** tập trung vào kết quả cuối cùng. Người viết mô tả tài nguyên và thuộc tính mong muốn; công cụ quyết định cần tạo, cập nhật hay thay thế những gì để đạt kết quả đó.

Ví dụ minh họa, không gắn với cú pháp của một công cụ cụ thể:

~~~yaml
application_environment:
  network: private
  application_servers:
    count: 2
    size: small
  database:
    backups_enabled: true
  inbound_access:
    source: load_balancer
    application_port: 8443
~~~

Mô tả trên nói rằng môi trường cần có hai máy chủ ứng dụng loại nhỏ, mạng riêng và cơ sở dữ liệu bật sao lưu. Nó không quy định từng lệnh API phải gọi theo thứ tự nào.

**Mệnh lệnh** tập trung vào các bước cần thực hiện. Người viết chỉ rõ thao tác và thứ tự, chẳng hạn tạo mạng, tạo subnet, tạo máy chủ, cài gói phần mềm rồi khởi động dịch vụ.

~~~text
1. Tạo mạng riêng.
2. Tạo subnet ứng dụng.
3. Tạo hai máy chủ trong subnet.
4. Cài gói phụ thuộc trên từng máy chủ.
5. Khởi động dịch vụ ứng dụng.
~~~

Cách mệnh lệnh phù hợp khi cần kiểm soát trình tự chi tiết hoặc thực hiện một quy trình tác vụ cụ thể. Cách khai báo hữu ích khi muốn mô tả trạng thái đích và để công cụ tính toán chênh lệch. Nhiều hệ thống kết hợp cả hai: phần lớn tài nguyên được mô tả khai báo, trong khi một số bước khởi tạo hoặc tích hợp được thực hiện bằng tác vụ mệnh lệnh.

Không nên kết luận rằng khai báo luôn tốt hơn hoặc mệnh lệnh luôn lỗi thời. Cần chọn cách phù hợp với bản chất công việc, khả năng kiểm soát trạng thái và yêu cầu vận hành. Với hạ tầng dài hạn, việc mô tả trạng thái mong muốn và quản lý chênh lệch thường giúp việc rà soát, lặp lại và phục hồi dễ kiểm soát hơn.

## 5. Provisioning, configuration management và triển khai ứng dụng

Các hoạt động này thường xuất hiện trong cùng một quy trình nhưng giải quyết những lớp vấn đề khác nhau.

| Hoạt động | Mục tiêu chính | Ví dụ |
|---|---|---|
| Provisioning (cấp phát hạ tầng) | Tạo hoặc thay đổi tài nguyên nền tảng | Tạo mạng, máy ảo, ổ đĩa, cơ sở dữ liệu, quyền truy cập |
| Configuration management (quản lý cấu hình máy và dịch vụ) | Đưa hệ điều hành hoặc máy chủ về cấu hình cần thiết | Tạo người dùng, cài gói, quản lý tệp cấu hình, bật dịch vụ |
| Application deployment (triển khai ứng dụng) | Đưa một phiên bản ứng dụng vào môi trường chạy | Phát hành image, cập nhật binary, thay đổi phiên bản ứng dụng |

Ví dụ, để đưa một ứng dụng web lên môi trường mới, nhóm có thể cần cấp phát mạng và máy chủ, cấu hình hệ điều hành và cài đặt runtime, sau đó triển khai phiên bản ứng dụng. Một công cụ hoặc nền tảng có thể hỗ trợ nhiều hoạt động, nhưng ranh giới khái niệm vẫn hữu ích vì mỗi hoạt động có vòng đời, quyền hạn và cách kiểm tra riêng.

IaC thường được dùng rộng rãi cho provisioning. Nó cũng có thể quản lý một phần cấu hình hệ thống hoặc dịch vụ. Tuy nhiên, cần làm rõ công cụ nào sở hữu từng phần cấu hình. Nếu hai hệ thống cùng quản lý một thuộc tính, chúng có thể liên tục ghi đè lẫn nhau. Ví dụ, IaC đặt kích thước máy chủ theo một giá trị trong khi một hệ thống khác tự động điều chỉnh kích thước; nếu không có quy ước sở hữu, hai bên sẽ tạo ra thay đổi lặp đi lặp lại.

## 6. Resource, dependency và module

**Resource (tài nguyên)** là đối tượng hạ tầng được khai báo và quản lý, chẳng hạn một mạng, máy ảo, bucket lưu trữ hoặc bản ghi DNS. Resource có thuộc tính, định danh và vòng đời riêng. Tạo, cập nhật, thay thế hoặc xóa resource có thể gây ảnh hưởng khác nhau đến hệ thống.

**Dependency (phụ thuộc)** thể hiện một tài nguyên cần tài nguyên khác tồn tại hoặc sẵn sàng trước khi một thao tác được thực hiện. Chẳng hạn, máy chủ cần subnet; bộ cân bằng tải cần nhóm máy chủ đích; bản ghi DNS cần địa chỉ hoặc tên của dịch vụ. Công cụ có thể suy ra một số quan hệ từ tham chiếu trong cấu hình, hoặc người viết phải khai báo rõ.

Các phụ thuộc thường tạo thành một đồ thị có hướng. Công cụ dùng đồ thị đó để xác định thứ tự thực hiện. Nếu hai tài nguyên phụ thuộc vòng tròn vào nhau, kế hoạch có thể không xác định được thứ tự hợp lệ. Vì vậy, việc hiểu phụ thuộc giúp người học đọc kế hoạch và tìm nguyên nhân khi một thay đổi không thể thực hiện.

**Module (mô-đun)** là đơn vị đóng gói các resource và logic liên quan thành một thành phần có thể tái sử dụng. Ví dụ, một mô-đun mạng có thể tạo mạng, subnet và quy tắc định tuyến; một mô-đun ứng dụng có thể tạo nhóm máy chủ và bộ cân bằng tải. Mô-đun nên có đầu vào được xác định rõ và đầu ra hữu ích cho thành phần gọi nó.

Không nên nhầm module với environment (môi trường). Module mô tả một thành phần có thể tái sử dụng; environment là một lần triển khai hoặc một tập cấu hình dành cho một mục đích như development, staging hay production. Cùng một module có thể được dùng ở nhiều môi trường với giá trị đầu vào khác nhau.

## 7. Idempotence, tính lặp lại và khả năng tái tạo

Ba khái niệm này gần nhau nhưng nói về những thuộc tính khác nhau.

**Idempotence (tính lũy đẳng)** nghĩa là thực hiện cùng một thao tác nhiều lần trong cùng điều kiện sẽ đưa hệ thống về cùng một kết quả như thực hiện một lần. Ví dụ, thao tác đảm bảo một người dùng hệ thống tồn tại sẽ không tạo thêm một người dùng trùng lặp mỗi lần chạy. Nếu người dùng đã có và cấu hình đúng, lần chạy tiếp theo không cần thay đổi.

Idempotence không có nghĩa là mọi lần chạy đều không làm gì. Nếu trạng thái thực tế khác trạng thái mong muốn, lần chạy đầu tiên có thể tạo hoặc sửa tài nguyên; những lần chạy sau, khi trạng thái đã hội tụ, mới không cần thay đổi. Một tập lệnh chỉ chạy lệnh tạo mới mỗi lần mà không kiểm tra trạng thái thường không có tính chất này.

**Repeatability (khả năng lặp lại)** là khả năng thực hiện lại quy trình với cùng đầu vào và điều kiện đã kiểm soát để nhận được kết quả nhất quán. Điều này đòi hỏi quản lý phiên bản mã, đầu vào, công cụ và phụ thuộc.

**Reproducibility (khả năng tái tạo)** nhấn mạnh khả năng dựng lại một môi trường tương đương từ những thông tin và thành phần đã được ghi nhận. Nếu cấu hình tham chiếu một phiên bản image không cố định, một gói phụ thuộc không khóa phiên bản hoặc một bí mật không thể truy xuất theo quy trình, kết quả dựng lại có thể khác lần trước.

Một quy trình IaC tốt hướng tới cả ba thuộc tính, nhưng không thể mặc định có chúng chỉ vì hạ tầng được mô tả bằng mã. Người viết phải kiểm soát đầu vào, phiên bản, phụ thuộc và các thao tác có tác dụng phụ.

## 8. Plan, apply và destroy

Nhiều công cụ IaC tách việc tính toán thay đổi khỏi việc thực hiện thay đổi.

- **Plan (kế hoạch)** cho biết công cụ dự kiến tạo, cập nhật, thay thế hoặc xóa tài nguyên nào để tiến gần trạng thái mong muốn.
- **Apply (áp dụng)** thực hiện những thay đổi đã được xác định và chấp thuận.
- **Destroy (hủy)** loại bỏ các tài nguyên thuộc phạm vi quản lý theo hành động được yêu cầu.

Plan là đầu vào quan trọng cho việc rà soát. Người đọc cần kiểm tra tài nguyên nào bị thay thế hoặc xóa, thuộc tính nào thay đổi, phạm vi ảnh hưởng ra sao và liệu có tài nguyên nhạy cảm hay dữ liệu quan trọng hay không. Một kế hoạch có thể hợp lệ về mặt cú pháp nhưng vẫn không phù hợp với mục tiêu vận hành.

Kế hoạch cũng phản ánh thông tin tại thời điểm được tính toán. Nếu hạ tầng thay đổi sau đó, kết quả áp dụng có thể khác kỳ vọng hoặc cần tính toán lại. Vì vậy, với thay đổi quan trọng, cần hạn chế khoảng thời gian giữa rà soát và áp dụng, đồng thời xác minh kế hoạch vẫn còn phù hợp.

Ví dụ, thay đổi kích thước một máy chủ có thể chỉ cần cập nhật tại chỗ trên một nền tảng nhưng lại yêu cầu thay thế tài nguyên trên nền tảng khác. Người rà soát cần đọc hành động cụ thể trong plan thay vì chỉ nhìn thấy một dòng cấu hình đã thay đổi.

## 9. Hạ tầng mutable và immutable

**Mutable infrastructure (hạ tầng có thể thay đổi tại chỗ)** cho phép cập nhật tài nguyên đang chạy, chẳng hạn sửa cấu hình máy chủ hoặc nâng cấp phần mềm trực tiếp trên máy đó. Cách này có thể phù hợp với hệ thống lâu đời hoặc những tài nguyên khó thay thế, nhưng theo thời gian các máy có thể khác nhau do lịch sử thay đổi riêng.

**Immutable infrastructure (hạ tầng bất biến)** ưu tiên tạo tài nguyên hoặc image mới khi cần thay đổi, kiểm tra chúng rồi chuyển lưu lượng hoặc vai trò sang phiên bản mới. Tài nguyên cũ được loại bỏ sau khi quá trình chuyển đổi an toàn. Cách tiếp cận này giúp giảm sự tích lũy thay đổi thủ công trên một máy, nhưng đòi hỏi quy trình triển khai, chuyển đổi và lưu giữ dữ liệu phù hợp.

Hai cách không loại trừ tuyệt đối nhau. Một hệ thống có thể dùng máy chủ ứng dụng bất biến nhưng vẫn cập nhật cấu hình của một số dịch vụ quản lý theo cách tại chỗ. Với dữ liệu bền vững, cần thiết kế lưu trữ và sao lưu riêng; không nên xóa một tài nguyên chứa dữ liệu chỉ vì muốn thay thế lớp máy chủ.

## 10. Mã IaC, state và dữ liệu bí mật

Mã IaC thường được lưu trong hệ thống quản lý phiên bản để nhóm có thể xem lịch sử, rà soát thay đổi và khôi phục phiên bản cấu hình. State phục vụ việc theo dõi tài nguyên của công cụ và có thể chứa định danh, thuộc tính hoặc dữ liệu nhạy cảm. Hai loại dữ liệu này có mục đích khác nhau.

| Dữ liệu | Vai trò | Cách quản lý thường dùng |
|---|---|---|
| Mã IaC | Mô tả cấu hình mong muốn | Quản lý phiên bản, review, kiểm tra tự động |
| Giá trị cấu hình | Cung cấp tham số cho từng môi trường | Quản lý theo môi trường, giới hạn quyền sửa |
| State | Theo dõi liên kết và thông tin tài nguyên được quản lý | Lưu trữ có kiểm soát truy cập, khóa đồng thời và sao lưu |
| Secret | Cung cấp thông tin xác thực hoặc dữ liệu bí mật | Secret manager hoặc cơ chế cấp phát bí mật an toàn |

Không nên đưa mật khẩu, token, khóa riêng hoặc thông tin xác thực vào mã nguồn. Việc đánh dấu một biến là nhạy cảm trong đầu ra của công cụ cũng không đồng nghĩa giá trị đó không được lưu trong state. Cần hiểu công cụ lưu dữ liệu ở đâu, ai có quyền đọc, dữ liệu được mã hóa và sao lưu ra sao.

Trong nhóm làm việc, state dùng chung cần có cơ chế tránh nhiều tiến trình ghi đồng thời. Nếu hai người cùng áp dụng thay đổi lên một state mà không có khóa hoặc điều phối, dữ liệu theo dõi có thể bị xung đột. Sao lưu state cũng quan trọng vì mất state có thể khiến công cụ mất khả năng liên kết mã với tài nguyên đang tồn tại.

## 11. Môi trường, biến đầu vào và tính nhất quán

Development, staging và production thường dùng chung cấu trúc hạ tầng nhưng có thông số khác nhau. Ví dụ, môi trường development có thể dùng ít máy chủ và tài nguyên nhỏ; production cần khả năng chịu tải, sao lưu và kiểm soát truy cập chặt chẽ hơn.

Có thể tái sử dụng một module cho nhiều môi trường bằng cách truyền các giá trị đầu vào khác nhau. Tuy nhiên, cần kiểm soát những khác biệt có chủ đích. Nếu mỗi môi trường có một bản mã sao chép và chỉnh sửa riêng, chúng có thể dần lệch nhau và khó nâng cấp đồng bộ.

Tính nhất quán không có nghĩa mọi môi trường phải giống hệt nhau. Nó có nghĩa cấu trúc và quy tắc nền tảng được chia sẻ, còn các khác biệt được khai báo rõ ràng, có lý do và có thể rà soát. Các giá trị như kích thước máy, số lượng bản sao, vùng triển khai và chính sách sao lưu nên được quản lý có chủ đích thay vì rải rác trong nhiều tệp.

## 12. Ví dụ tổng hợp: tạo môi trường cho một ứng dụng web

Giả sử nhóm cần tạo môi trường cho một ứng dụng web gồm mạng riêng, hai máy chủ ứng dụng, bộ cân bằng tải và cơ sở dữ liệu.

1. Nhóm mô tả **desired state**: những tài nguyên cần có, thuộc tính và chính sách truy cập.
2. Các resource được liên kết bằng **dependency**: subnet phải sẵn sàng trước máy chủ; nhóm máy chủ phải được xác định trước khi gắn vào bộ cân bằng tải.
3. Cấu hình được chia thành các **module** như mạng, ứng dụng và dữ liệu để tái sử dụng.
4. Công cụ đọc mã và **state**, quan sát hạ tầng rồi tạo **plan** cho những khác biệt cần xử lý.
5. Người vận hành rà soát plan, đặc biệt là hành động thay thế hoặc xóa tài nguyên và thay đổi quyền truy cập.
6. Sau khi được chấp thuận, nhóm **apply** kế hoạch và kiểm tra kết quả trên nền tảng.
7. State được cập nhật để liên kết các resource trong mã với tài nguyên thực tế.
8. Nếu có người sửa thủ công quy tắc mạng, hệ thống có thể xuất hiện **drift**. Nhóm xác định thay đổi đó có hợp lệ không, cập nhật mã nếu cần và đưa hạ tầng về trạng thái đã thống nhất.
9. Khi cần tạo môi trường mới, nhóm dùng lại module và đầu vào đã quản lý phiên bản để tăng **repeatability** và **reproducibility**.

Ví dụ này cho thấy IaC là một vòng đời quản lý hạ tầng. Việc viết cấu hình chỉ là một phần; người vận hành còn phải hiểu state, rà soát thay đổi, xử lý drift và bảo vệ dữ liệu quản lý.

## 13. Những câu hỏi nên tự kiểm tra trước khi học công cụ

Khi đọc một ví dụ IaC hoặc một kế hoạch thay đổi, hãy thử trả lời các câu hỏi sau:

- Tệp này mô tả trạng thái mong muốn hay chứa một chuỗi lệnh phải chạy theo thứ tự?
- Tài nguyên nào được quản lý? Tài nguyên nào do hệ thống hoặc nhóm khác sở hữu?
- State đang theo dõi điều gì, được lưu ở đâu và ai có quyền truy cập?
- Nếu tài nguyên bị sửa trực tiếp bên ngoài mã, công cụ sẽ phát hiện và xử lý ra sao?
- Plan có tạo mới, cập nhật tại chỗ, thay thế hay xóa tài nguyên nào?
- Các phụ thuộc giữa tài nguyên là gì? Có nguy cơ phụ thuộc vòng không?
- Cấu hình nào được tái sử dụng giữa các môi trường và khác biệt nào là có chủ đích?
- Giá trị nào là secret? Chúng có thể xuất hiện trong mã, log, đầu ra hoặc state không?
- Chạy lại quy trình có an toàn không? Đầu vào và phiên bản phụ thuộc đã được cố định đủ để tái tạo chưa?

Nếu có thể giải thích rõ những câu hỏi này, người học đã có nền tảng để tiếp cận cú pháp và quy trình của một công cụ IaC cụ thể. Khi chuyển sang công cụ, hãy tiếp tục ánh xạ thuật ngữ của công cụ về các khái niệm chung: cấu hình mong muốn, resource, dependency, state, plan, apply và drift. Điều đó giúp hiểu bản chất của thay đổi hạ tầng thay vì chỉ ghi nhớ câu lệnh.

