# Chấp nhận residual risk

Chấp nhận rủi ro còn lại (residual risk acceptance) là quyết định có hiểu biết và được phê duyệt đúng thẩm quyền để tiếp tục hoạt động trong khi vẫn còn một mức rủi ro sau khi đã xem xét các kiểm soát hiện có. Quyết định này xác nhận rằng người có trách nhiệm hiểu kịch bản, hậu quả có thể xảy ra, mức rủi ro còn lại, các giới hạn và điều kiện giám sát, rồi đồng ý duy trì rủi ro trong phạm vi được phép.

Chấp nhận residual risk không có nghĩa rủi ro đã biến mất, kiểm soát đã hoàn hảo hoặc tổ chức được miễn trách nhiệm nếu sự cố xảy ra. Đây là lựa chọn xử lý rủi ro có chủ đích, dựa trên bằng chứng, khẩu vị rủi ro, nghĩa vụ áp dụng, năng lực chịu đựng và thẩm quyền. Quyết định cần nêu rõ ai chấp nhận, chấp nhận rủi ro nào, trong phạm vi nào, đến khi nào và điều gì sẽ khiến quyết định phải được xem xét lại.

Trong module **SECURITY_GOVERNANCE_RISK**, chấp nhận residual risk kết nối kết quả nhận diện, đánh giá và xử lý rủi ro với trách nhiệm quản trị. Doanh nghiệp cần ghi nhận quyết định để chủ sở hữu rủi ro theo dõi, CISO và chức năng GRC giám sát, lãnh đạo hiểu phần rủi ro đang được duy trì và kiểm toán có thể truy vết căn cứ phê duyệt.

## 1. Residual risk là gì?

Residual risk (rủi ro còn lại) là mức rủi ro vẫn tồn tại sau khi đã xem xét các kiểm soát và biện pháp xử lý đang có hiệu lực. Không có hệ thống nào được bảo đảm loại bỏ hoàn toàn mọi khả năng sự cố. Kiểm soát có thể giảm khả năng xảy ra, giới hạn tác động hoặc cải thiện khả năng phát hiện và phục hồi, nhưng vẫn có thể còn khoảng trống, sai sót, phụ thuộc và bất định.

Ví dụ, một hệ thống quản lý khách hàng đã triển khai xác thực đa yếu tố, phân quyền, ghi nhật ký và giám sát đăng nhập. Những biện pháp này làm giảm nguy cơ tài khoản bị chiếm và giúp phát hiện hoạt động bất thường. Tuy nhiên, rủi ro vẫn có thể còn lại do kỹ thuật lừa đảo tinh vi, tài khoản đặc quyền ngoại lệ, cấu hình sai hoặc phản ứng chậm.

### 1.1. Phân biệt các trạng thái rủi ro

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Inherent risk – Rủi ro vốn có | Rủi ro trước khi tính đến kiểm soát | Tài khoản có quyền truy cập dữ liệu khách hàng có thể bị chiếm dụng |
| Current risk – Rủi ro hiện tại | Rủi ro trong trạng thái vận hành hiện thời, xét các kiểm soát đang có | Hệ thống đã có MFA và giám sát, nhưng một số tài khoản vẫn là ngoại lệ |
| Residual risk – Rủi ro còn lại | Rủi ro vẫn tồn tại sau khi xét các kiểm soát và biện pháp hiện hành | Tài khoản có thể bị chiếm qua lừa đảo hoặc quy trình khôi phục yếu |
| Target residual risk – Rủi ro còn lại mục tiêu | Mức rủi ro dự kiến sau khi hoàn tất kế hoạch treatment | Sau khi loại bỏ ngoại lệ và triển khai xác thực chống lừa đảo, rủi ro dự kiến giảm xuống |

Thuật ngữ current risk và residual risk có thể được định nghĩa khác nhau giữa các phương pháp. Doanh nghiệp cần quy định cách dùng nhất quán. Điểm quan trọng là không coi mức rủi ro mục tiêu như kết quả đã đạt trước khi biện pháp được triển khai và xác minh.

### 1.2. Vì sao vẫn còn residual risk?

Rủi ro có thể còn lại vì:

- một số mối đe dọa không thể loại bỏ hoàn toàn;
- kiểm soát chỉ giảm xác suất hoặc tác động chứ không triệt tiêu;
- công nghệ, con người và quy trình luôn có khả năng sai sót;
- dữ liệu hoặc hiểu biết về kịch bản chưa đầy đủ;
- chi phí, thời gian hoặc khả năng kỹ thuật giới hạn mức kiểm soát;
- biện pháp xử lý tạo ra rủi ro mới hoặc phụ thuộc mới;
- một số hoạt động cần duy trì để đạt mục tiêu kinh doanh;
- kiểm soát có thể suy giảm theo thời gian hoặc không hoạt động trong mọi tình huống.

Residual risk vì vậy cần được nhận diện, đánh giá, giao chủ sở hữu và giám sát. Nó không phải một lỗi tự động cho thấy chương trình an toàn thông tin thất bại.

## 2. Chấp nhận residual risk là một quyết định treatment

Sau khi đánh giá rủi ro, tổ chức thường xem xét các lựa chọn:

| Lựa chọn | Hành động | Khi nào có thể phù hợp |
|---|---|---|
| Avoid – Tránh | Dừng hoặc thay đổi hoạt động tạo ra rủi ro | Hoạt động không còn cần thiết hoặc rủi ro không thể đưa về mức chấp nhận được |
| Mitigate – Giảm thiểu | Bổ sung hoặc cải thiện kiểm soát để giảm khả năng hoặc tác động | Có biện pháp khả thi giúp giảm rủi ro |
| Share/Transfer – Chia sẻ/chuyển giao | Chuyển một phần tổn thất hoặc trách nhiệm theo thỏa thuận cho bên khác | Bảo hiểm, hợp đồng hoặc dịch vụ bên ngoài phù hợp |
| Accept – Chấp nhận | Duy trì hoạt động và theo dõi rủi ro còn lại trong giới hạn được phép | Rủi ro đã hiểu, nằm trong phạm vi thẩm quyền và có thể giám sát |

