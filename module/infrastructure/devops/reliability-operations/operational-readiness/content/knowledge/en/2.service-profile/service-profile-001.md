# Xác định mục đích, người sử dụng và giá trị nghiệp vụ của dịch vụ

Trước khi quyết định một dịch vụ đã sẵn sàng chạy production hay chưa, nhóm phát triển, vận hành và chủ sở hữu nghiệp vụ cần hiểu cùng một điều: dịch vụ này tồn tại để làm gì, ai phụ thuộc vào nó và điều gì sẽ xảy ra nếu nó ngừng hoạt động. Nếu mỗi nhóm hiểu phạm vi dịch vụ theo một cách khác nhau, Operational Readiness Review (ORR) rất dễ tập trung vào những chi tiết kỹ thuật rời rạc mà bỏ sót hành trình nghiệp vụ thực sự cần được bảo vệ.

Hồ sơ dịch vụ (service profile) ghi lại bối cảnh đó bằng những thông tin có thể kiểm chứng. Hồ sơ giúp xác định đúng ranh giới cần đánh giá, người cần tham gia quyết định, tác động của sự cố và các kết quả mà chỉ số vận hành phải bảo vệ. Đây là điểm xuất phát để xây dựng SLI/SLO, đánh giá năng lực, thiết kế cảnh báo, chuẩn bị runbook và bàn giao trách nhiệm trực vận hành.

## 1. Hồ sơ dịch vụ trả lời những câu hỏi nào?

Trong phạm vi Operational Readiness, một dịch vụ là năng lực mà tổ chức cung cấp và duy trì cho một nhóm người dùng hoặc hệ thống tiêu thụ. Dịch vụ có thể được triển khai bởi một ứng dụng, một API, một nhóm microservice hoặc một nền tảng dùng chung. Ranh giới dịch vụ nên được xác định theo năng lực và cam kết mà người sử dụng nhận được, không chỉ theo số lượng repository hay deployment.

Một hồ sơ dịch vụ đủ dùng cần trả lời được sáu câu hỏi:

1. **Mục đích:** Dịch vụ giải quyết nhu cầu hoặc công việc nào?
2. **Người sử dụng:** Ai trực tiếp sử dụng, hệ thống nào gọi đến và nhóm nào chịu ảnh hưởng khi dịch vụ gặp lỗi?
3. **Giá trị:** Kết quả nghiệp vụ nào được tạo ra hoặc được bảo vệ nhờ dịch vụ?
4. **Ranh giới:** Trách nhiệm của dịch vụ bắt đầu và kết thúc ở đâu?
5. **Mức độ quan trọng:** Hành trình nào bị ảnh hưởng, vào thời điểm nào và với hậu quả gì?
6. **Trách nhiệm:** Ai sở hữu quyết định nghiệp vụ, ai chịu trách nhiệm kỹ thuật và ai tiếp nhận cảnh báo hoặc sự cố?

Hồ sơ dịch vụ không phải tài liệu giới thiệu sản phẩm hay bản mô tả toàn bộ kiến trúc. Nó cần đủ ngắn gọn để người tham gia ORR nhanh chóng hiểu bối cảnh, đồng thời đủ cụ thể để liên kết từng nhận định với bằng chứng như hợp đồng API, sơ đồ phụ thuộc, dashboard, số liệu nghiệp vụ, lịch trực và lịch sử sự cố.

## 2. Xác định mục đích từ nhu cầu nghiệp vụ

Mô tả dịch vụ thường bắt đầu bằng chức năng kỹ thuật, chẳng hạn “cung cấp REST API”, “đọc dữ liệu từ Kafka” hoặc “lưu thông tin vào PostgreSQL”. Những câu này cho biết dịch vụ được xây dựng như thế nào, nhưng chưa giải thích vì sao tổ chức cần vận hành nó.

Hãy lần lượt làm rõ ba lớp:

- **Nhu cầu:** Người dùng hoặc quy trình đang cần hoàn thành công việc gì?
- **Năng lực:** Dịch vụ cung cấp hành vi hoặc khả năng nào để hỗ trợ công việc đó?
- **Kết quả:** Khi dịch vụ hoạt động đúng, người dùng hoặc doanh nghiệp đạt được điều gì?

Có thể dùng cấu trúc sau để viết một câu mô tả mục đích:

> Đối với **[đối tượng sử dụng]** cần **[công việc hoặc nhu cầu]**, **[tên dịch vụ]** cung cấp **[năng lực chính]** để **[kết quả nghiệp vụ]**, trong phạm vi **[ranh giới trách nhiệm]**.

