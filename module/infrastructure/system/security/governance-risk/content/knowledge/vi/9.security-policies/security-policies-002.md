# Policy hierarchy

Hệ thống chính sách an toàn thông tin cần có cấu trúc rõ ràng để chuyển định hướng của lãnh đạo thành yêu cầu bắt buộc, cách làm có thể thực hiện và bằng chứng có thể kiểm tra. Nếu mọi yêu cầu đều được viết trong một tài liệu lớn, người dùng khó tìm được điều cần làm và tài liệu nhanh chóng trở nên lỗi thời. Nếu mỗi đơn vị tự tạo quy định riêng mà không có nguyên tắc chung, các yêu cầu có thể mâu thuẫn hoặc bỏ sót rủi ro. Phân cấp chính sách (policy hierarchy) giúp tổ chức sắp xếp tài liệu theo mục đích, mức độ bắt buộc và đối tượng sử dụng.

Trong quản trị rủi ro an toàn thông tin, hệ thống tài liệu là một phần của governance. Nó thể hiện lãnh đạo mong đợi điều gì, ai có trách nhiệm, kiểm soát nào cần được duy trì và cách xử lý khi yêu cầu không được đáp ứng. Tài liệu chỉ có giá trị khi được phê duyệt đúng thẩm quyền, truyền đạt đến người liên quan, triển khai trong hoạt động và rà soát khi bối cảnh thay đổi.

## Vì sao cần phân cấp tài liệu?

Chính sách, tiêu chuẩn, quy trình và hướng dẫn thường bị dùng thay thế cho nhau dù chúng trả lời những câu hỏi khác nhau. Chính sách xác định tổ chức yêu cầu điều gì và vì sao; tiêu chuẩn đưa ra các yêu cầu cụ thể có thể kiểm tra; quy trình mô tả ai làm gì và theo thứ tự nào; hướng dẫn giải thích cách thực hiện hoặc khuyến nghị phương pháp phù hợp.

Phân cấp hợp lý giúp:

- **Tạo sự nhất quán:** các đơn vị áp dụng cùng nguyên tắc và mức yêu cầu tối thiểu.
- **Phân định thẩm quyền:** lãnh đạo phê duyệt định hướng và nghĩa vụ; chủ sở hữu chuyên môn quản lý yêu cầu kỹ thuật; đơn vị vận hành thực hiện quy trình.
- **Dễ cập nhật:** thay đổi một cấu hình hoặc bước thao tác không nhất thiết phải sửa lại chính sách cấp cao.
- **Hỗ trợ kiểm toán:** người đánh giá có thể lần từ mục tiêu chính sách đến yêu cầu, kiểm soát, người thực hiện và bằng chứng.
- **Giảm mâu thuẫn:** tài liệu cấp dưới phải phù hợp với tài liệu cấp trên và có cơ chế xử lý khi phát hiện xung đột.
- **Hỗ trợ đào tạo:** mỗi nhóm có thể tiếp cận nội dung đúng với vai trò và công việc của mình.

Phân cấp không có một mẫu duy nhất bắt buộc cho mọi tổ chức. Tên gọi và số tầng có thể khác nhau tùy quy mô, ngành nghề và khuôn khổ quản trị. Điều quan trọng là xác định rõ mục đích, hiệu lực, người phê duyệt, phạm vi áp dụng và quan hệ giữa các tài liệu.

## Cấu trúc phân cấp thường dùng

Một cấu trúc phổ biến gồm các tầng từ định hướng đến thực thi:

1. **Nguyên tắc hoặc chính sách cấp cao (policy):** nêu cam kết, mục tiêu, phạm vi, nguyên tắc và trách nhiệm mà tổ chức bắt buộc phải tuân theo.
2. **Tiêu chuẩn (standard):** chuyển chính sách thành các yêu cầu cụ thể, thống nhất và có thể kiểm tra.
3. **Quy trình (procedure):** mô tả trình tự công việc, vai trò, điểm phê duyệt, đầu vào và đầu ra để đáp ứng yêu cầu.
4. **Hướng dẫn (guideline/work instruction):** giải thích phương pháp hoặc thao tác được khuyến nghị, thường hỗ trợ người thực hiện áp dụng tiêu chuẩn và quy trình.
5. **Đường cơ sở (baseline) và cấu hình chuẩn:** xác định tập yêu cầu tối thiểu hoặc cấu hình kỹ thuật được chấp thuận cho một loại hệ thống hay môi trường.

