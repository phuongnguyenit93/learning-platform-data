# Phân biệt kinh doanh mới, phục vụ hợp đồng và giải quyết quyền lợi

> Trong phân tích nghiệp vụ bảo hiểm, cùng một khách hàng có thể đang nộp hồ sơ mua mới, yêu cầu thay đổi hợp đồng và gửi hồ sơ quyền lợi ở ba luồng xử lý khác nhau. Phân biệt các luồng bằng quyết định nghiệp vụ, đối tượng được thay đổi và thời điểm có hiệu lực giúp tránh sửa nhầm hợp đồng, áp dụng sai điều khoản hoặc chi trả trùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại một yêu cầu vào kinh doanh mới, phục vụ hợp đồng hoặc giải quyết quyền lợi dựa trên mục đích và đầu ra cần có.
- Chỉ ra dữ liệu và trách nhiệm bàn giao giữa ba luồng, thay vì coi mọi yêu cầu của khách hàng là một hồ sơ chung.
- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người thực tế nhận tiền theo từng quyền lợi.
- Giải thích vì sao ngày xảy ra sự kiện, ngày thay đổi hợp đồng có hiệu lực và ngày tiếp nhận hồ sơ không được dùng thay thế nhau.
- Phát hiện các sai lệch liên quan đến hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ cùng sử dụng một hạn mức.

Bài học xây dựng một mô hình phân tích nghiệp vụ để khảo sát và thiết kế hệ thống. Tên trạng thái, cách phân công và công thức trong ví dụ là giả định học tập, không phải quy trình bắt buộc cho mọi doanh nghiệp hay kết luận pháp lý cho một sản phẩm thực tế.

## 1. Ba luồng trả lời ba câu hỏi khác nhau

Một cách phân ranh giới hữu ích là bắt đầu từ **quyết định mà doanh nghiệp cần đưa ra**, không bắt đầu từ tên phòng ban hay màn hình tiếp nhận.

| Luồng | Câu hỏi trung tâm | Đối tượng chính | Ví dụ đầu vào | Đầu ra cần phân biệt |
|---|---|---|---|---|
| Kinh doanh mới | Có nhận bảo hiểm cho rủi ro này không, theo điều kiện nào? | Nhu cầu, đề nghị bảo hiểm, đánh giá rủi ro, đề xuất điều kiện | Hồ sơ mua mới, thông tin đối tượng bảo hiểm, lựa chọn sản phẩm | Quyết định nhận/từ chối/đề nghị điều kiện khác; hồ sơ phát hành nếu đủ điều kiện |
| Phục vụ hợp đồng | Quyền, nghĩa vụ hoặc thông tin của hợp đồng đang được duy trì và thay đổi thế nào? | Hợp đồng, quyền lợi, phiên bản điều khoản, lịch phí, quan hệ các bên | Đổi địa chỉ, thay đổi người thụ hưởng, đề nghị tăng quyền lợi, yêu cầu tái tục | Kết quả xử lý dịch vụ; phiên bản hoặc chứng từ thay đổi khi áp dụng; lịch sử hiệu lực |
| Giải quyết quyền lợi | Sự kiện được yêu cầu có thuộc trách nhiệm bảo hiểm không, chi trả cho ai và bao nhiêu? | Sự kiện, hồ sơ quyền lợi, chứng từ, quyết định, thanh toán | Thông báo tai nạn, hồ sơ điều trị, yêu cầu bồi thường tài sản | Quyết định chấp nhận toàn phần, chấp nhận một phần hoặc từ chối có căn cứ; kết quả thanh toán riêng |

Ba dòng này là mô hình phân tích dùng trong bài. Trong thực tế, một đơn vị có thể phụ trách nhiều luồng; một luồng cũng có thể được chia cho nhiều đơn vị. Việc hồ sơ cùng đi qua tổng đài không làm chúng trở thành cùng một nghiệp vụ.

### 1.1. Kinh doanh mới: hình thành cam kết bảo hiểm

Các mốc cần khảo sát có thể gồm tiếp nhận nhu cầu, thu thập thông tin, chào điều kiện, thẩm định rủi ro, chấp nhận đề nghị, phát hành và xác lập hiệu lực theo sản phẩm. Không nên gộp tất cả thành trạng thái “đã bán”.

Ví dụ, một hồ sơ có thể đã được chấp nhận thẩm định nhưng còn thiếu bước xác nhận điều kiện. Hoặc chứng từ đã phát hành nhưng thời điểm bảo hiểm bắt đầu là ngày trong tương lai. BA cần hỏi rõ ý nghĩa của từng mốc và bằng chứng xác lập, không suy ra hiệu lực chỉ từ việc có mã hợp đồng.