Ví dụ, thay vì viết “Order Processing API nhận request và ghi dữ liệu vào database”, có thể viết:

> Dịch vụ xử lý đơn hàng tiếp nhận yêu cầu đặt hàng đã được xác thực, tạo định danh đơn hàng và điều phối trạng thái ban đầu để khách hàng có thể hoàn tất việc đặt hàng, còn các hệ thống nội bộ có thể tiếp tục xử lý đơn một cách nhất quán.

Mô tả này chỉ ra người hưởng lợi, năng lực và kết quả. Chi tiết API, cơ sở dữ liệu và cơ chế điều phối vẫn cần có trong tài liệu kỹ thuật, nhưng không thay thế mục đích của dịch vụ.

### Phân định phạm vi

Mục đích chỉ có ý nghĩa khi người đọc biết dịch vụ chịu trách nhiệm đến đâu. Hãy ghi rõ:

- **Điểm bắt đầu:** Sự kiện hoặc điều kiện nào khiến dịch vụ nhận trách nhiệm xử lý?
- **Điểm kết thúc:** Kết quả nào được xem là hoàn thành trong phạm vi dịch vụ?
- **Năng lực thuộc phạm vi:** Những hành vi, dữ liệu hoặc cam kết mà nhóm sở hữu trực tiếp.
- **Ngoài phạm vi:** Những việc do dịch vụ, nhóm hoặc nhà cung cấp khác chịu trách nhiệm.
- **Điều kiện vận hành:** Kênh sử dụng, khu vực, khung giờ, mùa cao điểm hoặc giới hạn đã biết.

Ví dụ với dịch vụ xử lý đơn hàng, điểm bắt đầu có thể là lúc nhận yêu cầu đặt hàng đã qua bước kiểm tra giỏ hàng. Điểm kết thúc có thể là khi đơn hàng được ghi nhận với mã định danh ổn định và sự kiện trạng thái ban đầu được phát ra. Việc giao hàng vật lý thuộc hệ thống thực hiện đơn; việc xác thực giao dịch thẻ thuộc cổng thanh toán. Hai hệ thống đó là phụ thuộc hoặc đối tác trong luồng nghiệp vụ, không tự động trở thành trách nhiệm nội bộ của dịch vụ xử lý đơn.

Không nên mở rộng ranh giới chỉ vì một thành phần có mặt trong cùng sơ đồ kiến trúc. Ngược lại, cũng không nên thu hẹp ranh giới đến mức bỏ qua một bước mà người dùng xem là một phần của cùng hành trình. Hãy mô tả ranh giới từ góc nhìn hợp đồng dịch vụ và trách nhiệm vận hành, sau đó kiểm tra lại với chủ sở hữu các hệ thống liên quan.

## 3. Xác định đầy đủ người sử dụng và bên liên quan

“Người sử dụng” không chỉ là người đăng nhập vào giao diện. Một dịch vụ backend có thể không có giao diện trực tiếp nhưng vẫn phục vụ nhiều ứng dụng, quy trình tự động và nhóm vận hành. Nếu hồ sơ chỉ ghi “người dùng cuối”, nhóm ORR có thể bỏ sót các consumer quan trọng hoặc những người phải xử lý hậu quả khi dịch vụ lỗi.

Nên phân biệt các nhóm sau:

| Nhóm | Cách tương tác với dịch vụ | Điều họ cần |
|---|---|---|
| Người dùng cuối | Thực hiện hành trình qua web, mobile, thiết bị hoặc kênh hỗ trợ | Hoàn thành công việc, nhận phản hồi dễ hiểu và dữ liệu chính xác |
| Consumer kỹ thuật | Gọi API, nhận sự kiện, đọc dữ liệu hoặc tích hợp qua hợp đồng | Giao diện ổn định, schema tương thích, lỗi có thể xử lý và thay đổi có thông báo |
| Người vận hành | Theo dõi dashboard, nhận cảnh báo, chạy runbook và khôi phục dịch vụ | Tín hiệu đáng tin cậy, quyền truy cập phù hợp, hướng dẫn xử lý và đầu mối escalation |
| Chủ sở hữu nghiệp vụ | Quyết định ưu tiên, mức ảnh hưởng chấp nhận được và tiêu chí phục vụ | Kết quả nghiệp vụ, mức độ rủi ro và thông tin để quyết định khi có gián đoạn |
| Chủ sở hữu kỹ thuật | Phát triển, triển khai, bảo trì và quản lý phụ thuộc | Ranh giới trách nhiệm, khả năng quan sát, năng lực hệ thống và quy trình thay đổi |
| Nhóm hỗ trợ hoặc tuân thủ | Tiếp nhận phản ánh, xử lý dữ liệu hoặc kiểm tra nghĩa vụ liên quan | Thông tin sự cố, khả năng truy vết, quy trình hỗ trợ và bằng chứng cần thiết |