Một quyết định chấp nhận không đồng nghĩa tổ chức không làm gì. Tổ chức vẫn có thể duy trì các kiểm soát hiện có, áp dụng biện pháp bù đắp, đặt điều kiện vận hành, theo dõi chỉ số và chuẩn bị phương án ứng phó.

### 2.1. Chấp nhận khác với bỏ qua rủi ro

| Chấp nhận residual risk có kiểm soát | Bỏ qua rủi ro |
|---|---|
| Có kịch bản và mức rủi ro được đánh giá | Không có đánh giá hoặc mô tả cụ thể |
| Có căn cứ, giả định và bằng chứng | Dựa vào cảm nhận hoặc cho rằng sự cố sẽ không xảy ra |
| Người phê duyệt có thẩm quyền | Không rõ ai chịu trách nhiệm |
| Có phạm vi, thời hạn và điều kiện | Không có giới hạn hoặc ngày xem xét |
| Có chủ sở hữu và chỉ số giám sát | Không có người theo dõi |
| Có hồ sơ và lý do quyết định | Chỉ trao đổi miệng hoặc ghi chú không chính thức |
| Có trigger để xem xét lại | Quyết định tiếp tục tồn tại dù bối cảnh thay đổi |

Một tổ chức chỉ có thể chứng minh quyết định chấp nhận là có trách nhiệm khi các yếu tố trên được ghi nhận và duy trì.

## 3. Điều kiện trước khi chấp nhận residual risk

Không phải mọi rủi ro còn lại đều có thể được chấp nhận. Trước khi trình phê duyệt, chủ sở hữu cần xác minh các điều kiện sau.

### 3.1. Rủi ro đã được mô tả và đánh giá đầy đủ

Hồ sơ cần xác định:

- tài sản, dịch vụ, dữ liệu và mục tiêu bị ảnh hưởng;
- nguyên nhân, sự kiện và hậu quả có thể xảy ra;
- mối đe dọa, điểm yếu, mức phơi nhiễm và các phụ thuộc;
- khả năng xảy ra và tác động theo phương pháp đã phê duyệt;
- kiểm soát hiện có và bằng chứng về thiết kế, triển khai, vận hành;
- mức rủi ro còn lại và độ tin cậy của đánh giá;
- giả định, dữ liệu thiếu và bất định đáng kể.

Nếu chưa biết rủi ro liên quan đến tài sản nào, ai sở hữu hoặc hậu quả có thể là gì, người phê duyệt không có đủ thông tin để chấp nhận.

### 3.2. Đã xem xét các phương án treatment hợp lý

Chủ sở hữu cần nêu các phương án đã cân nhắc và lý do không lựa chọn. Có thể tiếp tục giảm thiểu, thay đổi thiết kế, giới hạn phạm vi, dùng dịch vụ khác, chia sẻ một phần rủi ro hoặc dừng hoạt động.

Lý do chấp nhận có thể gồm chi phí xử lý không tương xứng với mức giảm rủi ro, không có biện pháp khả thi trong thời hạn, hoạt động cần thiết để đạt mục tiêu hoặc rủi ro đã được giảm xuống trong khẩu vị. Tuy nhiên, “không có ngân sách” hoặc “chưa có người triển khai” tự nó không đủ để chứng minh quyết định chấp nhận là hợp lý.

### 3.3. Residual risk nằm trong giới hạn được phép

Mức rủi ro còn lại cần được so sánh với:

- risk appetite của loại rủi ro;
- risk tolerance và risk limit đã được phê duyệt;
- năng lực chịu đựng của tổ chức;
- mức độ trọng yếu của tài sản và dịch vụ;
- giới hạn hợp đồng, nghĩa vụ và yêu cầu bắt buộc;
- ma trận thẩm quyền chấp nhận rủi ro.

Nếu residual risk vượt khẩu vị hoặc limit, chủ sở hữu không được tự coi đó là rủi ro có thể chấp nhận. Cần tiếp tục treatment hoặc trình lên cấp có thẩm quyền theo quy định. Một số tổ chức cho phép cấp quản trị xem xét ngoại lệ trong phạm vi luật và nghĩa vụ cho phép; ngoại lệ đó phải được ghi nhận riêng, có căn cứ và điều kiện cụ thể.

### 3.4. Không vi phạm nghĩa vụ bắt buộc

Chấp nhận rủi ro không tạo quyền miễn trừ pháp luật, quy định, lệnh của cơ quan có thẩm quyền hoặc nghĩa vụ hợp đồng. Nếu một kiểm soát là bắt buộc, tổ chức cần đáp ứng hoặc xử lý theo cơ chế pháp lý/tuân thủ hợp lệ. Người phê duyệt nội bộ không thể hợp thức hóa hành vi vi phạm chỉ bằng cách ký một biểu mẫu chấp nhận rủi ro.

Khi chưa rõ nghĩa vụ áp dụng, cần có ý kiến của pháp chế hoặc chức năng tuân thủ trước khi quyết định. Không nên coi sự im lặng hoặc thiếu phản hồi là xác nhận rằng không có nghĩa vụ.

### 3.5. Có chủ sở hữu, điều kiện và phương án giám sát

Phải xác định người chịu trách nhiệm theo dõi rủi ro, các chỉ số cảnh báo, tần suất báo cáo, điều kiện escalation và ngày rà soát. Nếu rủi ro có thể thay đổi nhanh, cần giám sát liên tục hoặc theo sự kiện thay vì chỉ đánh giá hằng năm.

### 3.6. Có người phê duyệt đúng thẩm quyền