Một số tổ chức đặt nguyên tắc cấp cao hoặc chiến lược an toàn thông tin phía trên chính sách; một số khác coi chính sách là tài liệu định hướng cao nhất. Biểu mẫu, danh sách kiểm tra, bản ghi và mẫu báo cáo thường là tài liệu hỗ trợ thực thi, không nhất thiết là một tầng quy phạm riêng. Cấu trúc cần được mô tả trong quy định quản lý tài liệu để người dùng biết tài liệu nào có hiệu lực và tài liệu nào chỉ mang tính hướng dẫn.

```mermaid
flowchart TD
    A[Định hướng và cam kết của lãnh đạo] --> B[Chính sách: điều gì bắt buộc và vì sao]
    B --> C[Tiêu chuẩn: yêu cầu cụ thể phải đạt]
    C --> D[Quy trình: ai làm gì, khi nào và theo bước nào]
    D --> E[Hướng dẫn: cách thực hiện được khuyến nghị]
    C --> F[Baseline: cấu hình hoặc mức tối thiểu được duyệt]
    E --> G[Hồ sơ và bằng chứng thực hiện]
    F --> G
```

Sơ đồ thể hiện một cách tổ chức phổ biến. Trong thực tế, một tiêu chuẩn có thể được thực hiện bởi nhiều quy trình; một quy trình có thể tham chiếu nhiều tiêu chuẩn; baseline có thể được tạo trực tiếp từ một hoặc nhiều tiêu chuẩn. Tài liệu hỗ trợ không được làm thay đổi hoặc hạ thấp yêu cầu bắt buộc ở tầng cao hơn.

## Chính sách: định hướng và yêu cầu bắt buộc

Chính sách an toàn thông tin là tuyên bố chính thức của tổ chức về mục tiêu, nguyên tắc và yêu cầu quản lý an toàn thông tin. Chính sách thể hiện cam kết của lãnh đạo và tạo căn cứ để xây dựng tiêu chuẩn, quy trình cũng như phân bổ nguồn lực.

Một chính sách tổng thể thường có các thành phần:

- **Mục đích:** vấn đề hoặc kết quả mà chính sách hướng đến.
- **Phạm vi:** đơn vị, nhân sự, hệ thống, dữ liệu, địa điểm và bên thứ ba thuộc phạm vi áp dụng.
- **Nguyên tắc và yêu cầu:** các quy tắc bắt buộc ở mức tổ chức, chẳng hạn bảo vệ dữ liệu theo phân loại, cấp quyền theo nhu cầu công việc và báo cáo sự cố kịp thời.
- **Vai trò và trách nhiệm:** cơ quan phê duyệt, chủ sở hữu chính sách, người triển khai, người giám sát và các đối tượng phải tuân thủ.
- **Ngoại lệ:** nguyên tắc đề xuất, đánh giá, phê duyệt, ghi nhận thời hạn và rà soát ngoại lệ.
- **Tuân thủ và xử lý vi phạm:** cách theo dõi, báo cáo sai lệch và xử lý theo quy định nội bộ cùng nghĩa vụ áp dụng.
- **Quản lý tài liệu:** chủ sở hữu, phiên bản, ngày hiệu lực, chu kỳ rà soát và tài liệu liên quan.

Chính sách nên đủ ổn định để định hướng lâu dài và đủ rõ để người đọc hiểu nghĩa vụ. Các giá trị thay đổi thường xuyên như phiên bản hệ điều hành, danh sách thuật toán được phép hoặc thời hạn vá theo mức độ nghiêm trọng thường phù hợp hơn với tiêu chuẩn hoặc baseline. Việc đặt chi tiết kỹ thuật biến động vào chính sách có thể khiến mỗi thay đổi vận hành phải đi qua quy trình phê duyệt cấp cao không cần thiết.