Với từng nhóm, hãy ghi ít nhất bốn thông tin: tên vai trò hoặc nhóm, cách họ sử dụng dịch vụ, hành trình họ phụ thuộc vào và hậu quả họ gặp khi dịch vụ suy giảm. Nếu có nhiều ứng dụng gọi cùng một API, hãy liệt kê consumer quan trọng thay vì gom tất cả thành “hệ thống nội bộ”.

Phân biệt người sử dụng với người sở hữu. Nhóm trực vận hành có thể là người sử dụng dashboard và runbook, nhưng không nhất thiết có quyền quyết định mức gián đoạn nghiệp vụ chấp nhận được. Tương tự, chủ sở hữu sản phẩm có thể chịu trách nhiệm về kết quả kinh doanh nhưng không trực tiếp xử lý lỗi hạ tầng. Hồ sơ cần nêu rõ các vai trò này để ORR mời đúng người và tránh tình trạng không ai nhận trách nhiệm khi xảy ra sự cố.

### Lập bản đồ người dùng theo hành trình

Một nhóm người dùng có thể phụ thuộc vào nhiều dịch vụ trong cùng một hành trình. Hãy mô tả luồng theo cách người dùng nhận biết được, ví dụ:

1. Khách hàng gửi yêu cầu đặt hàng từ ứng dụng.
2. Dịch vụ xử lý đơn hàng tiếp nhận và ghi nhận đơn.
3. Hệ thống thanh toán xác nhận kết quả giao dịch.
4. Hệ thống thực hiện đơn nhận thông tin để chuẩn bị giao hàng.
5. Khách hàng và nhân viên hỗ trợ tra cứu trạng thái.

Với mỗi bước, ghi dịch vụ chịu trách nhiệm, consumer hoặc hệ thống phụ thuộc, dữ liệu đầu vào/đầu ra và điều gì xảy ra nếu bước đó thất bại. Cách làm này giúp phát hiện các phụ thuộc gián tiếp, điểm nghẽn và khoảng trống sở hữu trước khi chuyển sang đánh giá kỹ thuật.

## 4. Diễn đạt giá trị nghiệp vụ bằng kết quả có thể quan sát

Giá trị nghiệp vụ là kết quả mà tổ chức nhận được khi dịch vụ đáp ứng nhu cầu của người sử dụng. Các cụm từ như “hiệu năng cao”, “độ sẵn sàng tốt” hay “hệ thống hiện đại” thường mô tả thuộc tính kỹ thuật, chưa đủ để giải thích giá trị. Hãy nối năng lực của dịch vụ với hành vi của người dùng và kết quả mà doanh nghiệp quan tâm.

Có ba nhóm giá trị thường gặp:

| Nhóm giá trị | Câu hỏi cần trả lời | Ví dụ kết quả |
|---|---|---|
| Tăng trưởng và doanh thu | Dịch vụ giúp khách hàng hoàn thành giao dịch hoặc sử dụng sản phẩm ra sao? | Tăng tỷ lệ hoàn tất đặt hàng, giảm giao dịch bị bỏ dở |
| Năng suất và chi phí | Dịch vụ giảm thao tác thủ công hoặc thời gian xử lý nào? | Giảm số yêu cầu hỗ trợ, giảm đối soát thủ công, rút ngắn thời gian xử lý |
| Rủi ro và niềm tin | Dịch vụ bảo vệ dữ liệu, tính chính xác hoặc nghĩa vụ nào? | Giảm đơn hàng trùng, duy trì khả năng truy vết, hạn chế sai lệch trạng thái |

Một cách thực tế là lập chuỗi liên kết:

**Năng lực dịch vụ → hành vi người dùng → kết quả nghiệp vụ → chỉ báo đo lường.**

Ví dụ:

| Năng lực | Hành vi được hỗ trợ | Kết quả nghiệp vụ | Chỉ báo có thể theo dõi |
|---|---|---|---|
| Ghi nhận đơn hàng với định danh duy nhất | Khách hàng gửi yêu cầu đặt hàng và nhận xác nhận | Đơn được tiếp nhận nhất quán, giảm nguy cơ xử lý trùng | Tỷ lệ yêu cầu đặt hàng được ghi nhận thành công; tỷ lệ đơn trùng |
| Cung cấp trạng thái đơn hàng mới nhất | Khách hàng và nhân viên hỗ trợ tra cứu tiến độ | Người dùng có thông tin rõ ràng, giảm nhu cầu hỏi hỗ trợ | Độ trễ cập nhật trạng thái; số liên hệ hỗ trợ liên quan đến tra cứu |
| Phát sự kiện đơn hàng cho hệ thống tiếp theo | Hệ thống thực hiện đơn nhận công việc mà không cần nhập lại | Quy trình xử lý tiếp tục tự động và ít thao tác thủ công | Tỷ lệ sự kiện được chuyển giao thành công; tuổi của sự kiện đang chờ |

Chỉ báo nghiệp vụ và chỉ số vận hành có liên hệ nhưng không đồng nhất. Tỷ lệ hoàn tất đặt hàng phản ánh kết quả của cả hành trình và có thể bị ảnh hưởng bởi giao diện, giá, tồn kho hoặc thanh toán. Tỷ lệ request thành công, độ trễ, tỷ lệ lỗi và tuổi hàng đợi giúp đánh giá hành vi của riêng dịch vụ. ORR cần xác định chỉ số nào phản ánh trải nghiệm người dùng, chỉ số nào giúp nhóm vận hành chẩn đoán nguyên nhân và mối liên hệ giữa chúng.

Từ hành trình quan trọng, nhóm có thể xác định các SLI phù hợp, chẳng hạn tỷ lệ yêu cầu hợp lệ được xử lý thành công, độ trễ phản hồi, độ mới của dữ liệu hoặc thời gian chuyển giao sự kiện. SLO là mục tiêu độ tin cậy được thống nhất dựa trên nhu cầu nghiệp vụ, rủi ro, dữ liệu thực tế và năng lực kỹ thuật. Không đặt ngưỡng SLO chỉ vì một con số phổ biến trong ngành; cần có chủ sở hữu nghiệp vụ và kỹ thuật cùng xác nhận mức dịch vụ cần bảo vệ.

Giá trị cũng có thể là giá trị bảo vệ. Một dịch vụ kiểm soát quyền truy cập có thể không trực tiếp tạo doanh thu, nhưng giúp ngăn truy cập trái phép và bảo vệ dữ liệu. Một dịch vụ đối soát có thể chạy theo lịch, nhưng nếu kết quả sai hoặc đến muộn thì các nhóm tài chính phải xử lý thủ công. Những dịch vụ như vậy vẫn có mức độ quan trọng cao dù số lượng người dùng trực tiếp thấp.

## 5. Gắn mục đích và giá trị với mức độ quan trọng của dịch vụ

Mức độ quan trọng nên được đánh giá từ hậu quả đối với người dùng và tổ chức khi dịch vụ không đáp ứng cam kết. Không thể kết luận một dịch vụ ít quan trọng chỉ vì nó là backend, ít có request hoặc chỉ chạy theo lịch. Một tác vụ định kỳ có thể quyết định khả năng đối soát, chốt sổ hoặc đồng bộ dữ liệu cho nhiều hệ thống.

Khi mô tả tác động, hãy xem xét:

- **Phạm vi ảnh hưởng:** Một người dùng, một nhóm khách hàng, một quy trình nội bộ hay nhiều dịch vụ phụ thuộc?
- **Mức độ ảnh hưởng:** Người dùng bị chậm, không thể hoàn thành công việc, nhận dữ liệu sai hay có nguy cơ mất dữ liệu?
- **Thời gian:** Ảnh hưởng xuất hiện ngay, tích lũy theo thời gian hay chỉ lộ ra khi chạy một quy trình cuối ngày?
- **Khả năng thay thế:** Có quy trình dự phòng, thao tác thủ công hoặc dịch vụ thay thế đã được kiểm chứng không?
- **Tính khôi phục:** Có thể phát lại sự kiện, đối soát hoặc khôi phục dữ liệu mà không gây giao dịch trùng không?
- **Yêu cầu đặc thù:** Có nghĩa vụ về dữ liệu, bảo mật, kiểm toán hoặc thời hạn nghiệp vụ cần được đáp ứng không?

