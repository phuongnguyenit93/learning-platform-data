# Three lines model

Mô hình ba tuyến (Three Lines Model) là cách tổ chức vai trò và quan hệ giữa cơ quan quản trị, ban điều hành, các bộ phận quản lý rủi ro và kiểm toán nội bộ. Mô hình giúp tổ chức xác định ai trực tiếp tạo ra và vận hành dịch vụ, ai hỗ trợ và giám sát việc quản lý rủi ro, ai cung cấp đảm bảo độc lập cho cơ quan quản trị. Trong quản trị rủi ro an toàn thông tin, mô hình này làm rõ trách nhiệm đối với tài sản, chính sách, kiểm soát, sự cố và bằng chứng kiểm toán.

Mô hình ba tuyến thường được biết đến qua cách tiếp cận “ba tuyến phòng thủ”. Phiên bản Three Lines Model của Institute of Internal Auditors (IIA) nhấn mạnh hơn vào quản trị, sự phối hợp và khả năng tạo ra cũng như bảo vệ giá trị. Ba tuyến không nhất thiết tương ứng với ba phòng ban hoặc ba cấp bậc. Đây là cách phân biệt các vai trò và trách nhiệm; một tổ chức nhỏ có thể bố trí nhiều vai trò trong cùng một bộ phận, miễn là quyền hạn, trách nhiệm và tính độc lập cần thiết vẫn được bảo đảm.

## Mô hình ba tuyến giải quyết vấn đề gì?

Rủi ro an toàn thông tin phát sinh trong hoạt động hằng ngày: nhân viên sử dụng dữ liệu, nhóm phát triển thay đổi phần mềm, bộ phận vận hành cấu hình hạ tầng, nhà cung cấp xử lý thông tin và lãnh đạo quyết định mức rủi ro có thể chấp nhận. Nếu trách nhiệm không rõ, các nhóm có thể cho rằng bộ phận an toàn thông tin chịu trách nhiệm cho mọi rủi ro. Khi đó, chủ sở hữu nghiệp vụ ít quan tâm đến kiểm soát, bộ phận giám sát thiếu quyền tiếp cận và kiểm toán nội bộ có thể bị kéo vào công việc vận hành.

Mô hình ba tuyến giúp trả lời ba câu hỏi:

1. **Ai sở hữu và quản lý rủi ro trong hoạt động?** Các nhà quản lý và chủ sở hữu quy trình chịu trách nhiệm về rủi ro phát sinh từ hoạt động họ quản lý.
2. **Ai hỗ trợ, theo dõi và thách thức việc quản lý rủi ro?** Các vai trò tuyến thứ hai cung cấp chuyên môn, khuôn khổ, giám sát và phản biện để giúp quản lý thực hiện trách nhiệm.
3. **Ai đánh giá độc lập cách tổ chức quản trị và quản lý rủi ro?** Kiểm toán nội bộ cung cấp đảm bảo và tư vấn khách quan cho cơ quan quản trị và ban điều hành theo phạm vi được giao.

Mô hình còn giúp lãnh đạo xác định luồng thông tin và cơ chế báo cáo. Rủi ro vượt ngưỡng cần được đưa đến người có quyền quyết định; phát hiện kiểm soát phải có chủ sở hữu và thời hạn xử lý; kết quả giám sát và kiểm toán cần được theo dõi đến khi khắc phục được xác minh.

## Tổng thể mô hình

Three Lines Model của IIA mô tả ba nhóm vai trò chính cùng với cơ quan quản trị và các nhà cung cấp đảm bảo bên ngoài:

- **Cơ quan quản trị (governing body):** chịu trách nhiệm giám sát tổ chức, xác lập kỳ vọng và bảo đảm cơ chế quản trị phù hợp. Tùy loại hình tổ chức, vai trò này có thể do hội đồng quản trị, hội đồng thành viên hoặc cơ quan tương đương đảm nhiệm.
- **Ban điều hành và các vai trò quản lý:** chịu trách nhiệm đạt mục tiêu, cung cấp dịch vụ và quản lý rủi ro. Trong nhóm này có vai trò tuyến thứ nhất và tuyến thứ hai.
- **Kiểm toán nội bộ:** thực hiện vai trò tuyến thứ ba, cung cấp đảm bảo và tư vấn độc lập, khách quan về quản trị, quản lý rủi ro và kiểm soát.
- **Nhà cung cấp đảm bảo bên ngoài:** như kiểm toán độc lập, tổ chức đánh giá chứng nhận hoặc cơ quan đánh giá chuyên ngành, có thể bổ sung góc nhìn và kết quả đảm bảo theo phạm vi của họ.

