# Tách tiêu chuẩn bắt buộc khỏi lựa chọn mặc định được khuyến nghị

Một Internal Developer Platform (IDP) tốt giúp lập trình viên tự hoàn thành công việc trong khi tổ chức vẫn duy trì được chất lượng, bảo mật và khả năng vận hành. Để đạt được điều đó, đội nền tảng phải quyết định điều gì mọi dịch vụ đều phải tuân thủ và điều gì chỉ nên được cung cấp như một lựa chọn thuận tiện. Nếu mọi khuyến nghị đều bị biến thành quy định cứng, nền tảng sẽ làm giảm quyền chủ động và tạo ra các ngoại lệ không cần thiết. Nếu các yêu cầu thực sự bắt buộc chỉ được trình bày như lời khuyên, tổ chức sẽ khó bảo đảm mức kiểm soát tối thiểu.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, việc tách hai loại này là một phần của thiết kế sản phẩm nền tảng. Các tiêu chuẩn bắt buộc cần có lý do, phạm vi và cơ chế kiểm tra rõ ràng. Các lựa chọn mặc định được khuyến nghị cần giúp người dùng bắt đầu nhanh, có thể điều chỉnh khi bối cảnh yêu cầu và có hướng dẫn về tác động của việc thay đổi. Sự khác biệt phải nhất quán trong service catalog, project template, self-service API, golden path, tài liệu và công cụ thực thi chính sách.

## 1. Vì sao cần phân biệt?

Khi xây dựng nền tảng dùng chung, đội nền tảng thường có nhiều đề xuất tốt: dùng một runtime được hỗ trợ, theo một cấu trúc repository quen thuộc, bật kiểm tra chất lượng, sử dụng thư viện logging chuẩn, khai báo tài nguyên, giới hạn quyền và đưa dịch vụ vào hệ thống quan sát. Tuy nhiên, các đề xuất này có mức độ bắt buộc khác nhau.

Một số yêu cầu xuất phát từ luật, hợp đồng, chính sách bảo mật, quản trị dữ liệu hoặc điều kiện để tổ chức vận hành dịch vụ an toàn. Chúng phải được áp dụng trong phạm vi đã xác định. Một số đề xuất khác phản ánh cách làm đã được đội nền tảng kiểm chứng và thường phù hợp với phần lớn dự án. Chúng giúp giảm quyết định lặp lại nhưng có thể cần thay đổi cho một trường hợp đặc biệt.

Nếu không phân biệt rõ, một số vấn đề thường xuất hiện:

- Lập trình viên không biết điều gì có thể thay đổi và điều gì sẽ khiến yêu cầu bị từ chối.
- Đội nền tảng phải xử lý nhiều yêu cầu ngoại lệ chỉ vì một lựa chọn thuận tiện bị khóa cứng.
- Các nhóm tìm cách đi vòng qua nền tảng khi họ cảm thấy quy định không phù hợp với công việc.
- Những kiểm soát quan trọng bị xem nhẹ vì xuất hiện cùng với nhiều quy tắc hình thức.
- Khó đo mức độ tuân thủ, vì hệ thống không phân biệt vi phạm chính sách với việc chọn một phương án khác được cho phép.

Phân loại đúng giúp nền tảng đặt kiểm soát ở nơi cần thiết, đồng thời giữ lại không gian lựa chọn cho nhóm phát triển. Mục tiêu là tạo một lộ trình mặc định dễ dùng và bảo đảm những điều kiện thực sự cần thiết.

## 2. Hai khái niệm cốt lõi

### Tiêu chuẩn bắt buộc

Tiêu chuẩn bắt buộc (mandatory standard) là yêu cầu mà đối tượng thuộc phạm vi áp dụng phải đáp ứng. Yêu cầu này thường bắt nguồn từ nghĩa vụ pháp lý, hợp đồng, chính sách tổ chức, rủi ro đã được chấp nhận hoặc điều kiện vận hành cần thiết. Nó có thể áp dụng cho tất cả dịch vụ hoặc chỉ một nhóm dịch vụ, môi trường, loại dữ liệu hay mức độ quan trọng nhất định.

Một tiêu chuẩn bắt buộc cần trả lời được các câu hỏi:

- Yêu cầu chính xác là gì và kết quả nào được xem là đạt?
- Những dịch vụ, nhóm, môi trường hoặc loại dữ liệu nào nằm trong phạm vi?
- Ai chịu trách nhiệm sở hữu và giải thích yêu cầu?
- Hệ thống kiểm tra yêu cầu ở thời điểm nào và bằng bằng chứng nào?
- Nếu không đáp ứng, điều gì sẽ xảy ra và ai có thẩm quyền xử lý ngoại lệ?