Người có quyền chấp nhận cần được xác định theo loại rủi ro, mức rủi ro, phạm vi tác động và ma trận phân quyền. Chủ sở hữu rủi ro có thể đề xuất và chịu trách nhiệm theo dõi, nhưng không mặc nhiên có quyền chấp nhận mọi mức rủi ro.

## 4. Liên kết residual risk với appetite, tolerance và capacity

Khẩu vị rủi ro (risk appetite) thể hiện loại và mức rủi ro doanh nghiệp sẵn sàng chấp nhận để theo đuổi mục tiêu. Tolerance và limit cụ thể hóa khoảng dao động và ngưỡng hành động; capacity là mức tối đa tổ chức có thể chịu trước khi đe dọa mục tiêu hoặc khả năng tồn tại.

| Mức so sánh | Hướng xử lý |
|---|---|
| Residual risk nằm trong appetite và điều kiện kiểm soát được đáp ứng | Có thể trình chấp nhận theo thẩm quyền, kèm giám sát |
| Residual risk nằm trong appetite nhưng xu hướng tăng hoặc gần limit | Xem xét chấp nhận có điều kiện, tăng giám sát và chuẩn bị treatment |
| Residual risk vượt tolerance hoặc limit | Cần escalation và kế hoạch xử lý; không tự động chấp nhận ở cấp vận hành |
| Residual risk vượt appetite | Thông thường phải giảm thiểu, tránh hoặc trình cấp quản trị có thẩm quyền nếu cơ chế cho phép |
| Residual risk đe dọa capacity hoặc mục tiêu sống còn | Cần quyết định cấp cao, phương án khẩn cấp hoặc dừng hoạt động |
| Rủi ro liên quan nghĩa vụ bắt buộc chưa đáp ứng | Xử lý theo nghĩa vụ; chấp nhận nội bộ không thay thế việc tuân thủ |

Một mức điểm rủi ro đơn lẻ không đủ để quyết định. Cần xem cả tác động nghiêm trọng, xu hướng, độ tin cậy của đánh giá, sự tập trung rủi ro và nghĩa vụ liên quan.

### 4.1. Không nhầm appetite với phê duyệt một rủi ro cụ thể

Appetite là quan điểm quản trị tổng thể. Chấp nhận residual risk là quyết định cụ thể đối với một kịch bản, tài sản, dịch vụ và thời hạn. Việc một nhóm rủi ro có appetite trung bình không có nghĩa mọi rủi ro thuộc nhóm đó tự động được chấp nhận.

Ví dụ, doanh nghiệp có thể chấp nhận mức rủi ro trung bình cho thử nghiệm công nghệ trong môi trường cô lập. Điều này không tự động cho phép chấp nhận rủi ro trung bình khi thử nghiệm xử lý dữ liệu khách hàng thật hoặc kết nối với hệ thống thanh toán.

## 5. Thẩm quyền chấp nhận residual risk

Thẩm quyền cần tương xứng với mức độ và phạm vi tác động. Một cấu trúc tham khảo:

| Cấp | Vai trò điển hình | Phạm vi quyết định |
|---|---|---|
| Chủ sở hữu quy trình/hệ thống | Trưởng đơn vị hoặc service owner | Đề xuất, xác nhận bối cảnh và chấp nhận trong giới hạn được ủy quyền |
| Ban điều hành/ủy ban rủi ro | CEO, COO, CIO, CISO hoặc ủy ban được giao | Xem xét rủi ro trọng yếu, liên đơn vị hoặc vượt giới hạn cấp vận hành trong phạm vi được ủy quyền |
| Hội đồng quản trị/ủy ban thuộc HĐQT | Cơ quan quản trị theo điều lệ | Giám sát và quyết định các vấn đề thuộc thẩm quyền cấp doanh nghiệp |

Đây chỉ là ví dụ. Doanh nghiệp phải căn cứ vào điều lệ, chính sách quản trị rủi ro, ma trận ủy quyền và quy định nội bộ để xác định người phê duyệt thực tế.

### 5.1. Nguyên tắc phân quyền

- Người phê duyệt phải có quyền đối với mục tiêu và nguồn lực bị ảnh hưởng.
- Cấp phê duyệt tăng theo mức rủi ro, mức vượt appetite và phạm vi tác động.
- Rủi ro liên đơn vị cần tham vấn các chủ sở hữu liên quan.
- Người đề xuất không nên tự phê duyệt nếu quy định yêu cầu phân tách nhiệm vụ.
- CISO/GRC tư vấn, kiểm tra phương pháp và giám sát; không mặc nhiên thay chủ sở hữu nghiệp vụ chấp nhận rủi ro.
- Pháp chế/tuân thủ xác nhận các nghĩa vụ và giới hạn liên quan.
- Kiểm toán nội bộ duy trì tính độc lập, không thay thế người quản lý ra quyết định.

### 5.2. Ma trận trách nhiệm RACI tham khảo

RACI gồm R (thực hiện), A (chịu trách nhiệm cuối cùng), C (được tham vấn) và I (được thông báo).

| Hoạt động | Risk owner | CISO/GRC | Legal/Compliance | Approver | Control owner |
|---|---|---|---|---|---|
| Mô tả kịch bản và phạm vi | A/R | C | C | I | C |
| Xác minh kiểm soát và bằng chứng | A | C | I | I | R |
| Đánh giá residual risk | A/R | C | C | I | C |
| Đề xuất chấp nhận | A/R | C | C | I | C |
| Kiểm tra nghĩa vụ và thẩm quyền | C | C | R | A | I |
| Phê duyệt chấp nhận | R | C | C | A | I |
| Theo dõi và báo cáo | A | C/R | I | I | R |
| Rà soát hoặc thu hồi chấp nhận | A/R | C | C | A | C |