Cần phân biệt tài liệu giới thiệu, minh họa và điều khoản cam kết. Hướng dẫn mua bảo hiểm của NAIC khuyến nghị đọc kỹ hợp đồng và làm rõ điều chưa hiểu; đây là nguồn tham khảo cho việc tách tài liệu bán hàng khỏi căn cứ hợp đồng, không phải quy định riêng của Việt Nam. [NAIC: hướng dẫn quá trình mua bảo hiểm nhân thọ](https://content.naic.org/article/consumer-insight-want-purchase-life-insurance-here-are-tips-help-you-through-process).

### 1.2. Phục vụ hợp đồng: duy trì một quan hệ đã hình thành

Phục vụ hợp đồng có thể bao gồm cung cấp thông tin, quản lý thu phí định kỳ, xử lý thay đổi, cấp lại chứng từ, tái tục hoặc xử lý chấm dứt theo điều kiện sản phẩm. Không phải yêu cầu nào cũng làm thay đổi phạm vi bảo hiểm.

Ví dụ:

- Sửa số điện thoại liên hệ thường liên quan đến thông tin và xác minh người yêu cầu.
- Đề nghị đổi người thụ hưởng cần kiểm tra thẩm quyền, điều kiện và thời điểm thay đổi có hiệu lực.
- Đề nghị tăng số tiền bảo hiểm có thể cần đánh giá rủi ro và quyết định chấp thuận trước khi lập phiên bản mới.

Việc cần thẩm định lại không tự động biến một thay đổi hợp đồng thành một hợp đồng mua mới. Cần khảo sát sản phẩm quy định đó là phụ lục, quyền lợi bổ sung, tái tục hay một giao kết khác.

IAIS tách phục vụ hợp đồng và giải quyết quyền lợi thành các nội dung riêng trong ICP 19. Mục 19.9 đề cập việc phục vụ tới khi hoàn thành nghĩa vụ và cung cấp thông tin thay đổi hợp đồng; mục 19.10 nhấn mạnh giải quyết quyền lợi kịp thời, công bằng, minh bạch. Có thể dùng sự phân biệt này để kiểm tra độ rõ của bản đồ nghiệp vụ. [IAIS: ICP 19, mục 19.9 và 19.10](https://www.iais.org/icp-online-tool/).

### 1.3. Giải quyết quyền lợi: thực hiện một cam kết theo sự kiện

Tiếp nhận hồ sơ chưa đồng nghĩa với xác nhận trách nhiệm bảo hiểm. Đồng ý trách nhiệm cũng chưa đồng nghĩa với tiền đã chuyển thành công.

Một mô hình trạng thái minh họa:

- Hồ sơ: tiếp nhận → kiểm tra chứng từ → đang đánh giá → đã có quyết định.
- Quyết định: chấp nhận một phần, chấp nhận toàn phần hoặc từ chối có lý do.
- Thanh toán: chưa lập lệnh, đang xử lý, thành công hoặc thất bại cần xử lý tiếp.

Ba nhóm trạng thái có quan hệ nhưng không thay thế nhau. Nếu thanh toán thất bại do tài khoản không hợp lệ, không nên đổi quyết định quyền lợi thành “từ chối bảo hiểm”.

Với mỗi hồ sơ, BA cần truy được chuỗi căn cứ: sự kiện nào, người hoặc tài sản nào, hợp đồng và phiên bản nào, quyền lợi nào, chứng từ nào, điều kiện tính nào, ai phê duyệt và ai được nhận tiền.

## 2. Dấu hiệu phân loại một yêu cầu

Dùng bốn câu hỏi sau khi phân tích một yêu cầu đầu vào:

1. **Khách hàng muốn đạt kết quả gì?** Mua bảo vệ mới, thay đổi quan hệ đang có hay yêu cầu thực hiện quyền lợi do sự kiện đã xảy ra?
2. **Đối tượng nào sẽ được tạo hoặc thay đổi?** Hồ sơ đề nghị, hợp đồng/phiên bản hay hồ sơ quyền lợi/quyết định?
3. **Điều kiện nào quyết định kết quả?** Khẩu vị nhận rủi ro, quyền thay đổi hợp đồng hay trách nhiệm đối với sự kiện?
4. **Bằng chứng hoàn tất là gì?** Quyết định nhận bảo hiểm, kết quả dịch vụ hay quyết định quyền lợi và kết quả thanh toán?

| Yêu cầu từ khách hàng | Phân loại ban đầu | Cần làm rõ trước khi xử lý |
|---|---|---|
| “Tôi muốn mua bảo hiểm cho chiếc xe vừa nhận” | Kinh doanh mới | Đối tượng, sản phẩm, thời điểm dự kiến bắt đầu bảo hiểm |
| “Tôi chuyển nhà, xin cập nhật địa chỉ” | Phục vụ hợp đồng | Người yêu cầu có quyền thay đổi không; dữ liệu nào được cập nhật? |
| “Tôi muốn tăng quyền lợi từ tháng tới” | Phục vụ hợp đồng, có thể phối hợp thẩm định | Sản phẩm cho phép thay đổi thế nào; điều kiện và ngày hiệu lực mới? |
| “Tai nạn tuần trước, tôi gửi hóa đơn điều trị” | Giải quyết quyền lợi | Ngày sự kiện, hợp đồng liên quan, phạm vi và bộ chứng từ |
| “Tôi gửi thêm kết quả khám cho hồ sơ đã nộp” | Bổ sung hồ sơ quyền lợi đang có, nếu xác định đúng liên kết | Mã hồ sơ, sự kiện, chứng từ bổ sung có trùng không? |
| “Tôi vừa muốn đổi tài khoản, vừa muốn nhận tiền hồ sơ đã duyệt” | Yêu cầu kết hợp hai luồng | Thay đổi tài khoản hợp đồng hay chỉ định nhận tiền cho hồ sơ cụ thể; ai có quyền? |

Với yêu cầu kết hợp, có thể giữ một mã tương tác khách hàng để tiện theo dõi, nhưng cần tách các công việc nghiệp vụ và quyền xử lý. Một công việc hoàn tất không kéo theo các công việc còn lại tự hoàn tất.

```mermaid
flowchart TD
    A["Tiếp nhận tương tác"] --> B{"Mục đích nghiệp vụ"}
    B --> C["Tạo cam kết bảo hiểm mới"]
    B --> D["Duy trì hoặc thay đổi hợp đồng"]
    B --> E["Yêu cầu quyền lợi do sự kiện"]
    C --> F["Quyết định nhận bảo hiểm và phát hành"]
    D --> G["Kết quả dịch vụ và phiên bản hiệu lực"]
    E --> H["Đánh giá trách nhiệm và số tiền"]
    F --> I["Hợp đồng và lịch sử dùng chung"]
    G --> I
    I --> H
    H --> J["Quyết định quyền lợi"]
    J --> K["Theo dõi thanh toán"]
```

Sơ đồ chỉ biểu diễn ranh giới phân tích và dữ liệu bàn giao. Nhánh quyền lợi không được tự sửa quá khứ hợp đồng để làm cho sự kiện trở nên thuộc phạm vi bảo hiểm.

## 3. Cùng khách hàng nhưng khác vai trò

Không thiết kế một trường `customer` duy nhất rồi sử dụng nó cho mọi thẩm quyền và mọi khoản chi.

| Vai trò | Câu hỏi nghiệp vụ cần trả lời | Sai lầm cần tránh |
|---|---|---|
| Bên mua bảo hiểm | Ai giao kết, có quyền yêu cầu thay đổi nào và thực hiện nghĩa vụ phí theo thỏa thuận? | Cho rằng người nộp tiền bất kỳ đều được thay đổi hợp đồng |
| Người được bảo hiểm | Ai hoặc đối tượng nào là căn cứ đánh giá rủi ro, bảo vệ và sự kiện? | Cho rằng bên mua luôn là người được bảo hiểm |
| Người thụ hưởng | Ai được chỉ định hoặc xác định để hưởng quyền lợi tương ứng? | Dùng người thụ hưởng của quyền lợi này cho mọi quyền lợi khác |
| Người yêu cầu giải quyết quyền lợi | Ai nộp hồ sơ và có tư cách đại diện nào? | Đồng nhất người nộp hồ sơ với người có quyền nhận tiền |
| Người nhận tiền | Ai nhận khoản thanh toán cụ thể theo quyết định, hợp đồng và hồ sơ xác minh? | Chuyển tiền chỉ vì tài khoản được điền trong biểu mẫu |

Một người có thể giữ nhiều vai trò, nhưng quan hệ vai trò vẫn cần được lưu và kiểm chứng riêng. NAIC mô tả người thụ hưởng bảo hiểm nhân thọ là người hoặc tổ chức nhận khoản chi trả của hợp đồng; mô tả này có thể dùng để minh họa vai trò, không nên mở rộng thành quy tắc cho mọi quyền lợi y tế hay tài sản. [NAIC: người thụ hưởng bảo hiểm nhân thọ](https://content.naic.org/article/consumer-insight-what-know-about-life-insurance-beneficiaries).

Khi thiết kế dữ liệu, nên làm rõ ít nhất: mã bên liên quan, loại vai trò, hợp đồng hoặc quyền lợi áp dụng, thời gian hiệu lực, căn cứ xác lập và bằng chứng thẩm quyền. Không cần yêu cầu tất cả hồ sơ thu thập cùng một bộ thông tin nếu sản phẩm không cần đến nó.

## 4. Bàn giao bằng dữ liệu và thời gian hiệu lực

### 4.1. Kinh doanh mới bàn giao gì?

Một bộ bàn giao minh họa gồm:

- Mã hợp đồng, sản phẩm và người/đối tượng được bảo hiểm.
- Điều khoản, quyền lợi và điều kiện riêng được chấp thuận.
- Các mốc phát hành, bắt đầu và kết thúc hiệu lực theo từng phạm vi.
- Nghĩa vụ phí và dữ liệu xác nhận cần thiết để vận hành hợp đồng.
- Quan hệ bên mua, người được bảo hiểm, người thụ hưởng tương ứng.

Chỉ bàn giao ảnh chụp tài liệu hoặc một trạng thái “thành công” thường không đủ để hai luồng sau vận hành. Ngược lại, dữ liệu có cấu trúc vẫn cần liên kết tới chứng từ làm căn cứ, không được thay thế tùy tiện nội dung hợp đồng.

### 4.2. Phục vụ hợp đồng bàn giao gì cho giải quyết quyền lợi?

Không chỉ là “bản mới nhất”. Cần truy được phiên bản có hiệu lực tại thời điểm sự kiện liên quan, theo quy tắc thời gian của sản phẩm.

Phải tách:

- **Ngày yêu cầu:** khách hàng gửi đề nghị thay đổi.
- **Ngày phê duyệt:** người có thẩm quyền chấp thuận.
- **Ngày có hiệu lực:** thay đổi bắt đầu tác động tới quyền và nghĩa vụ.
- **Ngày ghi nhận:** hệ thống thực tế lưu được thay đổi.
- **Ngày xảy ra sự kiện:** mốc dùng trong bài để xác định phiên bản bảo hiểm.
- **Ngày tiếp nhận hồ sơ quyền lợi:** mốc xử lý hồ sơ, không thay thế ngày sự kiện.

Ví dụ: tăng hạn mức có hiệu lực từ 01/07 nhưng tai nạn xảy ra 20/06 và hồ sơ nộp 08/07. Trong giả định hợp đồng bảo vệ theo ngày tai nạn của bài, tra phiên bản trước 01/07. Không lấy phiên bản mới chỉ vì ngày nộp hồ sơ nằm sau ngày thay đổi.

Các sản phẩm có điều kiện thời gian khác phải được mô hình hóa riêng. Khi dữ liệu chưa xác định được ngày sự kiện, không tự dùng ngày tiếp nhận làm mặc định để kết luận trách nhiệm.

### 4.3. Giải quyết quyền lợi phản hồi gì?

Luồng này có thể cung cấp kết quả sử dụng hạn mức, tình trạng quyết định, lịch sử thanh toán và những vấn đề dữ liệu cần xác minh. Cần phân biệt cập nhật số đã sử dụng với thay đổi điều khoản.

Nếu phát hiện hợp đồng có dữ liệu sai, hồ sơ quyền lợi phải tạo yêu cầu xác minh liên quan. Không sửa trực tiếp bản hợp đồng đang dùng để đánh giá rồi xóa dấu vết sai lệch ban đầu.

## 5. Các trường hợp dễ làm sai ranh giới

### 5.1. Hồ sơ bổ sung không mặc nhiên là hồ sơ mới

Tài liệu đến sau có thể là chứng từ bổ sung cho một sự kiện cũ, một khoản chi bổ sung cần đánh giá lại hoặc dữ liệu thuộc sự kiện khác. Cần phân loại sau khi xác minh mã hồ sơ, người được bảo hiểm, sự kiện và nội dung chứng từ.

Khi bổ sung vào hồ sơ đang có, lưu phiên bản tài liệu và lịch sử yêu cầu bổ sung. Không xóa mốc tiếp nhận ban đầu. Nếu quy trình cho phép tính lại thời gian xử lý sau khi đủ chứng từ, phải biểu diễn cả mốc đầu và mốc đủ chứng từ cùng quy tắc tính, không ghi đè để che tuổi hồ sơ.

### 5.2. Yêu cầu trùng phải được kiểm tra trước tác động tài chính

Cùng một tài liệu được gửi qua ứng dụng và email có thể tạo hai lần tiếp nhận nhưng không tạo hai quyền hưởng. Dấu hiệu đối chiếu có thể gồm số hợp đồng, người được bảo hiểm, sự kiện, quyền lợi và định danh chứng từ.

Chỉ trùng ngày hoặc trùng số tiền chưa đủ để tự động gộp hai sự kiện độc lập. Đầu ra kiểm tra nên phân biệt “trùng đã xác nhận”, “nghi trùng cần xác minh” và “khác sự kiện”. Mỗi quyết định giữ hoặc liên kết hồ sơ cần có lý do.

### 5.3. Nhiều hồ sơ dùng chung một hạn mức

Phải xác định phạm vi của hạn mức: theo người, quyền lợi, sự kiện, kỳ hợp đồng hay nhóm được bảo hiểm. Hai hồ sơ có thể khác mã nhưng cùng làm giảm một quỹ hạn mức.

Tách rõ:

- Số đã chi hoặc đã ghi nhận sử dụng theo quy tắc sản phẩm.
- Số đang phân bổ cho quyết định chưa thanh toán nếu quy trình có cơ chế này.
- Số còn có thể phân bổ cho hồ sơ đang xem xét.

“Phân bổ hạn mức” trong bài là kiểm soát vận hành minh họa, không đồng nghĩa với dự phòng kế toán và không tự sinh thêm căn cứ từ chối quyền lợi. Nếu dùng cơ chế này, BA cần làm rõ khi nào giữ, giải phóng hoặc chuyển từ phân bổ sang đã chi, đồng thời bảo đảm không tính một khoản hai lần.

### 5.4. Tái tục, thay thế và khôi phục không có một nhãn chung

Một doanh nghiệp có thể xếp tái tục vào phục vụ hợp đồng nhưng vẫn cần bước đánh giá rủi ro. Một sản phẩm khác có thể sinh kỳ bảo hiểm hoặc giao kết mới. Vì vậy cần ghi cả loại nghiệp vụ và kết quả đối với mã hợp đồng, kỳ, phiên bản và quyền lợi chưa giải quyết; không suy luận chỉ từ tên nút “Gia hạn”.

## 6. Ví dụ hoàn chỉnh: tăng hạn mức khi một hồ sơ quyền lợi đang chờ xử lý

### 6.1. Dữ kiện và quy tắc giả định

Toàn bộ tên người, mã, số tiền và quy tắc dưới đây là dữ liệu học tập của sản phẩm tai nạn giả định, đơn vị triệu đồng. Không dùng chúng làm công thức cho hợp đồng thực tế.

- Hợp đồng `TN-018` bảo hiểm tai nạn cho Bình; An là bên mua. Chi là người thụ hưởng **quyền lợi tử vong**, không phải người mặc nhiên nhận hoàn trả chi phí điều trị.
- Quyền lợi đang xét là hoàn trả chi phí điều trị tai nạn hợp lệ cho Bình; trước thanh toán vẫn phải xác minh tư cách và thông tin nhận tiền.
- Phiên bản `V1` có hiệu lực từ 01/01 đến hết 30/06, hạn mức điều trị cộng dồn trong năm là 20.
- Thay đổi tăng hạn mức lên 30 tạo `V2`, hiệu lực từ 01/07. Quy tắc giả định quy định không hồi tố cho tai nạn trước ngày đó; phần tăng không tạo một hạn mức độc lập cho sự kiện cũ.
- Với sự kiện thuộc `V1`: khấu trừ 1 cho mỗi sự kiện, trần một sự kiện 15, không có đồng chi trả. Trước khi xử lý hồ sơ mới, đã sử dụng 8 và đang phân bổ hợp lệ 4 cho hai hồ sơ khác cùng hạn mức. Hai khoản này không chồng lặp.
- Bình bị tai nạn ngày 20/06. Hồ sơ `CL-018` được tiếp nhận 08/07, chi phí được xác nhận hợp lệ là 10. Giả định các điều kiện bảo hiểm khác đều đã được đáp ứng.
- Ứng dụng và email cùng gửi lại đúng bộ chứng từ của `CL-018`. Sau đó có một hóa đơn hợp lệ bổ sung 2 thuộc cùng sự kiện, không trùng hóa đơn cũ.
- Cơ chế phân bổ trong tình huống dành số tiền cho các quyết định đã duyệt chưa thanh toán. Trước khi duyệt `CL-018`, phải kiểm tra lại số dư và ghi nhận phân bổ trong cùng bước kiểm soát, tránh hai hồ sơ cùng lấy một số dư.

### 6.2. Tách công việc theo luồng

| Công việc | Luồng và đầu ra đúng | Điều không được làm |
|---|---|---|
| Đề nghị mua ban đầu của An | Kinh doanh mới; tạo và bàn giao hợp đồng với vai trò, quyền lợi, hiệu lực đã xác lập | Coi hồ sơ tư vấn là bằng chứng đủ để phát sinh mọi quyền lợi |
| Đề nghị tăng hạn mức | Phục vụ hợp đồng; xử lý chấp thuận và tạo `V2` từ 01/07 | Ghi đè `V1` hoặc tự đặt ngày tăng về trước tai nạn |
| Hồ sơ tai nạn `CL-018` | Giải quyết quyền lợi; đánh giá trên `V1` theo ngày 20/06 | Dùng hạn mức 30 của `V2` vì hồ sơ được nộp trong tháng 7 |
| Bộ hồ sơ gửi lại qua email | Đối chiếu và liên kết lần tiếp nhận trùng vào `CL-018` | Tạo thêm một quyết định và một lệnh trả tiền giống hệt |
| Hóa đơn bổ sung 2 | Xác minh rồi bổ sung chi phí cùng sự kiện; đánh giá lại nếu cần | Áp dụng thêm một hạn mức hoặc khấu trừ như một tai nạn mới |

### 6.3. Xác định số tiền và kiểm soát hạn mức

Theo các giả định đã cho, trước khi phân bổ cho `CL-018`:

```text
Hạn mức V1 còn phân bổ được = max(0, 20 - 8 - 4) = 8
Chi phí sau khấu trừ        = max(0, 10 - 1)     = 9
Số được duyệt lần đầu       = min(9, 15, 8)      = 8
```

Căn cứ làm giảm từ 9 xuống 8 là hạn mức còn lại của `V1`, không phải vì hồ sơ nộp muộn hay vì bên mua không phải người được bảo hiểm. Trước khi duyệt, nếu một hồ sơ khác đã sử dụng thêm hạn mức thì phải kiểm tra lại; bài đang giả định số dư 8 không đổi tại thời điểm ghi nhận.

Sau khi duyệt, phân bổ 8 cho `CL-018`. Khi thanh toán 8 thành công, chuyển khoản này từ “đang phân bổ” sang “đã sử dụng”, không cộng thêm 8 mà vẫn giữ nguyên phân bổ 8. Nếu lệnh chuyển tiền thất bại, tiếp tục xử lý thanh toán và trạng thái phân bổ theo quy tắc đã thống nhất; không tự tạo lại quyền lợi.

Với hóa đơn bổ sung 2:

```text
Tổng chi phí hợp lệ cùng sự kiện  = 10 + 2 = 12
Chi phí sau một lần khấu trừ      = 12 - 1 = 11
Tổng quyền lợi CL-018 được duyệt  = min(11, 15, 8) = 8
Số chi trả bổ sung                = max(0, 8 - 8) = 0
```

Ở phép đánh giá lại, 8 là khả năng phân bổ trước `CL-018`, trong giả định hai hồ sơ khác không đổi và tổng 8 của `CL-018` đã được chi. Không lấy số dư sau khi chi cho chính `CL-018` rồi dùng nó để kết luận tổng quyền lợi của hồ sơ bằng 0. Dữ liệu cần phân biệt **tổng quyền lợi hợp lệ của hồ sơ** với **số còn phải trả thêm**.

### 6.4. Các điểm phân tích rút ra

1. **Ranh giới cam kết:** luồng dịch vụ tạo thay đổi cho tương lai; luồng quyền lợi đọc lịch sử phù hợp với sự kiện, không tạo lại cam kết.
2. **Ranh giới hồ sơ:** hai lần gửi chứng từ không phải hai sự kiện, còn hóa đơn bổ sung cần được kiểm chứng và gắn vào đúng sự kiện trước khi tính lại.
3. **Ranh giới nguồn tiền:** nhiều hồ sơ khác mã vẫn có thể cạnh tranh cùng hạn mức. Phê duyệt cần nhìn tổng mức sử dụng và phân bổ, không chỉ tính riêng từng hồ sơ.
4. **Ranh giới vai trò:** Chi được nêu ở quyền lợi tử vong không làm Chi trở thành người nhận tiền điều trị trong tình huống này.
5. **Ranh giới quyết định và thanh toán:** số được duyệt, số đã trả và số còn phải trả là ba đại lượng khác nhau.

Trường hợp biên: nếu sau xác minh, một hóa đơn bổ sung thuộc tai nạn khác thì không gắn nó vào `CL-018` chỉ vì cùng Bình và cùng tháng điều trị. Cần mở hoặc liên kết hồ sơ đúng sự kiện, kiểm tra lại khấu trừ và hạn mức áp dụng; không tự suy ra quyền chi trả mới từ giá trị hóa đơn.

### 6.5. Sản phẩm bàn giao: bảng tiêu chí nghiệm thu theo ba luồng

Bảng dưới đây là đầu ra đặc tả hoàn chỉnh cho nhánh giả định `TN-018`/`CL-018`. Mỗi dòng phải kiểm tra được bằng dữ liệu lịch sử, quyết định hoặc kết quả xử lý, thay vì chỉ thấy thông báo “thành công” trên màn hình. Đơn vị tiền vẫn là triệu đồng; các hồ sơ khác và quy tắc phân bổ giữ nguyên như mục 6.1.

| Mã | Cho trước | Khi | Thì: đầu ra và bằng chứng đạt |
|---|---|---|---|
| AC-01 | Đề nghị mua ban đầu được chấp thuận và đủ điều kiện phát hành, hiệu lực theo sản phẩm | Kinh doanh mới bàn giao `TN-018` | Truy được `V1`, hiệu lực từ 01/01, hạn mức 20, vai trò An/Bình/Chi gắn đúng quyền lợi và chứng từ làm căn cứ; không chỉ bàn giao mã hợp đồng |
| AC-02 | Đề nghị tăng hạn mức được chấp thuận từ 01/07, không hồi tố | Phục vụ hợp đồng lập `V2` | `V1` vẫn truy được cho sự kiện 20/06; `V2` ghi hạn mức 30 và hiệu lực 01/07, kèm lịch sử quyết định thay đổi |
| AC-03 | `CL-018` có sự kiện 20/06, chi phí hợp lệ 10 và khả năng phân bổ 8 trước hồ sơ này | Giải quyết quyền lợi đánh giá và phê duyệt | Quyết định dẫn `V1`, khấu trừ 1, trần sự kiện 15, tổng duyệt 8 và lý do giới hạn; phân bổ 8 được ghi nhất quán sau kiểm tra lại số dư |
| AC-04 | Email gửi lại đúng bộ chứng từ đã tiếp nhận qua ứng dụng | Kiểm tra xác nhận là cùng hồ sơ, sự kiện và chứng từ | Lưu lần tiếp nhận email và liên kết `CL-018`; không phát sinh quyết định, phân bổ hoặc lệnh thanh toán thứ hai cho cùng khoản |
| AC-05 | `CL-018` đã trả 8; hóa đơn bổ sung 2 được xác minh thuộc cùng sự kiện, không trùng | Đánh giá lại tổng chi phí thành 12 | Lưu bản đánh giá mới: sau một khấu trừ là 11, tổng quyền lợi vẫn 8, đã trả 8, trả thêm 0 và lý do; không xóa lần đánh giá đầu hoặc tạo tai nạn mới |
| AC-06 | Một quyết định duyệt 8 đã phân bổ và người nhận tiền đã được xác minh | Đối soát lệnh thanh toán | Nếu thành công: tăng đã sử dụng 8 và giảm phân bổ của chính khoản đó 8; nếu thất bại: giữ lịch sử lỗi, xử lý lại theo quy tắc mà không tạo thêm quyền lợi hoặc tự đổi quyết định thành từ chối |

Tiêu chí AC-03 chỉ PASS khi số dư không đổi giữa lần kiểm tra cuối và ghi nhận phân bổ. Nếu phát hiện một hồ sơ khác vừa sử dụng hạn mức, trả về bước kiểm tra số dư và thẩm quyền xử lý; không âm thầm giữ kết quả 8 từ lần đọc cũ. Đây là nhánh ngoại lệ vận hành cần kiểm thử riêng, không phải lý do để tự sửa điều khoản hợp đồng.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả nghiệp vụ | Cách sửa trong yêu cầu hoặc mô hình |
|---|---|---|
| Mọi tương tác đều là “yêu cầu khách hàng”, không có loại nghiệp vụ | Hồ sơ sai bộ phận, thiếu tiêu chí hoàn tất và quyền phê duyệt | Lưu loại yêu cầu và tách công việc khi một tương tác có nhiều mục đích |
| Ghi đè hợp đồng bằng giá trị hiện tại | Không giải thích được căn cứ chi trả cho sự kiện quá khứ | Giữ lịch sử phiên bản, thời gian hiệu lực và chứng từ thay đổi |
| Dùng người nộp hồ sơ làm người nhận tiền | Trả sai đối tượng, bỏ qua tư cách đại diện | Tách vai trò yêu cầu, hưởng quyền lợi và nhận khoản thanh toán; xác minh căn cứ |
| Coi bổ sung chứng từ là hồ sơ mới | Tính lại khấu trừ, hạn mức hoặc trả trùng | Kiểm tra sự kiện và liên kết chứng từ vào hồ sơ phù hợp trước tác động tài chính |
| Mỗi hồ sơ tự đọc số dư rồi tự duyệt | Tổng tiền vượt hạn mức dùng chung | Định nghĩa bước kiểm tra và ghi nhận phân bổ nhất quán, có kiểm tra lại khi số dư thay đổi |
| Đã duyệt đồng nghĩa đã thanh toán | Bỏ sót lệnh chuyển tiền lỗi hoặc gửi lệnh lặp | Tách trạng thái quyết định, lệnh thanh toán và kết quả đối soát |
| Xóa phân bổ nhưng không theo dõi khoản đã chi, hoặc tính cả hai cho cùng một khoản | Số dư hạn mức bị tăng sai hoặc giảm hai lần | Mô tả rõ chuyển đổi giữa phân bổ và đã sử dụng, có định danh khoản và lịch sử |

## 8. Bài thực hành

### Bài 1: Phân loại yêu cầu kết hợp

Một khách hàng nói: “Tôi đổi địa chỉ, muốn tăng hạn mức từ tháng sau và gửi thêm hóa đơn cho tai nạn tháng trước.” Hãy nêu các công việc cần tách, đối tượng dữ liệu và đầu ra của từng công việc. Có cần tạo ba hợp đồng mới không?

### Bài 2: Chọn phiên bản

Hợp đồng có `V1` tới hết 30/09; `V2` hiệu lực từ 01/10 và không hồi tố. Sự kiện xảy ra 28/09, tiếp nhận hồ sơ 05/10, bổ sung giấy tờ 12/10. Giả định sản phẩm xác định phạm vi theo ngày sự kiện. Dùng phiên bản nào? Nêu ba mốc ngày phải giữ trong hồ sơ.

### Bài 3: Tính đúng phần còn phải trả

Một sản phẩm tai nạn giả định có `V1` áp dụng cho tai nạn 20/06: khấu trừ 1 cho mỗi sự kiện, trần sự kiện 15, hạn mức cộng dồn 20; các hồ sơ khác đã dùng 8 và đang phân bổ hợp lệ 4, không chồng lặp. `V2` tăng hạn mức lên 30 từ 01/07, không hồi tố. Hồ sơ cho tai nạn 20/06 đã trả 8; sau bổ sung, tổng chi phí hợp lệ của cùng sự kiện là 14. Các hồ sơ khác không đổi và không có đồng chi trả. Hãy tính khả năng phân bổ cho hồ sơ này trước lần duyệt đầu, tổng quyền lợi sau bổ sung và phần trả thêm. Giải thích vì sao không dùng hạn mức 30 hoặc trừ khoản đã trả của chính hồ sơ hai lần.

### Bài 4: Thiết kế kiểm tra trùng

Hai lần nộp có cùng người được bảo hiểm, ngày tai nạn, quyền lợi và cùng số hóa đơn, nhưng đến từ hai kênh khác nhau. Một lần nộp thứ ba có cùng ngày nhưng số hóa đơn khác. Hãy đề xuất cách xác minh liên kết, dữ liệu cần lưu và thời điểm chặn tác động tài chính, không tự mặc định mọi hồ sơ cùng ngày đều trùng.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

1. Tách cập nhật địa chỉ và đề nghị tăng hạn mức trong luồng dịch vụ, cùng công việc bổ sung chứng từ ở luồng quyền lợi. Cập nhật địa chỉ có kết quả xác minh/thay đổi thông tin; tăng hạn mức có quyết định và hiệu lực nếu được chấp thuận; bổ sung chứng từ có liên kết hồ sơ, kết quả kiểm tra và đánh giá lại khi cần. Không có căn cứ tự tạo ba hợp đồng mới.
2. Dùng `V1` vì ngày sự kiện là 28/09 theo giả định sản phẩm. Giữ ngày sự kiện 28/09, ngày tiếp nhận 05/10 và ngày bổ sung 12/10; vẫn truy được mốc hiệu lực `V2` để giải thích lựa chọn.
3. Khả năng phân bổ trước hồ sơ này là `max(0, 20 - 8 - 4) = 8`. Sau một lần khấu trừ, chi phí là `14 - 1 = 13`; tổng được duyệt `min(13, 15, 8) = 8`; đã trả 8 nên trả thêm `max(0, 8 - 8) = 0`. `V2` không hồi tố cho tai nạn 20/06. Không trừ khoản 8 đã trả của chính hồ sơ khỏi khả năng phân bổ lịch sử rồi dùng số dư đó làm trần cho tổng quyền lợi; khoản đã trả chỉ được trừ khi tính phần còn phải trả.
4. Hai lần đầu là dấu hiệu trùng mạnh cần xác minh cùng chứng từ/sự kiện và liên kết lịch sử tiếp nhận, không tạo thêm lần chi. Lần thứ ba có thể là chứng từ bổ sung hoặc sự kiện/hạng mục khác, cần kiểm tra nội dung. Giữ định danh chứng từ, mã hồ sơ, người, sự kiện, kênh, thời điểm, kết quả đối chiếu và lý do. Chặn tác động tài chính trùng trước phân bổ, duyệt và phát lệnh thanh toán, đồng thời tránh làm mất lần tiếp nhận hợp lệ.

</details>

## 9. Câu hỏi tự kiểm tra

1. Khi một thay đổi hợp đồng cần thẩm định, vì sao không thể chỉ dựa vào chữ “thẩm định” để xếp nó vào kinh doanh mới?
2. Vì sao ngày nộp hồ sơ không thay thế được ngày sự kiện trong ví dụ của bài?
3. Một người là bên mua có mặc nhiên nhận mọi khoản quyền lợi không? Cần xác minh những gì?
4. Hai hồ sơ có mã khác nhau có chắc sử dụng hai hạn mức độc lập không?
5. Thanh toán thất bại do tài khoản sai có làm mất quyết định chấp nhận quyền lợi không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Thẩm định là hoạt động có thể được dùng ở nhiều luồng. Phải xem mục đích, đối tượng thay đổi và kết quả theo sản phẩm: sửa hợp đồng hiện hữu hay hình thành giao kết mới.
2. Ví dụ quy định bảo hiểm theo ngày tai nạn; ngày nộp chỉ là mốc tiếp nhận. Dùng ngày nộp sẽ chọn nhầm `V2` và thay đổi căn cứ quyền lợi.
3. Không mặc nhiên. Cần xác định quyền lợi, người được hưởng theo hợp đồng, vai trò bên mua/người được bảo hiểm/người thụ hưởng liên quan, tư cách đại diện nếu có và căn cứ nhận khoản tiền cụ thể.
4. Không. Cần kiểm tra phạm vi hạn mức theo người, quyền lợi, sự kiện, kỳ hoặc nhóm và cách ghi nhận sử dụng.
5. Không tự động. Tiếp tục xử lý thông tin và trạng thái thanh toán, tránh trả trùng; chỉ thay đổi quyết định quyền lợi nếu có căn cứ nghiệp vụ và thẩm quyền riêng.

</details>

## 10. Checklist rà soát bản đồ nghiệp vụ

- [ ] Mỗi loại yêu cầu có mục đích và đầu ra phân biệt được.
- [ ] Tương tác nhiều mục đích được tách công việc nhưng vẫn theo dõi chung được.
- [ ] Đã phân biệt hồ sơ đề nghị, hợp đồng, phiên bản và hồ sơ quyền lợi.
- [ ] Không dùng việc có mã hợp đồng để tự suy ra mọi điều kiện hiệu lực.
- [ ] Vai trò bên mua, người được bảo hiểm, người thụ hưởng và người nhận tiền được xác định theo đúng quyền lợi.
- [ ] Có lịch sử phiên bản và mốc hiệu lực phục vụ đánh giá sự kiện quá khứ.
- [ ] Ngày sự kiện, ngày tiếp nhận và ngày bổ sung không bị ghi đè lẫn nhau.
- [ ] Bổ sung chứng từ và nghi trùng được xác minh trước tác động tài chính.
- [ ] Phạm vi hạn mức dùng chung và chuyển đổi phân bổ/đã chi được mô tả rõ.
- [ ] Quyết định quyền lợi và kết quả thanh toán có trạng thái, căn cứ và tiêu chí hoàn tất riêng.

## Tổng kết

Kinh doanh mới hình thành cam kết bảo hiểm; phục vụ hợp đồng duy trì hoặc thay đổi quan hệ đã có; giải quyết quyền lợi xác định việc thực hiện cam kết đối với sự kiện. Ba luồng dùng chung dữ liệu nhưng không được lẫn thẩm quyền, phiên bản hiệu lực hay tiêu chí hoàn tất. Một bản đồ nghiệp vụ tốt phải giải thích được cả đường đi bình thường và những tình huống gửi lại, bổ sung, thay đổi giữa kỳ hoặc dùng chung hạn mức.

## Tài liệu tham khảo

1. [IAIS, ICP and ComFrame Online Tool](https://www.iais.org/icp-online-tool/), ICP 19, đặc biệt mục 19.9 về phục vụ hợp đồng và 19.10 về giải quyết quyền lợi. Dùng làm khung tham khảo giám sát quốc tế, không thay thế điều khoản sản phẩm hoặc pháp luật áp dụng.
2. [NAIC, What Should I Know About Life Insurance Beneficiaries?](https://content.naic.org/article/consumer-insight-what-know-about-life-insurance-beneficiaries). Tham khảo vai trò người thụ hưởng trong bảo hiểm nhân thọ tại Hoa Kỳ; không suy rộng cho mọi sản phẩm.
3. [NAIC, Want to Purchase Life Insurance? Here Are Tips to Help You Through the Process](https://content.naic.org/article/consumer-insight-want-purchase-life-insurance-here-are-tips-help-you-through-process). Tham khảo việc đọc và hiểu hợp đồng khi mua bảo hiểm; không dùng để khẳng định quy định pháp lý tại Việt Nam.