Chính sách có thể được ban hành dưới dạng một chính sách tổng thể cùng các chính sách chuyên đề, ví dụ quản lý truy cập, phân loại và xử lý dữ liệu, sử dụng thiết bị, mã hóa, quản lý nhà cung cấp và ứng phó sự cố. Cần xác định chính sách chuyên đề nào bổ sung, cụ thể hóa hoặc thay thế phần nào của chính sách tổng thể để tránh nhiều văn bản cùng điều chỉnh một vấn đề theo cách khác nhau.

## Tiêu chuẩn: yêu cầu có thể kiểm tra

Tiêu chuẩn an toàn thông tin (security standard) cụ thể hóa chính sách thành yêu cầu thống nhất. Tiêu chuẩn thường dùng ngôn ngữ bắt buộc như “phải” hoặc “không được”, nêu phạm vi, điều kiện áp dụng và tiêu chí xác minh.

Ví dụ, chính sách quản lý truy cập có thể yêu cầu quyền truy cập phải phù hợp với nhiệm vụ và được rà soát định kỳ. Tiêu chuẩn quản lý truy cập có thể quy định:

- tài khoản cá nhân phải gắn với một định danh duy nhất;
- xác thực đa yếu tố phải được áp dụng cho các nhóm truy cập hoặc hệ thống đã xác định;
- quyền đặc quyền phải được phê duyệt, giới hạn thời gian và ghi nhận hoạt động;
- quyền truy cập phải được rà soát theo chu kỳ đã quy định và khi thay đổi vai trò;
- tài khoản không còn nhu cầu sử dụng phải bị vô hiệu hóa trong thời hạn xác định.

Yêu cầu trong tiêu chuẩn cần có căn cứ và khả năng kiểm tra. Nếu quy định một thời hạn, cần xác định điểm bắt đầu tính thời hạn, đối tượng áp dụng, cách xử lý ngoại lệ và nguồn bằng chứng. Các yêu cầu cần cân bằng giữa mức bảo vệ, rủi ro, nghĩa vụ và khả năng vận hành.

Tiêu chuẩn có thể được tổ chức theo chủ đề hoặc theo công nghệ. Ví dụ, một tiêu chuẩn bảo vệ dữ liệu có thể áp dụng cho nhiều nền tảng; một tiêu chuẩn cấu hình máy chủ có thể chia thành các phần cho Windows, Linux, cơ sở dữ liệu và môi trường đám mây. Cần quản lý phiên bản để người vận hành biết yêu cầu nào đang có hiệu lực.

## Quy trình: chuyển yêu cầu thành công việc

Quy trình (procedure) mô tả cách một hoạt động được thực hiện trong thực tế. Quy trình nên chỉ rõ:

- điều kiện bắt đầu và phạm vi xử lý;
- vai trò thực hiện, phê duyệt, tham vấn và nhận thông tin;
- đầu vào cần có, chẳng hạn yêu cầu cấp quyền hoặc cảnh báo sự cố;
- các bước thực hiện, điểm kiểm tra và điều kiện chuyển cấp;
- đầu ra và hồ sơ phải lưu;
- thời hạn, tần suất và cách xử lý khi quy trình không hoàn thành.

Ví dụ, quy trình cấp quyền có thể gồm tiếp nhận yêu cầu, xác minh người yêu cầu, xác nhận chủ sở hữu dữ liệu hoặc ứng dụng, kiểm tra phân tách nhiệm vụ, phê duyệt, cấu hình quyền, thông báo kết quả và lưu hồ sơ. Quy trình thu hồi quyền cần xác định sự kiện kích hoạt, thời hạn thực hiện, cách xử lý tài khoản đặc quyền và kiểm tra quyền trên các hệ thống phụ thuộc.

Quy trình cần mô tả đủ để người có năng lực phù hợp thực hiện nhất quán, nhưng không nên trở thành bản sao của hướng dẫn thao tác chi tiết cho mọi công cụ. Các bước phụ thuộc vào giao diện phần mềm hoặc phiên bản cụ thể có thể đặt trong hướng dẫn công việc liên quan.

## Hướng dẫn và baseline: hỗ trợ áp dụng