Trong mỗi hoạt động cần có một vai trò A rõ ràng. Ma trận phải được điều chỉnh theo cơ cấu thực tế và không thay thế ma trận thẩm quyền chính thức.

## 6. Các hình thức chấp nhận residual risk

Doanh nghiệp có thể phân loại quyết định để dễ quản lý và giám sát. Các hình thức dưới đây là cách tổ chức thực hành, không phải thuật ngữ bắt buộc áp dụng cho mọi khuôn khổ.

### 6.1. Chấp nhận trong hoạt động thường xuyên

Áp dụng khi rủi ro còn lại đã được hiểu, nằm trong khẩu vị, kiểm soát phù hợp đang hoạt động và việc duy trì rủi ro là một phần của hoạt động được phê duyệt. Quyết định vẫn cần chủ sở hữu và lịch rà soát.

### 6.2. Chấp nhận có điều kiện

Người phê duyệt đồng ý duy trì rủi ro nếu các điều kiện cụ thể được đáp ứng, chẳng hạn giới hạn phạm vi, tăng giám sát, hoàn tất một kiểm soát bù đắp hoặc duy trì phương án phục hồi. Điều kiện phải có người chịu trách nhiệm, thời hạn và bằng chứng.

### 6.3. Chấp nhận có thời hạn

Áp dụng khi tổ chức cần duy trì hoạt động trong một khoảng thời gian xác định, ví dụ chờ nâng cấp hệ thống hoặc thay thế nhà cung cấp. Quyết định phải có ngày hết hiệu lực hoặc ngày rà soát bắt buộc. Hết hạn không đồng nghĩa tự động gia hạn.

### 6.4. Chấp nhận tạm thời trong khi xử lý

Đây là trường hợp residual risk được duy trì trong thời gian triển khai treatment đã được phê duyệt. Cần có kế hoạch xử lý, mốc tiến độ, biện pháp bù đắp, người chịu trách nhiệm và escalation nếu tiến độ bị trễ.

### 6.5. Chấp nhận dài hạn

Chỉ phù hợp khi có lý do bền vững, rủi ro nằm trong giới hạn được phép và có cơ chế giám sát lâu dài. Cần rà soát định kỳ vì công nghệ, mối đe dọa, nghĩa vụ và khẩu vị có thể thay đổi.

Không nên tạo quyết định “chấp nhận vô thời hạn” mà không có trigger rà soát. Nếu tổ chức chọn không đặt ngày hết hạn, vẫn cần chu kỳ đánh giá và điều kiện thu hồi rõ ràng.

## 7. Quy trình chấp nhận residual risk

Một quy trình có thể gồm chín bước:

~~~mermaid
flowchart TD
    A[Xác định residual risk] --> B[Kiểm tra bằng chứng và kiểm soát]
    B --> C[So sánh appetite, limit và nghĩa vụ]
    C --> D[Xem xét phương án treatment]
    D --> E[Lập hồ sơ đề xuất chấp nhận]
    E --> F[Rà soát GRC, pháp chế và bên liên quan]
    F --> G{Đúng thẩm quyền và đủ điều kiện?}
    G -- Không --> H[Bổ sung thông tin hoặc chuyển cấp]
    H --> F
    G -- Có --> I[Phê duyệt có điều kiện/thời hạn]
    I --> J[Đăng ký và theo dõi]
    J --> K{Có trigger hoặc đến kỳ rà soát?}
    K -- Có --> A
    K -- Chưa --> J
~~~

### Bước 1. Xác định residual risk

Chủ sở hữu rủi ro xác nhận kịch bản, tài sản, phạm vi, khả năng xảy ra, tác động, kiểm soát hiện có và mức rủi ro còn lại. Cần phân biệt rõ rủi ro hiện tại với rủi ro mục tiêu sau treatment.

### Bước 2. Kiểm tra bằng chứng và hiệu lực kiểm soát

Xác minh kiểm soát đã được triển khai và vận hành. Xem xét kết quả kiểm thử, nhật ký, hồ sơ rà soát, ngoại lệ và phát hiện kiểm toán. Không chấp nhận dựa trên một kiểm soát chỉ tồn tại trên tài liệu.

### Bước 3. So sánh với appetite, limit và nghĩa vụ

Đối chiếu residual risk với khẩu vị, tolerance, limit, capacity và nghĩa vụ. Nếu vượt ngưỡng, xác định cơ chế escalation và các phương án giảm rủi ro. Kiểm tra xem có yêu cầu bắt buộc nào chưa được đáp ứng không.

### Bước 4. Xem xét các phương án treatment

Đánh giá khả năng tiếp tục giảm thiểu, tránh, chia sẻ hoặc thay đổi hoạt động. Ghi rõ chi phí, lợi ích, thời gian, tính khả thi và rủi ro phát sinh. Nếu đề xuất chấp nhận, giải thích vì sao phương án này phù hợp trong bối cảnh hiện tại.

### Bước 5. Lập hồ sơ đề xuất

Ghi mã rủi ro, kịch bản, mức residual risk, căn cứ, lý do chấp nhận, phạm vi, điều kiện, thời hạn, chủ sở hữu, chỉ số giám sát và cấp phê duyệt đề xuất.

### Bước 6. Rà soát liên chức năng

CISO/GRC xem xét phương pháp và kiểm soát; pháp chế/tuân thủ làm rõ nghĩa vụ; chủ sở hữu dịch vụ xác nhận tác động; các đơn vị phụ thuộc được tham vấn khi cần. Ghi nhận ý kiến khác biệt và nội dung chưa được giải quyết.

### Bước 7. Phê duyệt đúng thẩm quyền

Người có thẩm quyền xem xét thông tin, đặt câu hỏi về phương án thay thế và quyết định chấp nhận, từ chối hoặc yêu cầu bổ sung. Phê duyệt cần thể hiện rõ điều kiện và thời hạn, không chỉ là chữ ký ở cuối biểu mẫu.