Hãy mô tả tình huống suy giảm cụ thể. “Ảnh hưởng đến doanh thu” là nhận định quá rộng nếu không nêu hành trình nào bị chặn và cách xác nhận tác động. Một mô tả hữu ích hơn là: “Khi API ghi nhận đơn hàng không khả dụng trong giờ bán hàng, khách hàng không thể hoàn tất bước đặt hàng; các đơn đã gửi nhưng chưa nhận phản hồi cần được đối soát để tránh gửi lại và tạo đơn trùng.”

Thông tin về mức độ quan trọng giúp nhóm quyết định hành trình nào cần SLO, cảnh báo nào cần đánh thức người trực, mức dự phòng nào cần xem xét và sự cố nào phải escalation đến chủ sở hữu nghiệp vụ. Mức độ quan trọng không nên chỉ là nhãn High/Medium/Low; hãy lưu cả lý do, phạm vi và người xác nhận.

## 6. Thu thập bằng chứng để lập hồ sơ đáng tin cậy

Hồ sơ tốt phản ánh cách dịch vụ đang được sử dụng và vận hành. Không nên chỉ dựa vào trí nhớ của người viết hoặc mô tả ban đầu trong tài liệu thiết kế. Hãy đối chiếu nhiều nguồn:

| Nguồn bằng chứng | Có thể xác nhận điều gì? |
|---|---|
| Tài liệu sản phẩm, yêu cầu nghiệp vụ, quy trình nghiệp vụ | Nhu cầu, hành trình, kết quả mong đợi và thời điểm quan trọng |
| Hợp đồng API, schema sự kiện, danh sách consumer | Ai đang gọi dịch vụ, dữ liệu trao đổi và cam kết tương thích |
| Sơ đồ kiến trúc và danh mục phụ thuộc | Ranh giới kỹ thuật, upstream, downstream và điểm tích hợp |
| Dashboard, log, trace và số liệu sử dụng | Mẫu lưu lượng, lỗi thường gặp, độ trễ và hành vi thực tế |
| Ticket hỗ trợ và lịch sử sự cố | Tác động người dùng, cách phát hiện, thời gian khôi phục và vấn đề lặp lại |
| Trao đổi với chủ sở hữu nghiệp vụ và nhóm vận hành | Mức độ quan trọng, quy trình dự phòng, đầu mối quyết định và trách nhiệm trực |

Khi ghi nhận thông tin, phân biệt rõ **đã xác nhận**, **giả định** và **chưa biết**. Ví dụ, danh sách consumer lấy từ hợp đồng tích hợp có thể đã được xác nhận, nhưng một consumer cũ còn hoạt động hay không cần kiểm tra bằng telemetry hoặc với nhóm sở hữu. Đừng biến giả định thành sự thật chỉ để hoàn thành biểu mẫu.

Nếu bằng chứng mâu thuẫn, ghi lại nguồn, thời điểm và người cần xác nhận. Chẳng hạn, tài liệu sản phẩm nói dịch vụ chỉ phục vụ một ứng dụng, trong khi log cho thấy nhiều client đang gọi API. Đây là khoảng trống cần xử lý trước khi chốt phạm vi đánh giá, vì thay đổi hoặc gián đoạn API có thể ảnh hưởng đến những consumer chưa được tính đến.

## 7. Quy trình xây dựng hồ sơ dịch vụ

Có thể thực hiện theo sáu bước sau trong buổi làm việc giữa chủ sở hữu nghiệp vụ, chủ sở hữu kỹ thuật và đại diện vận hành.

### Bước 1: Chọn dịch vụ và xác định ranh giới ban đầu

Ghi tên dịch vụ, năng lực chính, điểm tiếp nhận yêu cầu và kết quả mà dịch vụ chịu trách nhiệm cung cấp. Liệt kê các thành phần triển khai chính và những phần được quản lý bởi nhóm khác. Nếu chưa thống nhất ranh giới, ghi lại câu hỏi cần giải quyết thay vì tự chọn một ranh giới thuận tiện cho nhóm phát triển.

### Bước 2: Mô tả hành trình nghiệp vụ

Chọn một hoặc vài hành trình quan trọng nhất mà dịch vụ hỗ trợ. Mô tả điều kiện bắt đầu, các bước liên quan, kết quả thành công và cách người dùng nhận biết lỗi. Hỏi rõ hành trình có giới hạn thời gian hoặc thời điểm cao điểm hay không.

### Bước 3: Lập danh sách người dùng và consumer