Ví dụ, mọi dịch vụ xử lý dữ liệu thuộc một phân loại nhất định có thể phải sử dụng cơ chế quản lý secret được tổ chức phê duyệt. Mọi dịch vụ production có thể phải khai báo chủ sở hữu và kênh liên hệ vận hành. Đây là các ví dụ minh họa; phạm vi và nội dung thực tế phải theo chính sách của tổ chức.

### Lựa chọn mặc định được khuyến nghị

Lựa chọn mặc định được khuyến nghị (recommended default) là phương án nền tảng đề xuất vì đã được kiểm chứng, dễ hỗ trợ hoặc phù hợp với đa số trường hợp. Nền tảng có thể tự điền lựa chọn này, đưa nó lên đầu danh sách hoặc tạo sẵn cấu hình tương ứng. Người dùng có thể giữ nguyên để tiết kiệm thời gian hoặc thay đổi khi có lý do hợp lệ.

Một lựa chọn mặc định tốt cần giải thích:

- Vì sao phương án này được đề xuất và lợi ích chính của nó.
- Trường hợp nào phương án này phù hợp.
- Người dùng có thể thay đổi điều gì và thay đổi ở đâu.
- Hệ quả về hỗ trợ, tương thích, chi phí hoặc vận hành khi chọn phương án khác.
- Có yêu cầu bắt buộc nào vẫn phải được đáp ứng dù người dùng đổi lựa chọn hay không.

Ví dụ, template có thể chọn sẵn một phiên bản runtime đang được hỗ trợ rộng rãi, một cấu trúc thư mục quen thuộc hoặc một cấu hình tài nguyên ban đầu. Nhóm phát triển có thể chọn phương án khác nếu nhu cầu kỹ thuật yêu cầu, miễn là lựa chọn đó vẫn đáp ứng các tiêu chuẩn bắt buộc và nằm trong phạm vi hỗ trợ đã công bố.

Điểm quan trọng là một giá trị mặc định không tự động trở thành tiêu chuẩn bắt buộc. Nếu người dùng không được phép thay đổi nó, hoặc thay đổi sẽ luôn bị từ chối, thì về bản chất đó là một yêu cầu bắt buộc và cần được công bố như vậy.

## 3. Phân loại theo mức độ áp dụng

Trong thực tế, đội nền tảng có thể sử dụng một số mức rõ ràng thay vì chỉ có hai nhãn. Mô hình dưới đây giúp mô tả kỳ vọng và cách xử lý:

| Mức | Ý nghĩa | Cách nền tảng thể hiện | Có thể thay đổi? |
|---|---|---|---|
| Bắt buộc | Phải đáp ứng trong phạm vi được nêu | Hiển thị yêu cầu, kiểm tra và bằng chứng tuân thủ | Chỉ theo quy trình ngoại lệ được phê duyệt, nếu chính sách cho phép |
| Mặc định được khuyến nghị | Phương án phù hợp với phần lớn trường hợp | Điền sẵn, nêu lý do và lợi ích | Có; cần đáp ứng các tiêu chuẩn bắt buộc liên quan |
| Được hỗ trợ | Phương án khác đã được kiểm thử và đội nền tảng có khả năng hỗ trợ | Liệt kê cùng điều kiện, giới hạn hoặc mức hỗ trợ | Có, trong phạm vi hỗ trợ |
| Do nhóm tự quản lý | Phương án nằm ngoài danh mục hỗ trợ thông thường | Nêu trách nhiệm vận hành và yêu cầu tương thích | Có thể được phép, tùy chính sách và mức rủi ro |

Mức “được hỗ trợ” hữu ích vì không phải lựa chọn thay thế nào cũng là mặc định được khuyến nghị, và cũng không phải lựa chọn nào khác mặc định đều nằm ngoài phạm vi hỗ trợ. Ví dụ, một nền tảng có thể khuyến nghị runtime A nhưng vẫn hỗ trợ runtime B cho một số nhóm dịch vụ. Khi đó người dùng biết runtime B hợp lệ nhưng có thể có tài liệu, khả năng tự động hóa hoặc mức hỗ trợ khác.

Không nên dùng nhãn “tùy chọn” cho một cấu hình mà người dùng không thể bỏ qua. Tên gọi, giao diện, API và hành vi thực thi cần thể hiện cùng một mức độ ràng buộc.

## 4. Tiêu chí quyết định điều gì là bắt buộc

Không nên phân loại dựa trên sở thích của đội nền tảng hoặc mong muốn có một môi trường hoàn toàn đồng nhất. Hãy xem xét căn cứ và hậu quả nếu yêu cầu không được áp dụng.

### 4.1. Nghĩa vụ và chính sách