### Bước 8. Đăng ký và theo dõi

Đưa quyết định vào risk register hoặc hệ thống GRC. Giao chủ sở hữu, đặt chỉ số, lịch báo cáo, ngưỡng cảnh báo và ngày rà soát. Thông báo cho những người chịu trách nhiệm thực hiện điều kiện.

### Bước 9. Rà soát, gia hạn, thay đổi hoặc thu hồi

Đến ngày rà soát hoặc khi trigger xuất hiện, đánh giá lại residual risk và hiệu lực kiểm soát. Quyết định tiếp tục, gia hạn, bổ sung treatment hoặc thu hồi chấp nhận cần được ghi nhận theo đúng thẩm quyền.

## 8. Hồ sơ chấp nhận residual risk

Hồ sơ là bằng chứng cho thấy quyết định đã được đưa ra có hiểu biết và đúng thẩm quyền. Một hồ sơ tối thiểu nên có:

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã quyết định | Mã duy nhất liên kết với risk register và hồ sơ treatment |
| Mã rủi ro | Định danh kịch bản được chấp nhận |
| Tài sản và phạm vi | Hệ thống, dữ liệu, dịch vụ, đơn vị, môi trường và bên thứ ba |
| Kịch bản | Nguyên nhân, sự kiện và hậu quả |
| Đánh giá | Inherent/current/residual risk, likelihood, impact và độ tin cậy |
| Kiểm soát | Kiểm soát hiện có, hiệu lực, bằng chứng và ngoại lệ |
| Appetite và nghĩa vụ | Ngưỡng liên quan, giới hạn và yêu cầu bắt buộc |
| Phương án thay thế | Các treatment đã xem xét và lý do lựa chọn |
| Lý do chấp nhận | Cơ sở kinh doanh, kỹ thuật, vận hành và nguồn lực |
| Phạm vi quyết định | Điều gì được chấp nhận và điều gì nằm ngoài phạm vi |
| Điều kiện | Biện pháp bù đắp, giới hạn vận hành và hành động bắt buộc |
| Thời hạn | Ngày phê duyệt, ngày hiệu lực, ngày hết hạn hoặc ngày rà soát |
| Trách nhiệm | Risk owner, control owner, người giám sát và approver |
| Giám sát | Chỉ số, ngưỡng cảnh báo, tần suất báo cáo và escalation |
| Phê duyệt | Quyết định, người phê duyệt, chức danh và căn cứ thẩm quyền |
| Lịch sử | Thay đổi, gia hạn, rà soát, sự cố và thu hồi |

### 8.1. Mẫu đề xuất chấp nhận

~~~text
Mã quyết định:
Mã rủi ro:
Ngày đề xuất:
Đơn vị/dịch vụ:
Risk owner:

1. Kịch bản rủi ro:
2. Tài sản và phạm vi:
3. Likelihood và impact:
4. Residual risk hiện tại:
5. Bằng chứng về kiểm soát:
6. Appetite / tolerance / limit liên quan:
7. Nghĩa vụ pháp lý/hợp đồng áp dụng:
8. Các phương án treatment đã xem xét:
9. Lý do đề xuất chấp nhận:
10. Điều kiện và biện pháp bù đắp:
11. Phạm vi và giới hạn chấp nhận:
12. Thời hạn / ngày rà soát:
13. Chỉ số và ngưỡng giám sát:
14. Trigger escalation / thu hồi:
15. Người chịu trách nhiệm theo dõi:
16. Ý kiến CISO/GRC:
17. Ý kiến pháp chế/tuân thủ:
18. Cấp phê duyệt đề xuất:
19. Quyết định và điều kiện phê duyệt:
20. Lịch sử rà soát:
~~~

### 8.2. Bằng chứng phê duyệt

Bằng chứng có thể gồm biên bản họp, bản ghi quyết định trong hệ thống GRC, chữ ký điện tử, ticket phê duyệt, tài liệu đánh giá và các ý kiến tham vấn. Cần bảo đảm bằng chứng thể hiện đúng người, đúng phiên bản hồ sơ, đúng phạm vi và thời điểm quyết định.

Một email “đồng ý” không đủ nếu không thể xác định người gửi có thẩm quyền, nội dung được đồng ý và điều kiện áp dụng. Nếu tổ chức dùng phê duyệt điện tử, cần lưu nhật ký và liên kết đến phiên bản hồ sơ đã được phê duyệt.

## 9. Chấp nhận có điều kiện và thời hạn

Chấp nhận có điều kiện thường hữu ích khi tổ chức cần duy trì hoạt động nhưng vẫn muốn giới hạn rủi ro. Điều kiện phải có thể kiểm chứng.

Ví dụ:

- chỉ cho phép một nhóm người dùng hoặc một môi trường cụ thể;
- duy trì xác thực mạnh và rà soát quyền định kỳ;
- không xử lý loại dữ liệu nhạy cảm cho đến khi hoàn tất đánh giá;
- bổ sung giám sát và cảnh báo trong thời gian chờ nâng cấp;
- duy trì bản sao lưu và kiểm thử phục hồi;
- hoàn thành một biện pháp bù đắp trước ngày xác định;
- giới hạn số giao dịch, mức truy cập hoặc thời gian hoạt động;
- thông báo ngay khi có dấu hiệu vượt ngưỡng.

Mỗi điều kiện cần xác định:

1. nội dung và tiêu chí hoàn thành;
2. người chịu trách nhiệm;
3. ngày đến hạn;
4. bằng chứng cần nộp;
5. người xác minh;
6. hậu quả nếu không đáp ứng.

Nếu điều kiện không được hoàn thành đúng hạn, quyết định có thể phải được chuyển cấp, gia hạn theo thẩm quyền, bổ sung treatment hoặc dừng hoạt động liên quan.

### 9.1. Hết hạn không tự động gia hạn