**Hướng dẫn (guideline)** giải thích cách tiếp cận hoặc khuyến nghị thực hành tốt. Hướng dẫn thường linh hoạt hơn tiêu chuẩn và giúp người dùng lựa chọn cách triển khai phù hợp trong bối cảnh cụ thể. Nếu một nội dung trong hướng dẫn thực chất là nghĩa vụ bắt buộc, cần đưa nghĩa vụ đó vào chính sách, tiêu chuẩn hoặc quy trình có thẩm quyền phù hợp; không nên để người đọc đoán xem khuyến nghị nào là bắt buộc.

**Hướng dẫn công việc (work instruction)** thường cung cấp các bước thao tác cụ thể cho một vai trò hoặc công cụ. Ví dụ: cách cấu hình xác thực đa yếu tố, cách xuất báo cáo quyền, cách kiểm tra log hoặc cách khởi chạy bài kiểm thử khôi phục.

**Baseline** là tập cấu hình hoặc yêu cầu tối thiểu được tổ chức phê duyệt cho một nhóm tài sản. Ví dụ, baseline máy chủ có thể xác định dịch vụ cần tắt, cấu hình ghi log, cơ chế xác thực, yêu cầu mã hóa, thiết lập tường lửa và cách quản lý bản vá. Baseline cần có phạm vi hệ điều hành, phiên bản, môi trường, chủ sở hữu và cách xử lý cấu hình không phù hợp.

Baseline không phải lúc nào cũng là một tầng riêng trong sơ đồ tài liệu. Nó có thể là một dạng tiêu chuẩn kỹ thuật hoặc phụ lục cấu hình. Điều quan trọng là liên kết nó với chính sách, tiêu chuẩn gốc, quy trình triển khai và bằng chứng xác nhận cấu hình.

## Ví dụ liên kết các tầng: bảo vệ dữ liệu

Giả sử tổ chức cần bảo vệ dữ liệu khách hàng trên hệ thống nghiệp vụ và môi trường phân tích.

| Tầng tài liệu | Nội dung ví dụ |
|---|---|
| Chính sách | Dữ liệu phải được phân loại và bảo vệ phù hợp với mức độ nhạy cảm, nghĩa vụ và mục đích sử dụng |
| Tiêu chuẩn | Dữ liệu nhạy cảm phải được mã hóa khi truyền; quyền truy cập phải theo vai trò; việc xuất dữ liệu phải được kiểm soát và ghi nhận |
| Quy trình | Cách yêu cầu quyền, phê duyệt xuất dữ liệu, chia sẻ cho bên thứ ba, lưu giữ và xóa dữ liệu |
| Hướng dẫn | Cách sử dụng công cụ mã hóa, cách chia sẻ tệp an toàn và cách xử lý dữ liệu trong môi trường thử nghiệm |
| Baseline | Cấu hình mã hóa, logging, quyền mặc định và thiết lập lưu trữ cho nền tảng được phê duyệt |
| Bằng chứng | Danh mục phân loại, hồ sơ phê duyệt, cấu hình, nhật ký truy cập, kết quả rà soát và hồ sơ xóa |

Chuỗi này giúp người đánh giá truy xuất từ cam kết cấp cao đến hoạt động thực tế. Nếu dữ liệu bị xuất trái phép, tổ chức có thể xác định yêu cầu nào bị vi phạm, quy trình nào không hoạt động, ai là chủ sở hữu, bằng chứng nào còn thiếu và rủi ro cần xử lý.

## Thiết kế quan hệ và thứ tự ưu tiên giữa tài liệu

Khi xây dựng hệ thống tài liệu, tổ chức cần quy định thứ tự ưu tiên nếu phát hiện nội dung mâu thuẫn. Thông thường, yêu cầu pháp lý và hợp đồng áp dụng cần được xem xét theo phạm vi và hiệu lực; chính sách cấp tổ chức đặt yêu cầu chung; tài liệu chuyên đề và tiêu chuẩn cụ thể hóa yêu cầu; quy trình và hướng dẫn mô tả cách thực hiện. Tuy nhiên, không nên suy ra rằng tài liệu cấp dưới có thể tự ý tạo ngoại lệ cho nghĩa vụ cấp trên.