Nếu yêu cầu xuất phát từ luật, hợp đồng, chính sách bảo vệ dữ liệu, yêu cầu kiểm toán hoặc quyết định quản trị đã được phê duyệt, cần xác định chính xác đối tượng và phạm vi áp dụng. Tránh diễn giải một yêu cầu áp dụng cho dữ liệu nhạy cảm thành quy tắc cho mọi dự án nếu không có căn cứ.

### 4.2. Mức độ rủi ro

Đánh giá khả năng xảy ra và tác động của việc không tuân thủ. Rủi ro về lộ secret, truy cập trái phép, mất dữ liệu hoặc không thể khôi phục dịch vụ có thể cần kiểm soát bắt buộc. Một lựa chọn về cách đặt tên thư mục thường không có mức rủi ro tương đương.

### 4.3. Khả năng tương tác và vận hành

Một số yêu cầu cần thiết để các hệ thống phối hợp hoặc để đội trực có thể hỗ trợ. Ví dụ, dịch vụ production cần có định danh và chủ sở hữu có thể tra cứu. Tuy vậy, cách thể hiện metadata hoặc công cụ cụ thể có thể vẫn là lựa chọn nếu tồn tại nhiều cách đáp ứng cùng một yêu cầu.

### 4.4. Mức độ linh hoạt của giải pháp

Phân biệt kết quả bắt buộc với cách triển khai được đề xuất. Chẳng hạn, yêu cầu có thể là “secret không được lưu trực tiếp trong repository”; việc sử dụng một secrets manager cụ thể có thể là lựa chọn mặc định nếu tổ chức chấp nhận các giải pháp tương đương. Khi có nhiều cách đạt cùng một kết quả kiểm soát, hãy định nghĩa tiêu chí chấp nhận thay vì khóa một công cụ nếu không có lý do cần thiết.

### 4.5. Khả năng kiểm tra và thực thi

Một quy tắc chỉ nên được xem là tiêu chuẩn có thể thực thi khi tổ chức định nghĩa được bằng chứng đạt và cách xử lý vi phạm. Nếu chưa thể kiểm tra tự động, có thể dùng review hoặc quy trình có người chịu trách nhiệm trong thời gian chuyển tiếp. Không nên công bố một yêu cầu là “được tự động bảo đảm” khi hệ thống chưa có cơ chế đó.

Có thể dùng các câu hỏi sau để ra quyết định:

1. Nếu một nhóm không làm theo, tổ chức có vi phạm nghĩa vụ hoặc chấp nhận một rủi ro không được phép không?
2. Yêu cầu áp dụng cho tất cả dịch vụ hay chỉ một phạm vi được xác định?
3. Có nhiều cách triển khai tương đương cùng đáp ứng mục tiêu không?
4. Nếu có lựa chọn khác, nền tảng có thể kiểm tra nó bằng cùng một tiêu chí không?
5. Ai có thẩm quyền quyết định ngoại lệ và thời hạn xem xét lại?

Nếu câu trả lời cho câu hỏi đầu tiên là không, và có thể chấp nhận các phương án tương đương, yêu cầu thường phù hợp hơn với vai trò khuyến nghị hoặc lựa chọn được hỗ trợ. Đây là hướng dẫn ra quyết định; chủ sở hữu chính sách vẫn cần xác nhận phân loại cuối cùng.

## 5. Ví dụ trong một Internal Developer Platform

Bảng sau minh họa cách tách yêu cầu và phương án triển khai. Tổ chức cần điều chỉnh các ví dụ theo chính sách, công nghệ và rủi ro thực tế.

| Chủ đề | Tiêu chuẩn bắt buộc có thể áp dụng | Lựa chọn mặc định được khuyến nghị |
|---|---|---|
| Chủ sở hữu dịch vụ | Dịch vụ production phải có nhóm sở hữu và kênh liên hệ hợp lệ | Chọn nhóm sở hữu từ danh sách được đồng bộ với hệ thống danh tính |
| Secret | Secret không được commit trực tiếp vào mã nguồn | Dùng tích hợp secrets manager do nền tảng cấu hình sẵn |
| Phân loại dữ liệu | Dịch vụ phải khai báo phân loại dữ liệu đúng theo chính sách | Điền giá trị đề xuất từ loại template hoặc thông tin dự án đã biết, nếu được phép |
| Kiểm tra mã nguồn | Các kiểm tra bảo mật bắt buộc phải đạt trước khi phát hành theo phạm vi chính sách | Dùng workflow CI dùng chung đã tích hợp các bước kiểm tra |
| Runtime | Chỉ dùng runtime nằm trong danh sách được phép đối với môi trường hoặc loại dịch vụ tương ứng | Chọn phiên bản runtime được khuyến nghị và còn thời gian hỗ trợ dài |
| Cấu trúc repository | Phải có vị trí lưu metadata hoặc thông tin chủ sở hữu mà nền tảng có thể đọc | Dùng cấu trúc thư mục chuẩn của template |
| Quan sát | Dịch vụ production phải cung cấp tín hiệu sức khỏe và thông tin cần thiết cho vận hành theo yêu cầu áp dụng | Dùng thư viện logging và dashboard mẫu được tích hợp sẵn |
| Tài nguyên | Không vượt quota và phải tuân thủ giới hạn theo môi trường | Bắt đầu với cấu hình CPU, bộ nhớ và số replica được đề xuất |
| Triển khai | Production phải đi qua cơ chế xác thực và kiểm soát phát hành được phê duyệt | Dùng golden path với pipeline và quy trình triển khai tiêu chuẩn |
| Đặt tên | Tên định danh phải đáp ứng quy tắc cần thiết cho hệ thống và tránh xung đột | Dùng mẫu tên do template đề xuất để dễ nhận biết và tìm kiếm |