```mermaid
flowchart TB
    G[ Cơ quan quản trị ]
    M[ Ban điều hành và quản lý ]
    subgraph L1[ Tuyến thứ nhất ]
      A[Chủ sở hữu nghiệp vụ, sản phẩm, hệ thống và vận hành]
    end
    subgraph L2[ Tuyến thứ hai ]
      B[Quản lý rủi ro, tuân thủ, an toàn thông tin và chuyên môn kiểm soát]
    end
    subgraph L3[ Tuyến thứ ba ]
      C[Kiểm toán nội bộ độc lập]
    end
    E[Đảm bảo bên ngoài]
    G --> M
    M --> A
    M --> B
    A <--> B
    C --> G
    C --> M
    E --> G
    E --> M
```

Sơ đồ thể hiện quan hệ khái quát. Trên thực tế, các tuyến cần trao đổi thông tin và phối hợp. Tuyến thứ ba có thể báo cáo chức năng cho cơ quan quản trị hoặc ủy ban kiểm toán để duy trì tính độc lập; cơ chế báo cáo hành chính có thể khác tùy tổ chức. Nhà cung cấp đảm bảo bên ngoài không tự động trở thành “tuyến thứ tư” trong mô hình.

## Cơ quan quản trị: định hướng và giám sát

Cơ quan quản trị chịu trách nhiệm giám sát việc tổ chức thực hiện mục tiêu và quản lý rủi ro. Đối với an toàn thông tin, cơ quan này thường:

- xác định kỳ vọng về hành vi, đạo đức và trách nhiệm giải trình;
- phê duyệt hoặc giám sát khẩu vị rủi ro và các giới hạn rủi ro quan trọng;
- giám sát chiến lược, chính sách và mức đầu tư bảo mật;
- yêu cầu ban điều hành cung cấp thông tin về rủi ro trọng yếu, sự cố, điểm yếu và kế hoạch xử lý;
- xem xét liệu nguồn lực, năng lực và cơ chế quản trị có đủ để bảo vệ mục tiêu;
- giám sát tính độc lập, phạm vi và hiệu quả của kiểm toán nội bộ.

Cơ quan quản trị không cần trực tiếp cấu hình hệ thống hay xử lý từng cảnh báo. Vai trò của cơ quan này là đặt kỳ vọng, giám sát kết quả và yêu cầu giải trình khi rủi ro vượt giới hạn hoặc trách nhiệm không được thực hiện.

Ban điều hành chuyển định hướng thành mục tiêu, chính sách, nguồn lực và hoạt động cụ thể. Ban điều hành chịu trách nhiệm cuối cùng về việc quản lý rủi ro trong phạm vi được giao, bao gồm việc thiết kế vai trò tuyến thứ nhất và thứ hai, duy trì kiểm soát và xử lý vấn đề được báo cáo.

## Tuyến thứ nhất: trực tiếp vận hành và quản lý rủi ro

Tuyến thứ nhất gồm những vai trò gắn với việc cung cấp sản phẩm, dịch vụ và vận hành quy trình. Họ làm việc trực tiếp với tài sản, dữ liệu, hệ thống, khách hàng và nhà cung cấp nên thường ở vị trí nhận biết thay đổi và rủi ro sớm nhất.

Trong an toàn thông tin, tuyến thứ nhất có thể gồm chủ sở hữu dữ liệu, chủ sở hữu ứng dụng, quản lý sản phẩm, đội phát triển, vận hành hạ tầng, nhân sự, tài chính, mua sắm và nhân viên sử dụng hệ thống. Trách nhiệm cụ thể tùy theo hoạt động, nhưng thường bao gồm:

- nhận diện tài sản, dữ liệu và quy trình thuộc phạm vi quản lý;
- hiểu các yêu cầu bảo mật, nghĩa vụ tuân thủ và mức rủi ro được giao;
- thiết kế và vận hành kiểm soát trong quy trình hằng ngày;
- quản lý quyền truy cập, thay đổi, cấu hình, sao lưu và nhà cung cấp theo chính sách;
- theo dõi chỉ số, phát hiện sai lệch và báo cáo sự cố hoặc rủi ro mới;
- thực hiện khắc phục và cung cấp bằng chứng cho việc kiểm tra.

Ví dụ, chủ sở hữu một ứng dụng xử lý dữ liệu khách hàng cần xác định mức phân loại dữ liệu, phê duyệt quyền truy cập nghiệp vụ, xác nhận yêu cầu sao lưu, theo dõi lỗi bảo mật và bảo đảm các phát hiện được xử lý. Bộ phận an toàn thông tin có thể cung cấp tiêu chuẩn và tư vấn, nhưng chủ sở hữu ứng dụng vẫn chịu trách nhiệm quản lý rủi ro trong dịch vụ của mình.