Kết hợp phỏng vấn các nhóm liên quan với hợp đồng tích hợp, log và số liệu truy cập. Ghi rõ người dùng trực tiếp, consumer kỹ thuật, nhóm hỗ trợ và người chịu trách nhiệm quyết định. Xác định đầu mối cho các consumer quan trọng để thông báo thay đổi hoặc điều phối sự cố.

### Bước 4: Nối năng lực với giá trị và tác động

Với mỗi năng lực chính, viết kết quả mà nó tạo ra, chỉ báo có thể quan sát và hậu quả nếu kết quả không đạt. Xác định các chế độ lỗi như không khả dụng, phản hồi chậm, dữ liệu cũ, dữ liệu sai hoặc xử lý trùng. Đánh dấu những tác động cần chủ sở hữu nghiệp vụ xác nhận.

### Bước 5: Xác nhận trách nhiệm và bằng chứng

Chỉ định rõ business owner, technical/service owner và nhóm vận hành hoặc trực chính. Gắn nguồn cho các thông tin quan trọng: tài liệu hành trình, hợp đồng, dashboard, lịch sử sự cố hoặc quyết định đã được phê duyệt. Ghi lại giả định và câu hỏi còn mở cùng người chịu trách nhiệm giải quyết.

### Bước 6: Dùng hồ sơ làm đầu vào cho ORR

Đối chiếu từng hành trình quan trọng với bằng chứng sẵn sàng: SLI/SLO, dashboard, cảnh báo, runbook, năng lực, bảo mật, sao lưu và quy trình ứng phó sự cố. Nếu hồ sơ chỉ ra một consumer quan trọng nhưng chưa có đầu mối hỗ trợ, đó là vấn đề cần được giải quyết trước khi bàn giao. Nếu chưa biết tác động của việc mất một phụ thuộc, cần bổ sung phân tích thay vì tự đánh giá rủi ro thấp.

## 8. Ví dụ: hồ sơ cho dịch vụ xử lý đơn hàng

Ví dụ dưới đây minh họa cách biến mô tả chức năng thành thông tin có thể dùng trong ORR. Tên nhóm, hệ thống và chỉ báo chỉ mang tính minh họa; một dự án thực tế phải thay bằng dữ liệu và chủ sở hữu đã được xác nhận.

| Trường hồ sơ | Nội dung minh họa |
|---|---|
| Tên dịch vụ | Order Processing API |
| Mục đích | Tiếp nhận yêu cầu đặt hàng hợp lệ, tạo mã đơn ổn định và khởi tạo vòng đời xử lý đơn |
| Người sử dụng trực tiếp | Khách hàng đặt hàng qua web hoặc mobile |
| Consumer kỹ thuật | Ứng dụng bán hàng, hệ thống thanh toán, hệ thống thực hiện đơn và dịch vụ thông báo |
| Chủ sở hữu nghiệp vụ | Nhóm phụ trách quy trình bán hàng hoặc thương mại điện tử |
| Chủ sở hữu kỹ thuật | Nhóm phát triển và chịu trách nhiệm dịch vụ xử lý đơn |
| Nhóm vận hành | Nhóm trực ứng dụng hoặc nền tảng theo mô hình hỗ trợ đã thống nhất |
| Giá trị chính | Giúp khách hàng hoàn tất đặt hàng và giúp các hệ thống tiếp theo xử lý cùng một đơn hàng nhất quán |
| Hành trình quan trọng | Gửi yêu cầu đặt hàng → nhận xác nhận → tra cứu được trạng thái ban đầu |
| Điểm bắt đầu và kết thúc | Bắt đầu khi nhận yêu cầu đặt hàng đã qua bước kiểm tra đầu vào; kết thúc khi đơn được ghi nhận và trạng thái ban đầu được công bố theo hợp đồng |
| Phụ thuộc chính | Dịch vụ định danh, kiểm tra giá và tồn kho, cổng thanh toán, cơ sở dữ liệu và hệ thống truyền sự kiện |
| Tác động khi lỗi | Khách hàng không thể đặt hàng hoặc không biết yêu cầu đã được ghi nhận; retry không an toàn có thể tạo đơn trùng; hệ thống thực hiện đơn thiếu dữ liệu |
| Bằng chứng cần có | Tỷ lệ ghi nhận đơn thành công, tỷ lệ đơn trùng, độ trễ phản hồi, tuổi sự kiện chờ xử lý, dashboard và quy trình đối soát |

Từ hồ sơ này, nhóm ORR có thể đặt câu hỏi cụ thể:

- Khi khách hàng gửi lại yêu cầu vì timeout, dịch vụ có bảo đảm tính idempotency để tránh tạo đơn trùng không?
- Nếu cơ sở dữ liệu hoặc hệ thống truyền sự kiện không khả dụng, đơn đã ghi nhận được khôi phục và phát lại như thế nào?
- Dashboard có phân biệt được lỗi ở dịch vụ xử lý đơn với lỗi từ cổng thanh toán hoặc hệ thống tồn kho không?
- Cảnh báo nào cần gọi người trực ngay vì hành trình đặt hàng đang bị chặn?
- Ai có quyền quyết định tiếp tục, tạm dừng hoặc giới hạn lưu lượng khi rủi ro ảnh hưởng đến giao dịch?
- Có quy trình đối soát các yêu cầu đã gửi nhưng client chưa nhận được phản hồi không?

Những câu hỏi này xuất phát từ mục đích, người sử dụng và giá trị đã ghi trong hồ sơ. Chúng giúp các phần tiếp theo của ORR tập trung vào rủi ro thực tế thay vì kiểm tra một danh sách cấu hình không gắn với hành trình nghiệp vụ.

## 9. Mẫu thông tin hồ sơ dịch vụ

Có thể dùng bảng sau làm khung trao đổi hoặc chuyển thành biểu mẫu trong hệ thống quản lý dịch vụ. Không phải mọi dịch vụ đều cần cùng một mức chi tiết; hãy giữ lại các trường giúp xác định trách nhiệm, tác động và bằng chứng vận hành.

| Trường | Nội dung cần ghi |
|---|---|
| Tên và mô tả ngắn | Tên được sử dụng thống nhất và một câu mô tả năng lực chính |
| Mục đích nghiệp vụ | Nhu cầu được giải quyết và kết quả người dùng nhận được |
| Phạm vi dịch vụ | Điểm bắt đầu, điểm kết thúc, năng lực thuộc phạm vi và phần ngoài phạm vi |
| Người dùng và consumer | Vai trò, ứng dụng hoặc hệ thống sử dụng dịch vụ; hành trình họ phụ thuộc |
| Chủ sở hữu | Business owner, technical/service owner, nhóm vận hành và đầu mối escalation |
| Hành trình quan trọng | Các bước, điều kiện thành công, thời điểm quan trọng và cách nhận biết thất bại |
| Giá trị và chỉ báo | Kết quả nghiệp vụ, chỉ báo đo lường và mối liên hệ với SLI/SLO |
| Mức độ quan trọng | Phạm vi, mức độ và thời gian ảnh hưởng; khả năng thay thế hoặc khôi phục |
| Phụ thuộc | Hệ thống upstream/downstream, nhà cung cấp và hợp đồng tích hợp |
| Bối cảnh vận hành | Mẫu lưu lượng, giờ cao điểm, cửa sổ xử lý, khu vực và điều kiện đặc thù |
| Bằng chứng | Liên kết đến tài liệu, dashboard, hợp đồng, lịch sử sự cố và quyết định đã xác nhận |
| Giả định và câu hỏi mở | Nội dung chưa được xác minh, người phụ trách và thời hạn xác nhận |

Ví dụ cấu trúc dữ liệu rút gọn:

~~~yaml
service:
  name: "Order Processing API"
  purpose: "Tiếp nhận và ghi nhận đơn hàng để khởi tạo vòng đời xử lý"
  scope:
    starts_when: "Nhận yêu cầu đặt hàng đã qua kiểm tra đầu vào"
    ends_when: "Đơn được ghi nhận và trạng thái ban đầu được công bố"
  owners:
    business: "[nhóm hoặc vai trò đã xác nhận]"
    technical: "[nhóm sở hữu dịch vụ đã xác nhận]"
    operations: "[nhóm trực và hỗ trợ đã xác nhận]"
  users:
    - "Khách hàng qua web/mobile"
  consumers:
    - "Ứng dụng bán hàng"
    - "Hệ thống thực hiện đơn"
  critical_journeys:
    - "Gửi yêu cầu đặt hàng và nhận xác nhận"
  business_outcomes:
    - outcome: "Đơn hàng được ghi nhận nhất quán"
      indicators:
        - "Tỷ lệ ghi nhận đơn thành công"
        - "Tỷ lệ đơn trùng"
  dependencies:
    - "Dịch vụ định danh"
    - "Cổng thanh toán"
    - "Cơ sở dữ liệu"
  open_questions:
    - "Xác nhận quy trình đối soát khi client timeout"
~~~