Khi đến ngày hết hạn, quyết định cần được rà soát. Nếu chưa có quyết định mới, tổ chức phải áp dụng quy tắc đã xác định trước, chẳng hạn dừng ngoại lệ, chuyển cấp hoặc yêu cầu biện pháp tạm thời. Không nên để hệ thống mặc định tiếp tục chấp nhận chỉ vì chưa ai cập nhật biểu mẫu.

Gia hạn cần có đánh giá lại, bằng chứng mới, lý do tiếp tục và phê duyệt đúng thẩm quyền. Việc gia hạn nhiều lần cần được xem xét như một tín hiệu cho thấy kế hoạch treatment hoặc nguồn lực có vấn đề.

## 10. Giám sát residual risk sau khi chấp nhận

Chấp nhận chỉ có giá trị trong điều kiện đã được xem xét. Khi mức phơi nhiễm, mối đe dọa, kiểm soát hoặc bối cảnh thay đổi, residual risk có thể vượt ngưỡng. Vì vậy, giám sát là phần bắt buộc của quyết định.

### 10.1. Chỉ số giám sát

Chỉ số phụ thuộc vào kịch bản, nhưng có thể gồm:

- số sự kiện, cảnh báo và dấu hiệu gần xảy ra;
- mức phơi nhiễm và số tài sản liên quan;
- tỷ lệ bao phủ hoặc hiệu lực kiểm soát;
- số ngoại lệ và thời gian tồn tại;
- thời gian phát hiện, phản ứng và phục hồi;
- số hành động treatment quá hạn;
- xu hướng likelihood, impact và residual risk;
- số lần chạm appetite, tolerance hoặc limit;
- thay đổi nhà cung cấp, cấu hình, quyền và phụ thuộc.

Không nên chỉ theo dõi số sự cố đã xảy ra. Chỉ số dẫn dắt như lỗ hổng quá hạn, quyền truy cập chưa rà soát hoặc kiểm soát suy giảm có thể báo hiệu rủi ro đang tăng trước khi có tổn thất.

### 10.2. Trigger rà soát lại

Quyết định chấp nhận cần được xem xét khi:

- xuất hiện sự cố hoặc sự kiện gần xảy ra có liên quan;
- mối đe dọa mới làm thay đổi khả năng xảy ra;
- tài sản, dữ liệu, dịch vụ hoặc phạm vi người dùng thay đổi;
- kiểm soát bị lỗi, suy giảm, hết hạn hoặc không vượt qua kiểm thử;
- có lỗ hổng nghiêm trọng hoặc bằng chứng khai thác mới;
- nhà cung cấp, hợp đồng hoặc phụ thuộc thay đổi;
- nghĩa vụ pháp lý hoặc hợp đồng thay đổi;
- appetite, tolerance hoặc limit được điều chỉnh;
- điều kiện phê duyệt không được hoàn thành;
- đến kỳ rà soát hoặc ngày hết hạn.

### 10.3. Các kết quả sau rà soát

Sau khi rà soát, tổ chức có thể:

- tiếp tục chấp nhận trong phạm vi và thời hạn đã phê duyệt;
- gia hạn có điều kiện sau khi đánh giá và phê duyệt lại;
- yêu cầu bổ sung hoặc tăng cường kiểm soát;
- chuyển sang phương án tránh, giảm thiểu hoặc chia sẻ;
- thu hồi chấp nhận và dừng hoạt động liên quan;
- chuyển cấp khi residual risk vượt giới hạn.

Mọi thay đổi phải được ghi nhận trong hồ sơ và risk register. Không nên sửa điểm rủi ro hoặc ngày hết hạn mà không lưu lịch sử.

## 11. Chấp nhận residual risk và ngoại lệ chính sách

Chấp nhận residual risk và phê duyệt ngoại lệ chính sách có liên quan nhưng không đồng nhất.

| Nội dung | Chấp nhận residual risk | Ngoại lệ chính sách |
|---|---|---|
| Trọng tâm | Chấp nhận mức rủi ro còn lại | Cho phép một trường hợp không đáp ứng một yêu cầu chính sách cụ thể trong phạm vi được phép |
| Căn cứ | Đánh giá kịch bản, kiểm soát, appetite và thẩm quyền | Điều khoản chính sách, lý do ngoại lệ và quy trình phê duyệt |
| Đầu ra | Quyết định chấp nhận một residual risk | Quyết định ngoại lệ có phạm vi, điều kiện và thời hạn |
| Quan hệ | Có thể là một phần căn cứ cho ngoại lệ | Có thể làm phát sinh hoặc duy trì residual risk |

Một ngoại lệ chính sách có thể tạo ra residual risk cần đánh giá và chấp nhận. Ngược lại, một residual risk có thể tồn tại dù tổ chức vẫn tuân thủ mọi yêu cầu chính sách, vì kiểm soát không thể loại bỏ hoàn toàn rủi ro.

Phê duyệt ngoại lệ không tự động thay thế quyết định chấp nhận residual risk nếu quy trình yêu cầu cả hai. Cần xác định rõ ai phê duyệt từng loại quyết định và hồ sơ liên kết với nhau như thế nào.

## 12. Chấp nhận residual risk trong môi trường bên thứ ba

Khi dịch vụ hoặc dữ liệu phụ thuộc nhà cung cấp, doanh nghiệp cần hiểu phần rủi ro còn lại trong cả phạm vi của mình và phạm vi bên thứ ba.

Các câu hỏi cần xem xét:

- dữ liệu nào được nhà cung cấp xử lý và ở đâu;
- ai có quyền truy cập và cách kiểm soát quyền;
- nhà cung cấp có phụ thuộc nhà thầu phụ hoặc nền tảng khác không;
- báo cáo bảo đảm có bao phủ đúng dịch vụ và thời gian không;
- trách nhiệm ứng phó, thông báo và khắc phục được phân chia thế nào;
- doanh nghiệp có quyền kiểm tra và nhận bằng chứng không;
- có phương án sao lưu, chuyển dữ liệu và thoát dịch vụ không;
- rủi ro tập trung có ảnh hưởng nhiều dịch vụ trọng yếu không.