Một tiêu chuẩn có thể bao gồm nhiều cách đáp ứng. Ví dụ, mục tiêu bắt buộc là mọi dịch vụ production có thể được nhóm trực vận hành nhận diện và liên hệ. Một nền tảng có thể cung cấp metadata trong catalog làm phương án mặc định; nếu một hệ thống đặc thù dùng registry khác nhưng có thể đồng bộ đầy đủ dữ liệu và đáp ứng kiểm tra, nó có thể là phương án được hỗ trợ.

Tương tự, cấu hình tài nguyên đề xuất không nên trở thành giới hạn cứng cho mọi dịch vụ. Một tác vụ nền có thể cần bộ nhớ lớn nhưng ít CPU; một API có thể cần nhiều replica hơn trong giờ cao điểm. Các giới hạn quota và điều kiện an toàn có thể bắt buộc, trong khi giá trị khởi đầu chỉ là khuyến nghị.

## 6. Đưa sự phân biệt vào sản phẩm nền tảng

Việc phân biệt chỉ có ý nghĩa khi được thể hiện đồng nhất ở mọi điểm chạm. Nếu tài liệu nói một trường là tùy chọn nhưng API từ chối khi thiếu, người dùng sẽ không biết phải tin vào nguồn nào.

### 6.1. Service catalog

Catalog nên công bố các tiêu chuẩn áp dụng cho loại dịch vụ, trạng thái tuân thủ, chủ sở hữu và thông tin về các lựa chọn được hỗ trợ. Người dùng cần phân biệt được:

- Yêu cầu bắt buộc nào đang áp dụng cho dịch vụ.
- Yêu cầu nào đã được đáp ứng và bằng chứng được cập nhật khi nào.
- Cấu hình nào là khuyến nghị để cải thiện khả năng vận hành.
- Lựa chọn nào đang được hỗ trợ, lựa chọn nào do nhóm tự quản lý.
- Ai có thể giải thích hoặc phê duyệt thay đổi.

Không nên hiển thị một dấu kiểm “compliant” nếu chỉ biết người dùng đã chọn giá trị mặc định. Trạng thái tuân thủ cần dựa trên bằng chứng kiểm tra của tiêu chuẩn tương ứng.

### 6.2. Project template

Template nên cung cấp cấu hình khởi đầu tốt, kèm mô tả những phần có thể thay đổi và những yêu cầu phải giữ. Ví dụ, template có thể tạo sẵn workflow CI, cấu hình logging và một mức tài nguyên ban đầu. Người dùng được phép thay thư viện logging nếu giải pháp thay thế vẫn đáp ứng yêu cầu bắt buộc về trường log, định dạng hoặc khả năng truy xuất.

Trường đầu vào nên được đánh dấu rõ:

- **Bắt buộc:** cần có giá trị hợp lệ để tạo dự án hoặc đáp ứng chính sách.
- **Được đề xuất:** đã có giá trị khởi đầu và có thể điều chỉnh.
- **Tùy chọn:** chỉ cần khi người dùng bật một năng lực hoặc trường hợp cụ thể.

Mô tả trường nên nói rõ lý do và tác động. Tránh dùng dấu sao hoặc màu sắc mà không có chú giải, vì người dùng có thể không hiểu đâu là bắt buộc theo chính sách và đâu chỉ là thông tin cần để template hoạt động.

### 6.3. Self-service API và CLI

API là hợp đồng thực thi; nó phải áp dụng cùng quy tắc như giao diện. Một yêu cầu không hợp lệ cần trả về lỗi có cấu trúc, nêu trường hoặc chính sách liên quan, lý do và hướng khắc phục. Người dùng có thể gọi API trực tiếp nên không thể dựa vào kiểm tra phía giao diện.