Nếu hai yêu cầu mâu thuẫn, người phát hiện cần ghi nhận xung đột và chuyển đến chủ sở hữu tài liệu hoặc bộ phận có thẩm quyền để đánh giá. Cần xác định nguồn yêu cầu, phạm vi, hiệu lực, mức độ bắt buộc và tác động rủi ro. Trong thời gian xử lý, áp dụng biện pháp tạm thời phù hợp để tránh làm suy giảm mức bảo vệ. Kết quả phải được phê duyệt và cập nhật đồng bộ ở các tài liệu liên quan.

Mỗi tài liệu nên có mã định danh, tên, chủ sở hữu, người phê duyệt, phiên bản, trạng thái, ngày hiệu lực, ngày rà soát tiếp theo, phạm vi áp dụng và liên kết tới tài liệu liên quan. Có thể duy trì một danh mục tài liệu (document register) để người dùng tìm đúng phiên bản hiện hành và nhận biết tài liệu đã bị thay thế.

## Vòng đời quản lý chính sách và tài liệu

Quản lý tài liệu là một quy trình liên tục, gồm các bước:

1. **Xác định nhu cầu:** xuất phát từ mục tiêu kinh doanh, đánh giá rủi ro, nghĩa vụ, phát hiện kiểm toán, sự cố hoặc thay đổi công nghệ.
2. **Soạn thảo:** xác định mục đích, phạm vi, thuật ngữ, yêu cầu, vai trò và tài liệu liên quan. Tham vấn các đơn vị sẽ chịu trách nhiệm thực hiện.
3. **Rà soát:** kiểm tra tính nhất quán với chính sách cấp trên, nghĩa vụ áp dụng, kiến trúc, khả năng vận hành và các tài liệu hiện hành.
4. **Phê duyệt:** gửi đúng cấp có thẩm quyền theo loại tài liệu và mức ảnh hưởng. Lưu bằng chứng phê duyệt.
5. **Ban hành và truyền đạt:** công bố phiên bản có hiệu lực, thông báo thay đổi, hướng dẫn người dùng và yêu cầu xác nhận hoặc đào tạo khi cần.
6. **Triển khai và giám sát:** đưa yêu cầu vào quy trình, công cụ, hợp đồng và kiểm soát; theo dõi mức áp dụng và các ngoại lệ.
7. **Rà soát và cập nhật:** đánh giá định kỳ hoặc khi có sự kiện kích hoạt; quản lý phiên bản cũ và thông báo thay đổi.

```mermaid
flowchart TD
    A[Nhu cầu từ mục tiêu, rủi ro hoặc thay đổi] --> B[Soạn thảo và tham vấn]
    B --> C[Rà soát tính nhất quán và khả thi]
    C --> D[Phê duyệt đúng thẩm quyền]
    D --> E[Ban hành và truyền đạt]
    E --> F[Triển khai, giám sát và lưu bằng chứng]
    F --> G[Rà soát định kỳ hoặc theo sự kiện]
    G -->|Cần cập nhật| B
    G -->|Còn phù hợp| F
```

Chu kỳ rà soát nên dựa trên mức độ quan trọng, tốc độ thay đổi và yêu cầu áp dụng. Một chính sách tổng thể có thể được rà soát theo chu kỳ dài hơn tiêu chuẩn kỹ thuật hoặc baseline. Dù chu kỳ định kỳ chưa đến, tài liệu vẫn cần được xem xét khi có sự cố nghiêm trọng, thay đổi nghĩa vụ, thay đổi mô hình dịch vụ, phát hiện kiểm toán hoặc thay đổi lớn về kiến trúc.

## Quyền phê duyệt và chủ sở hữu tài liệu

Phê duyệt cần phù hợp với tác động và thẩm quyền. Cơ quan quản trị hoặc lãnh đạo cấp cao thường phê duyệt chính sách cấp tổ chức hoặc giám sát việc phê duyệt theo ủy quyền. Lãnh đạo chức năng có thể phê duyệt tiêu chuẩn, quy trình và hướng dẫn thuộc phạm vi được giao. Chủ sở hữu tài liệu chịu trách nhiệm duy trì nội dung, điều phối rà soát và bảo đảm thay đổi được truyền đạt.

Một cách phân công tham khảo:

- **Lãnh đạo/cơ quan quản trị:** phê duyệt định hướng, cam kết và chính sách trọng yếu; yêu cầu báo cáo về mức tuân thủ.
- **Lãnh đạo an toàn thông tin:** bảo trợ hoặc làm chủ sở hữu chuyên môn cho chính sách an toàn thông tin; đề xuất yêu cầu và theo dõi việc triển khai.
- **Chủ sở hữu nghiệp vụ và hệ thống:** tham gia xây dựng, xác nhận tính khả thi và chịu trách nhiệm triển khai trong phạm vi quản lý.
- **Pháp chế và tuân thủ:** rà soát nghĩa vụ pháp lý, hợp đồng và yêu cầu có liên quan.
- **Nhân sự, công nghệ, mua sắm và các chức năng hỗ trợ:** bảo đảm nội dung phù hợp với quy trình và hoạt động chuyên môn.
- **Kiểm toán nội bộ:** đánh giá độc lập về governance, mức triển khai và hiệu lực; không thay chủ sở hữu tài liệu hoặc người phê duyệt.

Tổ chức cần quy định rõ ai có quyền ban hành, sửa đổi, tạm dừng hoặc thu hồi từng loại tài liệu. Không nên để người soạn tự phê duyệt một tài liệu có ảnh hưởng rộng nếu chính sách yêu cầu rà soát độc lập hoặc phê duyệt cấp cao.

## Ngoại lệ và chấp nhận rủi ro

Không phải hệ thống nào cũng có thể đáp ứng mọi yêu cầu ngay lập tức. Tuy nhiên, ngoại lệ phải được quản lý như một quyết định rủi ro có kiểm soát, không phải một cách bỏ qua tiêu chuẩn.

Một yêu cầu ngoại lệ nên nêu:

- tài liệu, điều khoản và hệ thống hoặc hoạt động bị ảnh hưởng;
- lý do không thể đáp ứng và bằng chứng hỗ trợ;
- kịch bản rủi ro, khả năng, tác động và rủi ro còn lại;
- biện pháp bù trừ, phạm vi áp dụng và cách giám sát;
- chủ sở hữu rủi ro, người đề xuất, người thẩm định và người phê duyệt;
- thời hạn, ngày hết hiệu lực và điều kiện xem xét lại.

Người phê duyệt phải có thẩm quyền tương ứng với mức rủi ro. Ngoại lệ nên có thời hạn và được rà soát trước khi hết hạn; gia hạn cần đánh giá lại căn cứ và rủi ro. Nếu yêu cầu bắt nguồn từ pháp luật hoặc hợp đồng không cho phép ngoại lệ nội bộ, tổ chức không thể dùng phê duyệt nội bộ để miễn nghĩa vụ đó. Cần tìm phương án đáp ứng hoặc xử lý theo cơ chế hợp lệ với bên có thẩm quyền.

## Ánh xạ tài liệu với kiểm soát và bằng chứng

Để chứng minh hệ thống chính sách có hiệu lực, tổ chức nên duy trì ánh xạ giữa yêu cầu tài liệu và hoạt động kiểm soát. Một bảng ánh xạ có thể chứa:

| Trường | Nội dung |
|---|---|
| Mã yêu cầu | Mã duy nhất và điều khoản trong chính sách hoặc tiêu chuẩn |
| Nguồn | Nghĩa vụ, mục tiêu rủi ro hoặc cam kết tạo ra yêu cầu |
| Phạm vi | Đơn vị, dữ liệu, hệ thống hoặc nhà cung cấp áp dụng |
| Kiểm soát | Biện pháp cụ thể để đáp ứng yêu cầu |
| Chủ sở hữu | Người chịu trách nhiệm cuối cùng và người thực hiện |
| Bằng chứng | Hồ sơ, log, cấu hình, phê duyệt hoặc kết quả kiểm tra |
| Tần suất | Khi nào kiểm soát được thực hiện hoặc đánh giá |
| Trạng thái | Đạt, chưa đạt, ngoại lệ, đang khắc phục hoặc chưa áp dụng |

Ví dụ, yêu cầu “quyền truy cập phải được rà soát định kỳ” cần được liên kết với danh sách hệ thống trong phạm vi, người phê duyệt quyền, lịch rà soát, báo cáo kết quả, hồ sơ thu hồi và cách xử lý ngoại lệ. Một bản chính sách đã ký chỉ chứng minh chính sách được phê duyệt; nó không tự chứng minh người dùng đã được đào tạo hoặc kiểm soát đã được thực hiện.