Hợp đồng hoặc bảo hiểm có thể chia sẻ một phần hậu quả tài chính nhưng không loại bỏ trách nhiệm của doanh nghiệp đối với dữ liệu, khách hàng và nghĩa vụ áp dụng. Người có thẩm quyền cần hiểu rõ phần nào đã được chuyển giao, phần nào vẫn thuộc tổ chức.

## 13. Ví dụ: chấp nhận residual risk của hệ thống quản lý khách hàng

Một doanh nghiệp vận hành hệ thống quản lý khách hàng đã triển khai MFA, phân quyền theo vai trò, mã hóa dữ liệu, ghi nhật ký và giám sát đăng nhập. Một số nhân viên hỗ trợ và nhà cung cấp vẫn cần quyền truy cập từ xa để xử lý yêu cầu ngoài giờ.

### 13.1. Kịch bản và mức rủi ro

Kịch bản: trong 12 tháng tới, tài khoản hỗ trợ có thể bị chiếm thông qua lừa đảo hoặc quy trình khôi phục tài khoản bị lạm dụng, dẫn đến truy cập dữ liệu khách hàng.

Nhóm đánh giá xác nhận:

- MFA đã được triển khai cho phần lớn tài khoản, nhưng còn một số ngoại lệ kỹ thuật;
- quyền truy cập đã được giới hạn theo vai trò nhưng có tài khoản hỗ trợ đặc quyền;
- nhật ký được thu thập và có cảnh báo đăng nhập bất thường;
- nhà cung cấp có quyền truy cập theo hợp đồng và cần rà soát định kỳ;
- dữ liệu khách hàng có tác động đáng kể về quyền riêng tư và danh tiếng.

Residual risk được xếp ở mức trung bình theo thang nội bộ, với độ tin cậy trung bình do một số bằng chứng về tài khoản nhà cung cấp chưa cập nhật. Mức này chỉ là giả định minh họa; kết quả thực tế phải dựa trên phương pháp và dữ liệu của doanh nghiệp.

### 13.2. Các phương án được cân nhắc

| Phương án | Ưu điểm | Hạn chế/chi phí |
|---|---|---|
| Thay thế ngay toàn bộ cơ chế truy cập | Có thể loại bỏ ngoại lệ hiện tại và nâng mức bảo vệ | Cần thời gian tích hợp, kiểm thử và có thể ảnh hưởng hỗ trợ ngoài giờ |
| Duy trì hiện trạng và chấp nhận | Không gây gián đoạn chuyển đổi | Giữ nguyên ngoại lệ và rủi ro truy cập từ xa |
| Chấp nhận có điều kiện trong thời gian ngắn | Duy trì dịch vụ, đồng thời giới hạn quyền và tăng giám sát | Cần người theo dõi, điều kiện và thời hạn cụ thể |

### 13.3. Quyết định

Doanh nghiệp chọn chấp nhận có điều kiện trong 60 ngày, với các điều kiện:

- giới hạn tài khoản nhà cung cấp vào nhóm người và thời gian được phê duyệt;
- rà soát quyền đặc quyền hằng tuần;
- tăng giám sát phiên truy cập và cảnh báo đăng nhập bất thường;
- xác minh MFA cho toàn bộ tài khoản trong phạm vi;
- hoàn thành kế hoạch loại bỏ ngoại lệ trước ngày hết hạn;
- báo cáo ngay khi có dấu hiệu truy cập bất thường hoặc điều kiện bị vi phạm.

Chủ sở hữu hệ thống chịu trách nhiệm theo dõi; CISO/GRC rà soát bằng chứng; người có thẩm quyền theo ma trận phê duyệt quyết định chấp nhận. Hồ sơ ghi rõ residual risk, phạm vi, điều kiện, thời hạn 60 ngày và ngày rà soát.

### 13.4. Rà soát sau 60 ngày

Nếu toàn bộ điều kiện được đáp ứng và kiểm soát mới được xác minh, nhóm đánh giá lại residual risk và trình quyết định tiếp theo. Nếu ngoại lệ vẫn tồn tại hoặc bằng chứng không đầy đủ, cần chuyển cấp, bổ sung treatment hoặc dừng quyền truy cập liên quan. Không tự động gia hạn chỉ vì dịch vụ vẫn hoạt động bình thường.

## 14. Ví dụ: chấp nhận rủi ro gián đoạn của một dịch vụ ít trọng yếu

Một công cụ nội bộ hỗ trợ lập báo cáo có thể bị gián đoạn trong vài giờ khi nhà cung cấp bảo trì. Phân tích tác động cho thấy các nhóm có thể dùng quy trình dự phòng thủ công, dữ liệu không bị mất và không có nghĩa vụ dịch vụ bên ngoài bị ảnh hưởng.

Doanh nghiệp có thể chấp nhận residual risk nếu:

- mức rủi ro nằm trong appetite đã phê duyệt;
- quy trình dự phòng được kiểm thử;
- người dùng biết cách chuyển sang phương án thủ công;
- thời gian gián đoạn và phạm vi người dùng được giới hạn;
- có người theo dõi thông báo bảo trì và sự cố;
- quyết định được rà soát nếu công cụ trở thành dịch vụ trọng yếu hoặc phụ thuộc mới xuất hiện.

Ví dụ này cho thấy quyết định chấp nhận phụ thuộc vào bối cảnh và mức trọng yếu, không chỉ vào loại công nghệ.

## 15. Báo cáo residual risk đã chấp nhận