API cũng nên phân biệt giữa:

- Lỗi đầu vào, chẳng hạn thiếu trường bắt buộc hoặc sai định dạng.
- Lỗi quyền, chẳng hạn người yêu cầu không được tạo tài nguyên trong nhóm đó.
- Vi phạm tiêu chuẩn, chẳng hạn lựa chọn không đáp ứng chính sách áp dụng.
- Cảnh báo khuyến nghị, chẳng hạn người dùng đã chọn một phương án được hỗ trợ nhưng khác phương án mặc định.

Cảnh báo khuyến nghị thường không nên làm yêu cầu thất bại. Nếu có lý do khiến lựa chọn thay thế không được phép, phản hồi cần chỉ rõ tiêu chuẩn bắt buộc liên quan.

### 6.4. Golden path và pipeline

Golden path nên đưa các tiêu chuẩn bắt buộc vào các bước kiểm tra tương ứng và cung cấp cấu hình mặc định cho những phần còn lại. Ví dụ, pipeline có thể chặn phát hành khi kiểm tra bảo mật bắt buộc thất bại, đồng thời đưa ra khuyến nghị về cách tối ưu cache build hoặc cấu trúc workflow.

Không nên biến mọi cảnh báo chất lượng thành điều kiện chặn. Nếu một khuyến nghị bị chặn phát hành, cần có lý do và chủ sở hữu chính sách chịu trách nhiệm. Việc chặn cần tương xứng với rủi ro, có thông báo rõ và có cơ chế xử lý trường hợp hợp lệ.

## 7. Kiến trúc thực thi chính sách và mặc định

Một mô hình triển khai phổ biến gồm nguồn định nghĩa tiêu chuẩn, lớp đánh giá chính sách, điểm thực thi và kênh phản hồi cho người dùng.

```mermaid
flowchart TD
    A[Tiêu chuẩn và khuyến nghị có chủ sở hữu] --> B[Metadata và quy tắc chính sách]
    B --> C[Policy evaluation]
    D[Portal / CLI / API] --> E[Self-service workflow]
    E --> C
    C -->|Đạt yêu cầu| F[Thực hiện tác vụ]
    C -->|Vi phạm bắt buộc| G[Từ chối và giải thích]
    C -->|Khác khuyến nghị| H[Cảnh báo hoặc đề xuất]
    H --> I[Người dùng xác nhận lựa chọn]
    I --> F
    F --> J[Trạng thái và bằng chứng]
    G --> J
    J --> K[Catalog và audit records]
```

Các thành phần cần phối hợp:

1. **Nguồn tiêu chuẩn có thẩm quyền:** nơi lưu yêu cầu, phạm vi, chủ sở hữu, căn cứ và thời hạn xem xét.
2. **Policy as code hoặc cơ chế đánh giá tương đương:** biểu diễn điều kiện có thể kiểm tra bằng máy, với phiên bản và kết quả có thể truy vết.
3. **Điểm thực thi:** nơi yêu cầu được xác thực hoặc chặn, chẳng hạn API tạo tài nguyên, pipeline, admission control hoặc quy trình phát hành.
4. **Cơ chế cung cấp mặc định:** template, scaffold, cấu hình mẫu hoặc giá trị khởi tạo giúp người dùng chọn nhanh.
5. **Phản hồi và bằng chứng:** giải thích quyết định, trạng thái, log kiểm toán và thông tin để người dùng khắc phục.

Chọn điểm thực thi theo thời điểm rủi ro xuất hiện. Có thể kiểm tra tên và quyền trước khi tạo repository; kiểm tra secret và dependency trong CI; kiểm tra cấu hình workload khi triển khai; kiểm tra trạng thái vận hành liên tục khi dịch vụ chạy. Không phải mọi quy tắc đều nên được kiểm tra ở cùng một giai đoạn.

Một quy tắc cần có mã định danh ổn định và phiên bản để kết quả kiểm tra có thể được giải thích về sau. Khi tiêu chuẩn thay đổi, cần biết dịch vụ nào được đánh giá theo phiên bản nào và thay đổi có hiệu lực từ thời điểm nào.

## 8. Thiết kế thông báo và trải nghiệm khi có vi phạm

Một thông báo chính sách tốt cần giúp người dùng hiểu vấn đề và hành động tiếp theo. Thông báo như “Policy failed” hoặc “Invalid configuration” không đủ để tự khắc phục.

Nội dung phản hồi nên bao gồm:

- Tên hoặc mã tiêu chuẩn liên quan.
- Giá trị hoặc điều kiện đã được kiểm tra.
- Lý do yêu cầu không đạt và phạm vi áp dụng.
- Cách sửa hoặc lựa chọn thay thế được phép.
- Chủ sở hữu hoặc đường dẫn tài liệu khi cần giải thích thêm.
- Thông tin về quy trình ngoại lệ nếu chính sách cho phép.

Ví dụ minh họa:

```text
Yêu cầu không thể tiếp tục: service owner chưa hợp lệ.

Tiêu chuẩn: SVC-OWNER-001
Phạm vi: dịch vụ production
Vấn đề: nhóm "team-payments-old" không còn hoạt động.
Cách xử lý: chọn nhóm sở hữu hiện hành trong danh sách nhóm.
Hỗ trợ: liên hệ chủ sở hữu service catalog nếu nhóm cần được cập nhật.
```

Ngược lại, khi người dùng thay một lựa chọn mặc định nhưng phương án mới vẫn hợp lệ, thông báo nên mang tính giải thích, không dùng ngôn ngữ như một vi phạm. Ví dụ: “Bạn đang dùng runtime khác với phiên bản được đề xuất. Runtime này vẫn nằm trong danh sách được hỗ trợ; nhóm cần theo dõi lịch hỗ trợ của phiên bản đã chọn.”

## 9. Ngoại lệ và phương án tương đương

Có những trường hợp không thể đáp ứng tiêu chuẩn theo cách thông thường: hệ thống cũ chưa thể nâng cấp, ràng buộc của nhà cung cấp, yêu cầu hiệu năng đặc thù hoặc thời gian chuyển đổi chưa cho phép. Ngoại lệ cần là một quy trình quản trị có kiểm soát, không phải một lối tắt bí mật.

Một yêu cầu ngoại lệ nên ghi lại:

- Tiêu chuẩn và điều kiện cụ thể cần ngoại lệ.
- Dịch vụ, môi trường và phạm vi bị ảnh hưởng.
- Lý do nghiệp vụ hoặc kỹ thuật và bằng chứng hỗ trợ.
- Rủi ro phát sinh, biện pháp giảm thiểu và người chấp nhận rủi ro.
- Người phê duyệt có thẩm quyền.
- Ngày bắt đầu, ngày hết hạn và thời điểm xem xét lại.
- Kế hoạch khắc phục hoặc chuyển về trạng thái tuân thủ, nếu có.

Ngoại lệ nên có thời hạn và được liên kết với service catalog hoặc hệ thống quản lý rủi ro để đội nền tảng biết dịch vụ nào đang được áp dụng ngoại lệ. Hết hạn cần kích hoạt xem xét hoặc tái phê duyệt; không nên tự động kéo dài vô thời hạn.

Trước khi tạo ngoại lệ, hãy xem xét phương án tương đương. Nếu tiêu chuẩn yêu cầu một kết quả kiểm soát, có thể một cơ chế khác đạt cùng kết quả mà không làm giảm mức bảo vệ. Chủ sở hữu tiêu chuẩn cần đánh giá bằng chứng và quyết định liệu phương án đó có đáp ứng mục tiêu hay không. Chấp nhận phương án tương đương là một quyết định thiết kế chính sách; nó không nên phụ thuộc vào việc một nhóm tự tuyên bố rằng cách làm của họ là đủ.

## 10. Quản trị và vòng đời của tiêu chuẩn

Tiêu chuẩn và khuyến nghị đều cần chủ sở hữu. Nếu không có người duy trì, nội dung sẽ lỗi thời, không còn phù hợp với nền tảng hoặc tiếp tục được áp dụng sau khi lý do ban đầu đã biến mất.

Mỗi mục nên có metadata tối thiểu:

| Thuộc tính | Mục đích |
|---|---|
| ID và tên | Nhận diện ổn định trong tài liệu, API và báo cáo |
| Mức độ | Bắt buộc, mặc định được khuyến nghị hoặc được hỗ trợ |
| Mục tiêu và căn cứ | Giải thích vấn đề hoặc rủi ro mà mục này giải quyết |
| Phạm vi áp dụng | Loại dịch vụ, dữ liệu, môi trường hoặc nhóm liên quan |
| Chủ sở hữu | Người hoặc nhóm chịu trách nhiệm về nội dung và quyết định |
| Cách đánh giá | Quy tắc, bằng chứng và thời điểm kiểm tra |
| Cách xử lý | Hành vi khi không đạt hoặc khi người dùng chọn phương án khác |
| Phiên bản và hiệu lực | Thời điểm bắt đầu, lịch sử thay đổi và thời gian xem xét |
| Liên kết hỗ trợ | Tài liệu, hướng dẫn và quy trình ngoại lệ |