Đây là ví dụ về cách tổ chức thông tin, không phải schema bắt buộc cho mọi hệ thống. Những giá trị trong dấu ngoặc vuông cần được thay bằng tên nhóm hoặc vai trò thực tế. Không điền tên cá nhân, ngưỡng SLO hay cam kết hỗ trợ nếu chưa có xác nhận.

## 10. Tiêu chí hoàn thành hồ sơ trước khi ORR

Hồ sơ có thể được xem là đủ để đưa vào ORR khi nhóm có thể trả lời rõ ràng các câu hỏi sau:

- Có thể giải thích mục đích của dịch vụ trong một hoặc hai câu, gắn với nhu cầu và kết quả nghiệp vụ.
- Đã xác định điểm bắt đầu, điểm kết thúc và những trách nhiệm nằm ngoài ranh giới dịch vụ.
- Đã liệt kê người dùng trực tiếp, consumer kỹ thuật và các nhóm chịu ảnh hưởng khi có sự cố.
- Các hành trình quan trọng có chủ sở hữu và mô tả được hậu quả khi thất bại hoặc suy giảm.
- Giá trị nghiệp vụ được nối với chỉ báo có thể quan sát; các SLI/SLO cần thiết có cơ sở để thảo luận.
- Có business owner, technical/service owner và đầu mối vận hành hoặc escalation rõ ràng.
- Các phụ thuộc quan trọng và nguồn bằng chứng đã được ghi nhận.
- Giả định, điểm chưa biết và mâu thuẫn có người chịu trách nhiệm xác minh.

Nếu chưa đạt một tiêu chí, hãy ghi rõ khoảng trống, mức ảnh hưởng và người chịu trách nhiệm xử lý. Một hồ sơ trung thực về những điều chưa biết giúp người tham gia ORR đưa ra quyết định có căn cứ hơn một hồ sơ đầy đủ hình thức nhưng chứa các giả định chưa được xác nhận.

## 11. Những lỗi thường gặp khi lập hồ sơ

**Chỉ mô tả công nghệ.** Danh sách framework, database và cloud service hữu ích cho kiến trúc, nhưng không nói được ai phụ thuộc vào dịch vụ hoặc hậu quả khi dịch vụ lỗi. Bổ sung nhu cầu, hành trình và kết quả nghiệp vụ.

**Chỉ ghi người dùng cuối.** API nội bộ, job định kỳ và luồng sự kiện cũng có consumer. Đối chiếu hợp đồng tích hợp, telemetry và nhóm sở hữu để tìm các consumer thực tế.

**Đồng nhất giá trị với độ sẵn sàng.** Độ sẵn sàng là một thuộc tính vận hành. Giá trị có thể là hoàn tất giao dịch, dữ liệu chính xác, giảm công việc thủ công hoặc kiểm soát rủi ro. Nêu rõ kết quả cần bảo vệ rồi mới chọn chỉ số độ tin cậy phù hợp.

**Không phân biệt chủ sở hữu và người vận hành.** Người trực có thể phát hiện và xử lý sự cố nhưng không có thẩm quyền chấp nhận rủi ro nghiệp vụ. Hồ sơ phải chỉ rõ ai quyết định và ai thực thi.

**Bỏ qua tác động tích lũy.** Một job chạy mỗi đêm có thể không tạo lỗi tức thời nhưng làm dữ liệu chậm dần, khiến báo cáo hoặc đối soát không hoàn thành đúng hạn. Hãy xét cả thời điểm phát sinh và thời điểm hậu quả xuất hiện.

**Ghi phụ thuộc mà không ghi trách nhiệm.** Tên một hệ thống upstream chưa đủ. Cần biết nhóm sở hữu, hợp đồng liên quan, cách nhận biết lỗi và kênh phối hợp khi sự cố lan truyền.

**Đặt chỉ tiêu khi chưa có cơ sở.** Không sao chép một ngưỡng SLO chung cho mọi dịch vụ. Hãy dùng hành trình, mức ảnh hưởng, dữ liệu lịch sử và thỏa thuận của chủ sở hữu để xác định mục tiêu.

Khi mục đích, người sử dụng và giá trị nghiệp vụ đã được xác định bằng bằng chứng, nhóm có nền tảng chung để đánh giá mọi khía cạnh sẵn sàng vận hành. Mỗi SLI/SLO, cảnh báo, runbook, phương án năng lực và quyết định bàn giao khi đó đều có thể được giải thích bằng hành trình cần bảo vệ, người chịu ảnh hưởng và kết quả mà dịch vụ cam kết mang lại.