Điểm cốt lõi là trách nhiệm rủi ro gắn với hoạt động. Nếu tuyến thứ nhất chuyển toàn bộ trách nhiệm cho bộ phận an toàn thông tin hoặc tuân thủ, kiểm soát dễ trở thành hoạt động hình thức và không được tích hợp vào quyết định vận hành.

## Tuyến thứ hai: chuyên môn, hỗ trợ, giám sát và phản biện

Tuyến thứ hai gồm các vai trò chuyên môn giúp xây dựng khuôn khổ quản lý rủi ro, hướng dẫn tuyến thứ nhất, theo dõi việc tuân thủ và thách thức những giả định hoặc quyết định chưa phù hợp. Tuyến thứ hai thường nằm trong ban điều hành và có thể bao gồm quản lý rủi ro doanh nghiệp, tuân thủ, pháp chế, an toàn thông tin, bảo vệ dữ liệu, quản lý chất lượng hoặc các chức năng kiểm soát chuyên môn.

Trong quản trị rủi ro an toàn thông tin, tuyến thứ hai có thể:

- xây dựng chính sách, tiêu chuẩn, phương pháp đánh giá và tiêu chí chấp nhận rủi ro;
- tư vấn về thiết kế kiểm soát, kiến trúc an toàn, phân loại dữ liệu và quản lý nhà cung cấp;
- theo dõi các chỉ số rủi ro, mức tuân thủ và xu hướng phát hiện trên nhiều đơn vị;
- kiểm tra hoặc thách thức đánh giá rủi ro, kế hoạch xử lý và đề xuất chấp nhận rủi ro;
- tổng hợp báo cáo cho ban điều hành và cơ quan quản trị;
- hỗ trợ đào tạo, nâng cao nhận thức và điều phối xử lý các vấn đề liên đơn vị.

Ví dụ, nhóm an toàn thông tin có thể ban hành chuẩn cấu hình máy chủ, định nghĩa yêu cầu xác thực đa yếu tố, cung cấp công cụ đánh giá rủi ro và giám sát tỷ lệ áp dụng. Khi một hệ thống không đáp ứng chuẩn, nhóm này thông báo khoảng trống, đánh giá tác động và yêu cầu chủ sở hữu hệ thống đưa ra kế hoạch khắc phục hoặc trình chấp nhận rủi ro đúng thẩm quyền.

Tuyến thứ hai không thay thế tuyến thứ nhất trong việc sở hữu rủi ro. Việc nhóm an toàn thông tin theo dõi một kiểm soát không có nghĩa nhóm đó chịu trách nhiệm vận hành kiểm soát trong mọi hệ thống. Vai trò tư vấn, thiết lập chuẩn và giám sát cần được phân biệt với vai trò trực tiếp phê duyệt quyền, cấu hình hệ thống hoặc vận hành dịch vụ.

Trong một số tổ chức, một bộ phận có thể vừa thực hiện hoạt động vận hành vừa có nhiệm vụ giám sát chuyên môn. Khi đó, cần phân định hoạt động, quyền quyết định và cơ chế kiểm tra để tránh tự đánh giá công việc của chính mình. Mức độ tách biệt cần tương xứng với quy mô, độ phức tạp và rủi ro.

## Tuyến thứ ba: kiểm toán nội bộ độc lập

Tuyến thứ ba là kiểm toán nội bộ. Chức năng này cung cấp đảm bảo và tư vấn độc lập, khách quan về mức độ phù hợp và hiệu lực của quản trị, quản lý rủi ro và kiểm soát. Kiểm toán nội bộ đánh giá cách cơ quan quản trị, ban điều hành và các tuyến thực hiện trách nhiệm; đồng thời đưa ra khuyến nghị nhằm cải thiện tổ chức.

Trong phạm vi an toàn thông tin, kiểm toán nội bộ có thể đánh giá:

- việc phê duyệt và triển khai chiến lược, chính sách an toàn thông tin;
- cách tổ chức nhận diện tài sản, đánh giá rủi ro và theo dõi rủi ro còn lại;
- thiết kế và hiệu lực vận hành của kiểm soát truy cập, quản lý thay đổi, logging, sao lưu và ứng phó sự cố;
- trách nhiệm của chủ sở hữu hệ thống và hiệu quả giám sát của tuyến thứ hai;
- quản lý nhà cung cấp, phạm vi dùng chung và bằng chứng tuân thủ;
- quy trình báo cáo, chấp nhận rủi ro và theo dõi khắc phục phát hiện.