Vòng đời nên gồm các bước đề xuất, đánh giá rủi ro, tham vấn nhóm bị ảnh hưởng, phê duyệt, công bố, triển khai, theo dõi và rà soát định kỳ. Với tiêu chuẩn mới, có thể cần giai đoạn thông báo và cảnh báo trước khi bắt đầu chặn, trừ khi có rủi ro khẩn cấp cần áp dụng ngay theo thẩm quyền.

Khi một lựa chọn mặc định không còn phù hợp, đội nền tảng có thể cập nhật giá trị đề xuất, giải thích lý do và thông báo tác động. Khi một khuyến nghị được nâng thành bắt buộc, cần công bố căn cứ, phạm vi, thời hạn áp dụng, cách xử lý dịch vụ hiện hữu và cơ chế ngoại lệ. Không nên âm thầm đổi mức ràng buộc vì điều đó làm suy giảm niềm tin vào nền tảng.

## 11. Đo lường hiệu quả của mô hình tiêu chuẩn

Đội nền tảng cần đo cả mức độ tuân thủ và chất lượng trải nghiệm. Chỉ số tuân thủ cao chưa chắc cho thấy sản phẩm tốt nếu người dùng phải mở nhiều ticket hoặc tìm cách đi vòng.

| Chỉ số | Điều cần quan sát | Cách diễn giải |
|---|---|---|
| Tỷ lệ đáp ứng tiêu chuẩn bắt buộc | Số dịch vụ đạt trên tổng số dịch vụ thuộc phạm vi | Cho biết mức độ tuân thủ; cần tách các ngoại lệ hợp lệ và dịch vụ chưa được đánh giá |
| Tỷ lệ cảnh báo khuyến nghị được chấp nhận | Số lựa chọn giữ hoặc áp dụng khuyến nghị trên tổng trường hợp hiển thị | Giúp đánh giá mức độ phù hợp của mặc định |
| Tỷ lệ thay đổi mặc định | Tần suất người dùng chọn phương án khác và lý do | Nếu cao, cần kiểm tra giả định hoặc nhu cầu của nhóm |
| Số lượng và tuổi ngoại lệ | Số ngoại lệ còn hiệu lực, thời gian tồn tại và số ngoại lệ quá hạn | Phát hiện tiêu chuẩn khó áp dụng hoặc kế hoạch khắc phục bị đình trệ |
| Tỷ lệ yêu cầu bị chặn do chính sách | Số yêu cầu thất bại theo từng mã tiêu chuẩn | Giúp tìm lỗi cấu hình, thông tin khó hiểu hoặc yêu cầu không phù hợp |
| Thời gian xử lý ngoại lệ | Từ khi gửi yêu cầu đến khi có quyết định | Đánh giá độ rõ ràng và khả năng đáp ứng của quy trình quản trị |
| Tỷ lệ can thiệp thủ công | Số tác vụ cần đội nền tảng hoặc nhóm khác xử lý ngoài luồng tự phục vụ | Cho biết điểm nào còn gây ma sát |
| Sự cố liên quan đến kiểm soát | Sự cố, vi phạm hoặc phát hiện audit gắn với tiêu chuẩn | Kiểm tra tiêu chuẩn có giảm rủi ro như dự kiến không |

Khi đo tỷ lệ chấp nhận khuyến nghị, cần phân biệt người dùng giữ giá trị mặc định vì nó phù hợp với nhu cầu và người dùng không biết cách thay đổi. Phỏng vấn hoặc khảo sát ngắn sau tác vụ giúp giải thích số liệu. Tương tự, tỷ lệ ngoại lệ tăng có thể phản ánh tiêu chuẩn không phù hợp với một loại workload mới, hoặc chỉ ra rằng một nhóm chưa có kế hoạch nâng cấp.

Theo dõi xu hướng theo thời gian và theo loại dịch vụ. Một mức trung bình toàn nền tảng có thể che khuất việc một template cụ thể thường xuyên bị từ chối hoặc một môi trường có quá nhiều ngoại lệ. Chỉ số cần gắn với mục tiêu rõ ràng và có người chịu trách nhiệm hành động khi kết quả lệch kỳ vọng.

## 12. Những sai lầm thường gặp

**Biến mọi sở thích kỹ thuật thành bắt buộc.** Đội nền tảng có thể thích một framework hoặc cấu trúc repository, nhưng sở thích đó không tự tạo ra căn cứ để áp dụng cho mọi dịch vụ. Hãy dùng nó làm mặc định nếu có lợi và cho phép lựa chọn khác khi vẫn đáp ứng tiêu chuẩn.

**Gọi một quy tắc là khuyến nghị nhưng thực thi như bắt buộc.** Sự không nhất quán giữa tài liệu, portal và API khiến người dùng mất niềm tin. Mức độ ràng buộc phải giống nhau ở mọi điểm chạm.