Báo cáo cho lãnh đạo cần nêu cả mức rủi ro và trạng thái của quyết định. Một bảng tổng hợp có thể gồm:

| Trường | Nội dung báo cáo |
|---|---|
| Mã rủi ro | Định danh và liên kết hồ sơ |
| Nhóm rủi ro | An ninh mạng, dữ liệu, bên thứ ba, sẵn sàng, tuân thủ... |
| Tài sản/dịch vụ | Phạm vi bị ảnh hưởng |
| Residual risk | Mức và xu hướng |
| Appetite/limit | Trạng thái trong hay ngoài ngưỡng |
| Trạng thái chấp nhận | Đề xuất, đã phê duyệt, sắp hết hạn, quá hạn, bị thu hồi |
| Risk owner | Người chịu trách nhiệm |
| Approver | Cấp đã phê duyệt |
| Điều kiện | Các hành động và biện pháp bù đắp |
| Thời hạn | Ngày hết hạn hoặc ngày rà soát |
| Chỉ số | Xu hướng và cảnh báo |
| Quyết định cần thiết | Gia hạn, treatment, escalation hoặc dừng |

Không nên chỉ báo cáo số lượng rủi ro đã chấp nhận. Cần phân tích mức độ trọng yếu, thời gian tồn tại, tỷ lệ có điều kiện, số trường hợp quá hạn và xu hướng vượt appetite.

## 16. Những sai lầm thường gặp

- **Nhầm chấp nhận với không xử lý:** không có phân tích, người chịu trách nhiệm hoặc giám sát. Cần có hồ sơ và điều kiện rõ.
- **Chấp nhận rủi ro vốn có thay vì residual risk:** bỏ qua kiểm soát đang có hoặc chưa xác minh hiệu lực. Cần đánh giá rủi ro còn lại dựa trên bằng chứng.
- **Không so sánh với appetite:** chấp nhận mức vượt giới hạn ở cấp không có thẩm quyền. Cần escalation theo ma trận.
- **Coi chữ ký là đủ:** không có phạm vi, lý do, thời hạn hoặc điều kiện. Cần hồ sơ đầy đủ và bằng chứng phê duyệt.
- **Chấp nhận vô thời hạn:** không rà soát dù bối cảnh thay đổi. Cần ngày hết hạn hoặc trigger và chu kỳ rà soát.
- **Dùng thiếu ngân sách làm lý do duy nhất:** không đánh giá các phương án khác hoặc mức độ bắt buộc. Cần phân tích treatment và nghĩa vụ.
- **Coi bảo hiểm/thuê ngoài là loại bỏ rủi ro:** bỏ qua phần hậu quả và trách nhiệm vẫn thuộc doanh nghiệp. Cần đánh giá rủi ro còn lại sau chuyển giao.
- **Dùng acceptance để miễn trừ nghĩa vụ:** phê duyệt nội bộ không thay thế yêu cầu pháp lý hoặc hợp đồng. Cần kiểm tra pháp chế/tuân thủ.
- **Không giao người theo dõi:** quyết định không có chủ sở hữu vận hành. Cần chỉ định risk owner và control owner.
- **Tự động gia hạn:** hồ sơ hết hạn nhưng tiếp tục có hiệu lực vì không ai xử lý. Cần workflow nhắc việc và escalation.
- **Không thu hồi khi điều kiện thay đổi:** rủi ro tăng nhưng quyết định cũ vẫn được dùng. Cần trigger và cơ chế thu hồi.
- **Để CISO tự chịu toàn bộ trách nhiệm chấp nhận:** tách quyết định khỏi chủ sở hữu nghiệp vụ. Cần phân định vai trò tư vấn và thẩm quyền quyết định.

## 17. Câu hỏi kiểm tra trước khi chấp nhận residual risk

Trước khi ký quyết định, người đề xuất, người rà soát và người phê duyệt có thể kiểm tra:

1. Kịch bản, tài sản, phạm vi và hậu quả đã được mô tả rõ chưa?
2. Residual risk đã được đánh giá dựa trên kiểm soát có bằng chứng chưa?
3. Mức likelihood, impact và độ tin cậy đã được ghi nhận chưa?
4. Rủi ro có nằm trong appetite, tolerance và limit không?
5. Có nghĩa vụ pháp lý, hợp đồng hoặc kiểm soát bắt buộc chưa đáp ứng không?
6. Các phương án tránh, giảm thiểu, chia sẻ và chấp nhận đã được xem xét chưa?
7. Lý do chấp nhận có căn cứ và phù hợp với mục tiêu không?
8. Người phê duyệt có đúng thẩm quyền không?
9. Phạm vi, điều kiện, thời hạn và biện pháp bù đắp đã rõ chưa?
10. Risk owner và control owner đã được chỉ định chưa?
11. Chỉ số, tần suất giám sát và ngưỡng escalation đã được xác định chưa?
12. Có trigger rà soát, gia hạn, thay đổi hoặc thu hồi không?
13. Hồ sơ và bằng chứng phê duyệt có thể truy vết không?

Nếu một điều kiện trọng yếu chưa được đáp ứng, cần bổ sung thông tin, treatment hoặc chuyển cấp trước khi quyết định.

## Kết luận

Chấp nhận residual risk là quyết định có hiểu biết để duy trì một mức rủi ro còn lại trong phạm vi được phép. Quyết định cần dựa trên đánh giá có bằng chứng, so sánh với appetite và giới hạn, kiểm tra nghĩa vụ, xem xét phương án thay thế và được phê duyệt đúng thẩm quyền. Hồ sơ phải nêu rõ phạm vi, lý do, điều kiện, thời hạn, chủ sở hữu và cách giám sát. Khi bối cảnh, kiểm soát hoặc mức phơi nhiễm thay đổi, tổ chức cần rà soát, gia hạn, bổ sung treatment hoặc thu hồi quyết định để residual risk luôn được quản trị chủ động.