Kiểm toán nội bộ cần có quyền tiếp cận thông tin, con người và hệ thống phù hợp với nhiệm vụ; có năng lực chuyên môn; và được bảo vệ khỏi sự can thiệp không phù hợp. Cơ chế báo cáo chức năng cho cơ quan quản trị hoặc ủy ban kiểm toán giúp bảo đảm kiểm toán nội bộ có thể nêu phát hiện nhạy cảm, kể cả khi phát hiện liên quan đến lãnh đạo hoặc bộ phận quản lý.

Kiểm toán viên có thể đưa ra khuyến nghị, tư vấn về thiết kế quản trị hoặc trao đổi sớm về rủi ro. Tuy nhiên, nếu kiểm toán nội bộ trực tiếp sở hữu rủi ro, phê duyệt kiểm soát hoặc vận hành hoạt động mà sau này họ phải kiểm toán, tính khách quan sẽ bị suy giảm. Nếu có vai trò tư vấn ảnh hưởng đến tính độc lập, tổ chức cần đánh giá và áp dụng biện pháp bảo vệ phù hợp; trách nhiệm quản lý vẫn thuộc ban điều hành.

## Phối hợp giữa các tuyến

Ba tuyến hoạt động hiệu quả khi chia sẻ thông tin và phối hợp quanh mục tiêu chung. Tuyến thứ nhất cung cấp dữ liệu vận hành và xử lý rủi ro; tuyến thứ hai tổng hợp, hướng dẫn, giám sát và phản biện; tuyến thứ ba sử dụng thông tin đó để lập kế hoạch đảm bảo dựa trên rủi ro và đánh giá độc lập. Cơ quan quản trị giám sát toàn bộ cơ chế.

Phối hợp tốt cần có:

1. **Ngôn ngữ và tiêu chí chung:** thống nhất định nghĩa rủi ro, mức độ nghiêm trọng, khẩu vị, trạng thái kiểm soát và tiêu chí đóng phát hiện.
2. **Luồng báo cáo rõ ràng:** xác định sự kiện nào phải báo cáo, ai nhận, thời hạn, định dạng và cơ chế chuyển cấp khi không được xử lý.
3. **Nguồn thông tin có thể truy xuất:** duy trì hồ sơ rủi ro, danh mục tài sản, chính sách, bằng chứng kiểm soát, sự cố và phát hiện kiểm toán.
4. **Kế hoạch đảm bảo phối hợp:** khi phù hợp, các chức năng giám sát và kiểm toán có thể trao đổi phạm vi, lịch và kết quả để giảm trùng lặp, nhưng kiểm toán nội bộ phải tự xác định phạm vi và kết luận độc lập.
5. **Theo dõi đến khi hoàn tất:** phát hiện cần có chủ sở hữu, thời hạn, hành động, bằng chứng và người xác nhận hiệu lực sau khắc phục.

```mermaid
flowchart TD
    A[Tuyến thứ nhất: phát hiện và quản lý rủi ro trong hoạt động] --> B[Báo cáo rủi ro, chỉ số và bằng chứng]
    B --> C[Tuyến thứ hai: hướng dẫn, giám sát và phản biện]
    C --> D[Ban điều hành: quyết định và xử lý vấn đề vượt ngưỡng]
    D --> E[Cơ quan quản trị: giám sát và yêu cầu giải trình]
    F[Tuyến thứ ba: kiểm toán nội bộ độc lập] --> E
    F --> D
    C <--> A
    F -. đánh giá độc lập .-> A
    F -. đánh giá độc lập .-> C
```

Thông tin cần đi theo cả chiều báo cáo và chiều phản hồi. Khi tuyến thứ hai phát hiện tỷ lệ bản vá thấp, chủ sở hữu hệ thống cần giải thích nguyên nhân và kế hoạch xử lý. Khi kiểm toán nội bộ phát hiện cơ chế chấp nhận rủi ro không có bằng chứng phê duyệt, ban điều hành cần xác định trách nhiệm và khắc phục quy trình. Nếu rủi ro vượt khẩu vị, vấn đề cần được chuyển cấp theo quy định governance.

## Ví dụ: quản lý quyền truy cập vào hệ thống khách hàng

Một doanh nghiệp có hệ thống CRM chứa thông tin khách hàng. Quyền truy cập được cấp cho nhân viên bán hàng, chăm sóc khách hàng, quản trị viên và nhà cung cấp hỗ trợ kỹ thuật.