**Không xác định phạm vi.** Một yêu cầu dành cho production hoặc dữ liệu nhạy cảm có thể bị áp dụng nhầm cho môi trường thử nghiệm. Hãy mô tả đối tượng và điều kiện áp dụng một cách rõ ràng.

**Khóa cách triển khai thay vì mục tiêu kiểm soát.** Nếu có nhiều phương án đạt cùng yêu cầu, việc ép dùng một công cụ có thể tạo chi phí và cản trở đổi mới. Định nghĩa kết quả cần đạt và cách đánh giá phương án tương đương.

**Không có chủ sở hữu hoặc ngày rà soát.** Tiêu chuẩn cũ tiếp tục chặn dự án dù công nghệ đã thay đổi. Mỗi mục cần người chịu trách nhiệm và lịch xem xét.

**Chặn mà không giải thích.** Người dùng không biết lỗi đến từ dữ liệu, quyền hay chính sách và không thể tự khắc phục. Phản hồi cần có mã quy tắc, lý do và hướng dẫn.

**Ngoại lệ không có thời hạn.** Các trường hợp tạm thời trở thành trạng thái vĩnh viễn, làm giảm hiệu lực của tiêu chuẩn. Ngoại lệ cần người chấp nhận rủi ro, ngày hết hạn và kế hoạch xử lý.

**Đo tuân thủ mà bỏ qua trải nghiệm.** Tỷ lệ đạt cao có thể đến từ việc người dùng bị khóa vào một cấu hình cứng. Hãy đo thêm tỷ lệ thay đổi khuyến nghị, thời gian hoàn thành và nhu cầu hỗ trợ.

## 13. Danh sách kiểm tra trước khi công bố một yêu cầu

- [ ] Đã xác định mục tiêu, căn cứ và rủi ro mà yêu cầu giải quyết.
- [ ] Đã quyết định rõ yêu cầu là bắt buộc, mặc định được khuyến nghị hay lựa chọn được hỗ trợ.
- [ ] Phạm vi áp dụng được mô tả theo dịch vụ, môi trường, dữ liệu hoặc nhóm.
- [ ] Có chủ sở hữu và ngày xem xét lại.
- [ ] Có tiêu chí đạt, bằng chứng và nơi thực thi phù hợp.
- [ ] Nếu là mặc định, người dùng biết lợi ích và cách thay đổi.
- [ ] Nếu là bắt buộc, thông báo vi phạm nêu lý do và hướng khắc phục.
- [ ] Có đánh giá phương án tương đương và quy trình ngoại lệ nếu phù hợp.
- [ ] Portal, template, API, CLI, pipeline và tài liệu thể hiện cùng một mức ràng buộc.
- [ ] Có kế hoạch theo dõi tuân thủ, trải nghiệm và tác động vận hành.
- [ ] Có quy trình thông báo khi yêu cầu hoặc mức độ ràng buộc thay đổi.

## 14. Bài tập áp dụng

Chọn một chủ đề trong IDP, chẳng hạn runtime, logging, secrets, metadata chủ sở hữu hoặc cấu hình tài nguyên. Viết ra ba mục: kết quả tổ chức bắt buộc phải đạt, phương án mặc định nền tảng đề xuất và các phương án thay thế có thể được hỗ trợ. Với mỗi mục, xác định phạm vi, cách kiểm tra, người chịu trách nhiệm và thông báo mà lập trình viên sẽ nhìn thấy.

Sau đó thử hai tình huống: một dự án làm theo mặc định và một dự án chọn phương án khác. Dự án thứ hai cần được chấp nhận nếu vẫn đáp ứng mọi tiêu chuẩn bắt buộc và nằm trong phạm vi hỗ trợ. Nếu hệ thống từ chối, hãy kiểm tra xem đó là do một yêu cầu thực sự bắt buộc hay do một lựa chọn mặc định vô tình bị khóa cứng.

## Kết luận

Tách tiêu chuẩn bắt buộc khỏi lựa chọn mặc định được khuyến nghị giúp Internal Developer Platform vừa duy trì các điều kiện cần thiết về bảo mật, tuân thủ và vận hành, vừa cho phép nhóm phát triển chọn cách làm phù hợp với bối cảnh. Tiêu chuẩn bắt buộc cần có căn cứ, phạm vi, chủ sở hữu và cơ chế kiểm tra; mặc định được khuyến nghị cần có lợi ích rõ ràng và đường thay đổi minh bạch. Khi cùng một cách phân loại được thể hiện trong catalog, template, API, golden path và quy trình quản trị, người dùng hiểu được giới hạn của mình, còn đội nền tảng có thể đo lường và cải tiến sản phẩm dựa trên bằng chứng.