Bằng chứng cần có nguồn gốc, thời điểm, phạm vi và quyền truy cập phù hợp. Tổ chức nên lưu phiên bản tài liệu có hiệu lực tại thời điểm kiểm soát được thực hiện để người đánh giá có thể xác định yêu cầu nào áp dụng lúc đó. Cần bảo vệ tính toàn vẹn và thời hạn lưu của hồ sơ theo nghĩa vụ liên quan.

## Đo mức độ áp dụng và hiệu quả

Không nên chỉ đo số lượng chính sách đã ban hành. Các chỉ số có thể gồm:

- tỷ lệ tài liệu có chủ sở hữu và người phê duyệt rõ ràng;
- tỷ lệ tài liệu được rà soát đúng hạn;
- tỷ lệ nhân sự thuộc phạm vi đã được truyền đạt hoặc đào tạo;
- tỷ lệ kiểm soát đáp ứng yêu cầu tiêu chuẩn;
- số lượng và tuổi của ngoại lệ đang hiệu lực;
- số phát hiện lặp lại do yêu cầu không rõ hoặc quy trình không khả thi;
- tỷ lệ hành động khắc phục hoàn tất và được xác minh hiệu lực.

Chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, tần suất và chủ sở hữu. Ví dụ, tỷ lệ nhân viên xác nhận đã đọc chính sách không chứng minh họ hiểu hoặc thực hiện đúng; cần kết hợp đào tạo, kiểm tra nhận thức và bằng chứng vận hành. Tỷ lệ tài liệu được rà soát đúng hạn cũng không bảo đảm nội dung phù hợp nếu việc rà soát chỉ mang tính hình thức.

## Những sai lầm thường gặp

- **Gộp mọi thứ vào một chính sách:** tài liệu trở nên dài, khó cập nhật và khó tìm yêu cầu cụ thể.
- **Dùng thuật ngữ không nhất quán:** người dùng không biết nội dung nào là bắt buộc và nội dung nào chỉ khuyến nghị.
- **Đưa cấu hình biến động vào chính sách cấp cao:** mỗi thay đổi kỹ thuật đều gây quy trình phê duyệt nặng nề.
- **Tạo tiêu chuẩn không đo được:** yêu cầu như “bảo mật tốt” không có phạm vi hoặc tiêu chí xác minh.
- **Quy trình không phản ánh thực tế:** tài liệu mô tả bước mà công cụ hoặc nhân sự hiện tại không thể thực hiện.
- **Thiếu chủ sở hữu và phiên bản:** không biết ai cập nhật hoặc đâu là bản đang có hiệu lực.
- **Ban hành nhưng không truyền đạt:** người chịu tác động không biết yêu cầu mới hoặc không hiểu trách nhiệm.
- **Ngoại lệ không có hạn:** sai lệch tạm thời trở thành trạng thái lâu dài và rủi ro không được xem xét lại.
- **Không liên kết với bằng chứng:** tổ chức có văn bản nhưng không thể chứng minh kiểm soát được vận hành.

## Tự kiểm tra hệ thống phân cấp chính sách

Khi rà soát hệ thống tài liệu an toàn thông tin, hãy xác nhận mỗi tài liệu có mục đích và phạm vi rõ; phân biệt được yêu cầu bắt buộc với khuyến nghị; có chủ sở hữu, người phê duyệt, phiên bản và ngày hiệu lực; tài liệu cấp dưới nhất quán với yêu cầu cấp trên; tiêu chuẩn có tiêu chí kiểm tra; quy trình có người thực hiện, điểm phê duyệt và đầu ra; ngoại lệ có đánh giá rủi ro, thẩm quyền và thời hạn; yêu cầu được ánh xạ tới kiểm soát và bằng chứng; và có cơ chế truyền đạt, đo lường, rà soát, cập nhật. Nếu người dùng không thể xác định tài liệu nào đang có hiệu lực hoặc phải làm gì để đáp ứng một yêu cầu, hệ thống phân cấp cần được làm rõ.