**Tuyến thứ nhất:** chủ sở hữu CRM xác định vai trò nghiệp vụ và phê duyệt quyền; quản lý nhân sự thông báo nhân viên mới, chuyển vị trí hoặc nghỉ việc; đội vận hành cấu hình tài khoản, thu hồi quyền và theo dõi nhật ký. Các nhóm này chịu trách nhiệm thực hiện kiểm soát trong phạm vi hoạt động của mình.

**Tuyến thứ hai:** nhóm an toàn thông tin xác định tiêu chuẩn xác thực, yêu cầu quyền tối thiểu, quản lý tài khoản đặc quyền và tần suất rà soát. Nhóm giám sát theo dõi ngoại lệ, kiểm tra mẫu quyền truy cập, thách thức các tài khoản không có chủ sở hữu và báo cáo xu hướng cho ban điều hành.

**Tuyến thứ ba:** kiểm toán nội bộ chọn mẫu hồ sơ cấp quyền, đối chiếu với vai trò nhân sự, kiểm tra việc thu hồi quyền và đánh giá bằng chứng rà soát định kỳ. Kiểm toán xem xét liệu thiết kế kiểm soát có phù hợp và kiểm soát có hoạt động hiệu quả trong phạm vi kiểm toán hay không.

**Cơ quan quản trị và ban điều hành:** xác định mức rủi ro chấp nhận được, phê duyệt nguồn lực và giám sát các vấn đề trọng yếu. Nếu phát hiện tài khoản quản trị của nhà cung cấp vẫn còn hiệu lực sau khi hợp đồng kết thúc, ban điều hành phải yêu cầu xử lý, đánh giá khả năng truy cập trái phép và báo cáo nếu mức độ ảnh hưởng vượt ngưỡng.

Ví dụ cho thấy một kiểm soát có thể liên quan đến nhiều vai trò, nhưng mỗi vai trò đóng góp theo trách nhiệm riêng. Việc kiểm toán nội bộ kiểm tra hồ sơ không làm cho kiểm toán viên trở thành người phê duyệt hoặc vận hành quyền truy cập.

## Những sai lầm thường gặp

- **Xem ba tuyến là ba phòng ban cố định:** mô hình phân biệt vai trò và trách nhiệm; cấu trúc tổ chức có thể khác nhau.
- **Cho rằng tuyến thứ hai sở hữu mọi rủi ro:** chủ sở hữu nghiệp vụ và hệ thống ở tuyến thứ nhất vẫn chịu trách nhiệm quản lý rủi ro trong hoạt động.
- **Biến tuyến thứ hai thành bộ phận phê duyệt mọi thao tác:** kiểm soát quá tập trung có thể làm chậm vận hành và làm mờ trách nhiệm của người quản lý.
- **Để kiểm toán nội bộ vận hành kiểm soát:** việc tự kiểm toán công việc của mình làm suy giảm tính khách quan và độc lập.
- **Chỉ báo cáo khi có kiểm toán:** rủi ro, sự cố và sai lệch kiểm soát cần được theo dõi liên tục.
- **Không có cơ chế chuyển cấp:** vấn đề vượt khẩu vị có thể bị giữ ở cấp không đủ thẩm quyền.
- **Đánh giá độc lập chỉ dựa vào hồ sơ:** kiểm toán cần kiểm tra bằng chứng và khi cần xác minh hoạt động thực tế, không chỉ đọc chính sách.
- **Trùng lặp kiểm tra nhưng bỏ sót rủi ro:** thiếu phối hợp và chia sẻ kết quả có thể tạo nhiều báo cáo mà không cải thiện kiểm soát.

## Tự kiểm tra cách áp dụng mô hình ba tuyến

Khi rà soát mô hình quản trị an toàn thông tin, hãy kiểm tra xem cơ quan quản trị đã xác định kỳ vọng và khẩu vị rủi ro chưa; ban điều hành có chịu trách nhiệm tổ chức quản lý rủi ro và cung cấp nguồn lực không; tuyến thứ nhất có chủ sở hữu và vận hành kiểm soát trong công việc hằng ngày không; tuyến thứ hai có chuyên môn, quyền tiếp cận và cơ chế giám sát, phản biện phù hợp không; kiểm toán nội bộ có đủ độc lập, năng lực và quyền tiếp cận để cung cấp đảm bảo không; và các tuyến có luồng báo cáo, phối hợp, chuyển cấp và theo dõi khắc phục rõ ràng không. Nếu một hoạt động chưa có chủ sở hữu hoặc kiểm toán nội bộ phải tự kiểm tra công việc do mình vận hành, cần điều chỉnh trách nhiệm và cơ chế bảo vệ tính độc lập.
