# Thu thập bằng chứng trước buổi đánh giá và ghi nhận điểm chưa rõ

Operational Readiness Review (ORR) chỉ có thể đưa ra nhận định đáng tin cậy khi người tham gia kiểm tra được bằng chứng về cách dịch vụ được thiết kế, triển khai và vận hành. Những câu như “đã có cảnh báo”, “đội đã thử khôi phục” hoặc “dịch vụ đủ tải” là các khẳng định cần được đối chiếu với cấu hình, kết quả thử nghiệm, dữ liệu quan sát và người chịu trách nhiệm. Nếu bằng chứng chưa có, không truy cập được hoặc chưa trả lời đúng câu hỏi, nhóm cần ghi nhận khoảng trống và làm rõ trước khi kết luận.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc chuẩn bị ORR kết nối quyền sở hữu dịch vụ, SLI/SLO, năng lực hệ thống, quan sát, cảnh báo, runbook và ứng phó sự cố thành một quy trình có thể kiểm tra. Bài học này tập trung vào cách lập kế hoạch thu thập bằng chứng, xác định nguồn và người cung cấp, kiểm tra chất lượng, quản lý điểm chưa rõ và chuẩn bị hồ sơ để buổi đánh giá tập trung vào rủi ro thực tế.

## 1. Mục đích của việc thu thập bằng chứng trước ORR

Thu thập bằng chứng trước buổi đánh giá giúp nhóm trả lời ba câu hỏi:

1. **Tiêu chí nào đã được đáp ứng?** Cần chỉ ra bằng chứng cụ thể, đúng phạm vi và còn hiệu lực.
2. **Điều gì chưa được chứng minh?** Cần phân biệt tài liệu chưa tìm thấy, kiểm soát chưa tồn tại, phép thử chưa thực hiện và dữ liệu đang mâu thuẫn.
3. **Ai cần làm rõ hoặc quyết định?** Mỗi câu hỏi chưa có lời giải phải có người theo dõi, thời hạn và ảnh hưởng đến quyết định readiness.

Một bộ bằng chứng tốt giúp reviewer chuẩn bị trước, giảm thời gian tìm tài liệu trong cuộc họp và dành thời gian trao đổi cho những vấn đề cần phán đoán. Nó cũng tạo dấu vết để nhóm theo dõi hành động sau ORR và đánh giá lại khi dịch vụ thay đổi.

**Bằng chứng** là dữ liệu hoặc hiện vật có thể kiểm tra để hỗ trợ hoặc bác bỏ một nhận định về dịch vụ. Bằng chứng có thể là cấu hình, bản ghi thay đổi, kết quả kiểm thử, số liệu đo, dashboard, tài liệu vận hành, biên bản diễn tập hoặc quan sát trực tiếp. Một phát biểu trong cuộc họp có thể cung cấp đầu mối, nhưng thường chưa đủ để chứng minh một kiểm soát đã hoạt động.

**Điểm chưa rõ** là câu hỏi mà nhóm chưa thể trả lời chắc chắn bằng thông tin hiện có. Nguyên nhân có thể là thiếu bằng chứng, định nghĩa không thống nhất, dữ liệu không đủ phạm vi, hai nguồn mâu thuẫn hoặc chưa rõ ai có quyền quyết định. Điểm chưa rõ cần được ghi nhận riêng để tránh bị bỏ qua trong lúc chuẩn bị.

## 2. Bắt đầu từ tiêu chí đánh giá và ranh giới dịch vụ

Không nên thu thập tài liệu theo kiểu “có gì gửi nấy”. Trước hết, người điều phối ORR cần thống nhất dịch vụ nào được đánh giá, phiên bản hoặc thay đổi nào liên quan, môi trường nào được xem xét, các hành trình người dùng quan trọng và tiêu chí readiness áp dụng.

Ranh giới đánh giá thường bao gồm:

- Dịch vụ và phiên bản dự kiến đưa vào production, bao gồm thành phần mới hoặc thay đổi đáng kể.
- Các dịch vụ, nhà cung cấp, kho dữ liệu, mạng, nền tảng và hệ thống định danh có ảnh hưởng đến hành vi vận hành.
- Hành trình người dùng hoặc nghiệp vụ quan trọng cần được bảo vệ.
- Nhóm chịu trách nhiệm phát triển, vận hành, hỗ trợ và ra quyết định.
- Tải, vùng triển khai, mức độ quan trọng và các kịch bản lỗi nằm trong phạm vi kiểm tra.

Tiêu chí phải được viết thành câu hỏi có thể kiểm chứng. Ví dụ, “có monitoring” quá rộng. Có thể chuyển thành: “Nhóm trực có thể phát hiện tỷ lệ checkout thành công giảm dưới mục tiêu trong cửa sổ đã thống nhất, nhận cảnh báo qua kênh trực và mở được dashboard liên quan hay không?”. Câu hỏi cụ thể sẽ giúp xác định đúng loại bằng chứng và cách kiểm tra.

### Từ tiêu chí đến yêu cầu bằng chứng

| Nhóm readiness | Câu hỏi đánh giá | Ví dụ bằng chứng cần thu thập |
|---|---|---|
| Quyền sở hữu | Ai chịu trách nhiệm về sức khỏe dịch vụ và ai tiếp nhận cảnh báo? | Hồ sơ dịch vụ, phân công owner, lịch on-call, danh bạ escalation. |
| SLI/SLO | Chất lượng dịch vụ được định nghĩa và đo như thế nào? | Định nghĩa SLI, mục tiêu SLO, truy vấn đo, cửa sổ và dashboard. |
| Năng lực | Dịch vụ có đáp ứng tải dự kiến và có dự phòng phù hợp không? | Dự báo tải, giới hạn, kết quả load test, headroom và kế hoạch mở rộng. |
| Quan sát | Nhóm có đủ dữ liệu để phát hiện và điều tra suy giảm không? | Metrics, logs, traces, dashboard và ví dụ truy vết. |
| Cảnh báo | Cảnh báo có đúng điều kiện, người nhận và hành động không? | Cấu hình alert, kết quả thử định tuyến, lịch sử cảnh báo và hướng dẫn xử lý. |
| Runbook | Người trực có thể thực hiện thao tác được mô tả không? | Runbook hiện hành, quyền truy cập cần thiết và kết quả diễn tập hoặc kiểm tra. |
| Ứng phó sự cố | Nhóm có thể phân loại, điều phối và phục hồi sự cố không? | Playbook, severity model, biên bản diễn tập, timeline sự cố và postmortem liên quan. |
| Sao lưu và phục hồi | Dữ liệu có thể được khôi phục theo mục tiêu đã thống nhất không? | Chính sách backup, kết quả restore test, RTO/RPO và các giới hạn đã biết. |
| Phát hành | Có thể triển khai có kiểm soát và dừng hoặc quay lui khi cần không? | Kế hoạch release, điều kiện dừng, rollback procedure và kết quả thử phù hợp. |

Danh sách này là điểm bắt đầu. Dịch vụ có dữ liệu quan trọng, phụ thuộc bên ngoài hoặc tác động lớn có thể cần tiêu chí riêng. Reviewer nên yêu cầu bằng chứng cho đúng ranh giới và rủi ro của dịch vụ thay vì áp dụng máy móc một danh sách giống nhau cho mọi hệ thống.

## 3. Phân công trách nhiệm trong quá trình chuẩn bị

Thu thập bằng chứng là công việc phối hợp. Người điều phối quản lý tiến độ và tính đầy đủ của hồ sơ; service owner chịu trách nhiệm bảo đảm nội dung phản ánh đúng dịch vụ; các chủ sở hữu chuyên môn cung cấp bằng chứng trong phạm vi của họ; reviewer kiểm tra tính phù hợp và nêu câu hỏi; người có thẩm quyền quyết định xử lý rủi ro hoặc kết luận go/no-go theo cơ chế của tổ chức.

| Vai trò | Trách nhiệm trước ORR | Điều cần bàn giao |
|---|---|---|
| **Service owner** | Xác nhận phạm vi, tiêu chí, mức độ quan trọng, các phụ thuộc và trạng thái readiness tổng thể. | Hồ sơ dịch vụ, danh sách owner theo miền và xác nhận các rủi ro đã biết. |
| **ORR coordinator / facilitator** | Lập lịch, chia tiêu chí thành yêu cầu bằng chứng, theo dõi tiến độ và chuẩn bị chương trình họp. | Evidence register, clarification log, agenda và danh sách reviewer. |
| **Evidence owner** | Tìm, tạo hoặc trích xuất bằng chứng; giải thích phạm vi, thời điểm và giới hạn của nó. | Liên kết hoặc bản ghi bằng chứng có metadata và người liên hệ. |
| **Technical lead / development team** | Cung cấp thông tin kiến trúc, cấu hình, phát hành, kiểm thử và hành vi lỗi của dịch vụ. | Sơ đồ, cấu hình liên quan, kết quả kiểm thử và kế hoạch rollback. |
| **SRE / operations / platform** | Cung cấp thông tin giám sát, năng lực, lịch trực, quy trình vận hành và phục hồi. | Dashboard, alert test, runbook, kết quả capacity hoặc restore test. |
| **Security / privacy / compliance** | Xem xét các kiểm soát thuộc phạm vi chuyên môn khi dịch vụ có yêu cầu tương ứng. | Kết quả đánh giá, ngoại lệ, biện pháp giảm thiểu và giới hạn chia sẻ. |
| **Reviewer** | Đối chiếu bằng chứng với tiêu chí, kiểm tra điểm chưa rõ và ghi nhận finding. | Nhận xét có tham chiếu đến tiêu chí và bằng chứng cụ thể. |
| **Decision owner** | Quyết định chấp nhận rủi ro hoặc go/no-go theo thẩm quyền được giao. | Quyết định, điều kiện đi kèm và người chịu trách nhiệm theo dõi. |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ, nhưng cần nói rõ vai trò nào đang được thực hiện. Người cung cấp bằng chứng không nên tự coi việc gửi tài liệu là xác nhận rằng tiêu chí đã đạt; reviewer cần kiểm tra độc lập. Với finding có rủi ro cao, việc chấp nhận rủi ro phải thuộc đúng người có thẩm quyền.

## 4. Quy trình thu thập bằng chứng trước buổi đánh giá

Quy trình dưới đây có thể điều chỉnh theo quy mô và mức độ quan trọng của dịch vụ. Mốc thời gian chỉ mang tính minh họa; tổ chức cần chọn thời điểm đủ để người cung cấp và reviewer kiểm tra nội dung.

```mermaid
flowchart TD
    A[Chốt phạm vi và tiêu chí ORR] --> B[Chia tiêu chí thành yêu cầu bằng chứng]
    B --> C[Chỉ định evidence owner và hạn cung cấp]
    C --> D[Thu thập và đăng ký bằng chứng]
    D --> E[Kiểm tra nguồn, phạm vi, thời điểm và chất lượng]
    E --> F{Đã đủ để đánh giá?}
    F -->|Có| G[Reviewer xem trước]
    F -->|Chưa| H[Ghi clarification hoặc finding]
    H --> I[Chỉ định người làm rõ và thời hạn]
    I --> D
    G --> J[Chốt agenda và hồ sơ trước cuộc họp]
    J --> K[ORR: xác nhận, thảo luận và quyết định]
```

### Bước 1: Chốt phạm vi và tiêu chí

Người điều phối cùng service owner xác định dịch vụ, phiên bản, môi trường, thời điểm phát hành dự kiến, hành trình quan trọng và các phụ thuộc cần xem xét. Sau đó, họ thống nhất tiêu chí đánh giá, cách hiểu các thuật ngữ như “đạt”, “chưa đạt”, “không áp dụng” và các yêu cầu bằng chứng đặc thù.

Nếu phạm vi thay đổi trong lúc chuẩn bị, cần ghi rõ thay đổi đó và đánh giá lại các yêu cầu bằng chứng bị ảnh hưởng. Ví dụ, bổ sung một vùng triển khai mới có thể làm phát sinh câu hỏi về failover, dữ liệu, định tuyến, dashboard và lịch trực tại vùng đó.

### Bước 2: Chuyển tiêu chí thành yêu cầu bằng chứng

Mỗi tiêu chí nên có một hoặc nhiều yêu cầu cụ thể. Một yêu cầu tốt nêu rõ điều cần chứng minh, loại bằng chứng chấp nhận được, phạm vi cần bao phủ, người cung cấp và hạn cần có.

Ví dụ:

| Thành phần | Ví dụ nội dung |
|---|---|
| Tiêu chí | Cảnh báo về suy giảm hành trình checkout đến đúng người trực. |
| Yêu cầu bằng chứng | Cung cấp cấu hình cảnh báo đang áp dụng và kết quả thử định tuyến trong môi trường xác định. |
| Phạm vi | Dịch vụ checkout, production routing hoặc môi trường staging tương đương đã nêu rõ giới hạn. |
| Evidence owner | Người phụ trách observability/on-call routing. |
| Reviewer | Người kiểm tra cấu hình, điều kiện kích hoạt và người nhận thực tế. |
| Điều kiện chấp nhận | Có thể xác định điều kiện cảnh báo, đúng đích nhận, thông tin ngữ cảnh và hành động tiếp theo. |

Không phải tiêu chí nào cũng cần nhiều tài liệu. Một kết quả kiểm thử có metadata đầy đủ có thể chứng minh tốt hơn nhiều ảnh chụp rời rạc. Ngược lại, một tài liệu thiết kế không đủ chứng minh cấu hình hiện tại đang hoạt động như dự kiến.

### Bước 3: Chỉ định người cung cấp và hạn hoàn thành

Mỗi yêu cầu cần một evidence owner cụ thể. Có thể chỉ định thêm người hỗ trợ hoặc người thay thế nếu dữ liệu nằm ở nhóm khác. Hạn cung cấp cần đủ thời gian để reviewer xem trước và người cung cấp bổ sung khi có câu hỏi.

Người điều phối nên theo dõi trạng thái theo các nhãn thống nhất, ví dụ:

- **Requested:** đã gửi yêu cầu, đang chờ người cung cấp.
- **In progress:** người phụ trách đang tìm hoặc tạo bằng chứng.
- **Submitted:** đã gửi bằng chứng, chưa được reviewer xác minh.
- **Under review:** reviewer đang kiểm tra.
- **Accepted:** bằng chứng phù hợp với yêu cầu trong phạm vi đã nêu.
- **Needs clarification:** còn câu hỏi cần làm rõ.
- **Rejected / insufficient:** bằng chứng không đáp ứng yêu cầu hoặc thiếu thông tin thiết yếu.
- **Not applicable:** tiêu chí không áp dụng và đã có lý do cùng người xác nhận.

Các nhãn này mô tả tiến độ hồ sơ. Trạng thái `Submitted` không có nghĩa là tiêu chí đã đạt; chỉ nên đánh dấu `Accepted` sau khi reviewer xác minh.

### Bước 4: Thu thập từ nguồn có thể truy xuất

Ưu tiên lấy bằng chứng từ nguồn có thẩm quyền và có thể truy cập lại: hệ thống quản lý cấu hình, nền tảng giám sát, hệ thống CI/CD, công cụ kiểm thử, kho tài liệu vận hành hoặc bản ghi sự cố. Khi cần dùng ảnh chụp màn hình, hãy kèm liên kết nguồn hoặc thông tin cho phép người khác kiểm tra lại.

Với mỗi bằng chứng, ghi lại tối thiểu:

- Mã bằng chứng duy nhất và tiêu chí hoặc yêu cầu mà nó hỗ trợ.
- Mô tả ngắn về điều bằng chứng thể hiện.
- Nguồn gốc hoặc liên kết truy cập và người cung cấp.
- Thời điểm tạo hoặc trích xuất, cùng khoảng thời gian dữ liệu bao phủ.
- Dịch vụ, phiên bản, môi trường, vùng hoặc cấu hình liên quan.
- Giới hạn, giả định, bộ lọc hoặc phần phạm vi chưa được bao phủ.
- Trạng thái review, reviewer và ngày kiểm tra gần nhất.

Không đưa mật khẩu, token, khóa bí mật, dữ liệu cá nhân hoặc thông tin nhạy cảm không cần thiết vào gói ORR. Nếu cần chứng minh một cấu hình bảo mật, hãy dùng bản trích xuất đã che giá trị bí mật nhưng vẫn giữ được các thuộc tính cần kiểm tra. Chỉ chia sẻ bằng chứng cho người có quyền truy cập phù hợp.

### Bước 5: Kiểm tra chất lượng trước khi gửi reviewer

Evidence owner tự kiểm tra xem bằng chứng có đúng dịch vụ, đúng phiên bản và đúng môi trường không; đường dẫn có truy cập được không; thời điểm có phù hợp không; nội dung có trả lời câu hỏi không; và các giới hạn đã được nêu rõ chưa. Điều phối viên kiểm tra tính đầy đủ của hồ sơ, còn reviewer đánh giá mức độ đáp ứng tiêu chí.

### Bước 6: Reviewer xem trước và gửi câu hỏi

Reviewer nên đọc bằng chứng trước cuộc họp, đánh dấu các điểm đã rõ và những nội dung cần trao đổi. Câu hỏi nên trỏ đến mã tiêu chí hoặc bằng chứng, mô tả điều chưa rõ và nêu thông tin cần bổ sung. Câu hỏi chung như “phần monitoring thế nào?” khó phân công và khó xác nhận đã giải quyết.

### Bước 7: Chốt gói tài liệu và chương trình họp

Trước ORR, người điều phối gửi phiên bản hồ sơ đã thống nhất, danh sách điểm chưa rõ, các finding đã biết, agenda, người tham dự và quyết định cần xin ý kiến. Nếu có nội dung trọng yếu vẫn chưa được chứng minh, agenda phải dành thời gian xác định ảnh hưởng và hướng xử lý.

## 5. Đánh giá chất lượng bằng chứng

Một tệp tồn tại chưa có nghĩa là nó chứng minh được điều cần chứng minh. Reviewer nên xem xét các thuộc tính sau và giải thích khi chấp nhận một giới hạn.

| Thuộc tính | Câu hỏi kiểm tra | Dấu hiệu bằng chứng yếu |
|---|---|---|
| **Liên quan (relevance)** | Bằng chứng có trả lời trực tiếp tiêu chí không? | Tài liệu nói về hệ thống chung nhưng không bao phủ dịch vụ đang review. |
| **Đúng phạm vi (scope)** | Đúng dịch vụ, phiên bản, môi trường, vùng và luồng nghiệp vụ không? | Kết quả staging được dùng để khẳng định production mà không nêu khác biệt. |
| **Tính cập nhật (freshness)** | Bằng chứng có phản ánh trạng thái hiện tại hoặc thời điểm phát hành không? | Ảnh chụp cấu hình cũ, runbook lâu chưa rà soát hoặc số liệu của phiên bản trước. |
| **Nguồn gốc (provenance)** | Có biết ai tạo, lấy từ đâu và khi nào không? | Ảnh rời không có nguồn, thời gian hoặc người xác nhận. |
| **Tính đầy đủ (completeness)** | Bằng chứng có bao phủ toàn bộ điều kiện cần kiểm tra không? | Chỉ có thông lượng mà thiếu độ trễ và lỗi trong bài kiểm thử tải. |
| **Khả năng tái kiểm tra (verifiability)** | Reviewer có thể mở nguồn, xem phương pháp hoặc lặp lại phép kiểm tra không? | Kết luận được chép lại nhưng không có dữ liệu hoặc phương pháp hỗ trợ. |
| **Tính nhất quán (consistency)** | Bằng chứng có mâu thuẫn với dashboard, cấu hình hoặc tài liệu khác không? | Tài liệu ghi SLO một giá trị nhưng truy vấn dashboard tính theo định nghĩa khác. |
| **Tính toàn vẹn (integrity)** | Có lý do tin rằng nội dung không bị thay đổi hoặc cắt xén làm sai ý nghĩa không? | Bản trích xuất không rõ nguồn, thiếu phần điều kiện hoặc kết quả thất bại. |
| **Bảo mật và quyền truy cập** | Người nhận có quyền xem và nội dung có được giảm thiểu dữ liệu nhạy cảm không? | Gói bằng chứng chứa token, dữ liệu khách hàng hoặc thông tin không cần cho review. |

Độ mới cần được đánh giá theo bản chất bằng chứng. Một chính sách được phê duyệt có thể vẫn còn hiệu lực trong thời gian dài; một dashboard hoặc lịch on-call có thể thay đổi mỗi ngày. Không nên đặt một ngưỡng tuổi chung cho mọi loại tài liệu. Cần ghi thời điểm, trạng thái và lý do tin rằng bằng chứng còn đại diện cho hệ thống sẽ phát hành.

### Ví dụ: kiểm tra bằng chứng cho SLO

Giả sử tiêu chí yêu cầu nhóm chứng minh tỷ lệ yêu cầu checkout hợp lệ thành công được đo và theo dõi theo SLO. Một ảnh chụp dashboard chỉ hiển thị `99.95%` chưa đủ để reviewer hiểu con số đó. Gói bằng chứng nên có định nghĩa yêu cầu hợp lệ và thành công, truy vấn hoặc cấu hình phép đo, cửa sổ thời gian, dịch vụ/môi trường, khoảng dữ liệu, cách xử lý retry và các ngoại lệ. Nếu truy vấn chỉ đo HTTP 200 nhưng giao dịch chưa chắc được ghi nhận, nhóm phải ghi rõ giới hạn đó và làm rõ liệu phép đo có phản ánh kết quả người dùng cần hay không.

### Ví dụ: kiểm tra bằng chứng cho restore test

Một tài liệu ghi “backup thành công” chỉ chứng minh tác vụ sao lưu đã báo thành công theo cơ chế của nó. Để chứng minh khả năng khôi phục, cần kết quả restore test: bản sao lưu được chọn, thời điểm dữ liệu, môi trường khôi phục, các bước thực hiện, tính toàn vẹn dữ liệu được kiểm tra, thời gian khôi phục và sai lệch so với RTO/RPO. Nếu chỉ khôi phục một phần dữ liệu, cần ghi rõ phạm vi để reviewer không suy rộng kết luận.

## 6. Ghi nhận điểm chưa rõ và yêu cầu làm rõ

Điểm chưa rõ cần được ghi ngay khi phát hiện, không đợi đến buổi ORR. Việc ghi nhận sớm giúp xác định người có câu trả lời, thu thập đúng bằng chứng và tránh biến giả định thành kết luận.

### Phân loại điểm chưa rõ

| Loại | Mô tả | Ví dụ |
|---|---|---|
| Thiếu bằng chứng | Chưa tìm thấy dữ liệu cần thiết để kiểm tra tiêu chí. | Chưa có kết quả thử cảnh báo đến người trực. |
| Thiếu định nghĩa | Các bên chưa thống nhất ý nghĩa hoặc cách tính. | “Checkout thành công” chưa nói rõ giao dịch đã được xác nhận hay chỉ nhận HTTP 200. |
| Thiếu phạm vi | Có dữ liệu nhưng chưa rõ nó bao phủ thành phần hoặc môi trường nào. | Kết quả load test không cho biết đã bật autoscaling hay dùng cấu hình gần production chưa. |
| Bằng chứng mâu thuẫn | Hai nguồn đưa ra kết quả khác nhau. | Runbook ghi một ngưỡng cảnh báo nhưng cấu hình hiện tại dùng ngưỡng khác. |
| Chưa rõ trách nhiệm | Chưa xác định ai sở hữu quyết định hoặc hành động. | Không rõ nhóm nào chịu trách nhiệm khi nhà cung cấp thanh toán lỗi. |
| Chưa rõ rủi ro hoặc quyết định | Có vấn đề nhưng chưa đánh giá tác động hoặc chưa có người chấp nhận. | Restore test chưa đạt RTO nhưng chưa có quyết định về điều kiện phát hành. |

### Cấu trúc một yêu cầu làm rõ tốt

Một clarification nên ngắn, trung lập và có thể hành động. Hãy ghi:

1. **Mã tham chiếu:** tiêu chí, yêu cầu hoặc mã bằng chứng liên quan.
2. **Điều đã biết:** mô tả dữ liệu hiện có và nguồn của nó.
3. **Điểm chưa rõ:** phát biểu chính xác phần còn thiếu, mơ hồ hoặc mâu thuẫn.
4. **Câu hỏi cần trả lời:** yêu cầu người nhận xác nhận một định nghĩa, phạm vi, kết quả hoặc quyết định cụ thể.
5. **Bằng chứng cần bổ sung:** loại dữ liệu, cấu hình, phép thử hoặc tài liệu có thể giải quyết câu hỏi.
6. **Người phụ trách và hạn:** một người theo dõi chính, người hỗ trợ nếu cần và thời điểm cần phản hồi.
7. **Ảnh hưởng:** tiêu chí readiness, người dùng hoặc quyết định nào có thể bị tác động nếu chưa làm rõ.

Ví dụ:

> **CL-014 — Cách tính checkout thành công**  
> Điều đã biết: dashboard hiện tính phản hồi HTTP 200 từ API checkout.  
> Điểm chưa rõ: chưa xác nhận chỉ số có yêu cầu đơn hàng được ghi nhận bền vững hay không.  
> Câu hỏi: SLI hiện tại có loại trừ trường hợp API trả 200 nhưng ghi đơn thất bại hoặc trạng thái chưa xác định không?  
> Cần bổ sung: định nghĩa SLI, truy vấn đo và một số trường hợp kiểm thử đối chiếu.  
> Người phụ trách: owner của checkout SLI.  
> Ảnh hưởng: kết luận về SLO checkout có thể không phản ánh đúng kết quả người dùng.

Không nên viết câu hỏi mang tính quy kết như “tại sao nhóm không làm đúng?”. Hãy mô tả bằng chứng đang có, khoảng trống cần giải quyết và quyết định phụ thuộc vào câu trả lời. Nếu chưa biết người chịu trách nhiệm, điều phối viên cần chỉ định người điều phối tìm owner thay vì để mục đó vô chủ.

### Trạng thái xử lý clarification

- **Open:** đã ghi nhận, chưa có câu trả lời đầy đủ.
- **Assigned:** đã chỉ định người phụ trách và hạn.
- **Answered:** đã có phản hồi, đang chờ kiểm tra bằng chứng hoặc xác nhận.
- **Resolved:** reviewer xác nhận câu hỏi đã được giải quyết trong phạm vi yêu cầu.
- **Converted to finding:** câu hỏi làm lộ ra một thiếu sót hoặc rủi ro cần được quản lý như finding.
- **Deferred:** được hoãn có lý do, người chấp nhận và thời điểm xem xét lại.

Một câu trả lời bằng lời có thể giải thích bối cảnh nhưng chưa chắc giải quyết được câu hỏi. Chỉ chuyển sang `Resolved` khi thông tin và bằng chứng liên quan đã được reviewer kiểm tra. Nếu câu hỏi cho thấy kiểm soát chưa tồn tại hoặc không hoạt động, cần chuyển thành finding thay vì đóng bằng một lời giải thích.

## 7. Phân biệt bằng chứng, clarification và finding

Ba loại bản ghi này có liên quan nhưng phục vụ mục đích khác nhau:

| Bản ghi | Dùng khi nào? | Nội dung cốt lõi | Kết quả mong đợi |
|---|---|---|---|
| **Evidence record** | Có tài liệu hoặc dữ liệu hỗ trợ việc kiểm tra một tiêu chí. | Nguồn, phạm vi, thời điểm, owner, tiêu chí liên quan và trạng thái review. | Reviewer có thể xác minh nhận định. |
| **Clarification** | Chưa đủ thông tin để hiểu hoặc đánh giá một nội dung. | Câu hỏi, điều đã biết, phần chưa rõ, người trả lời và hạn. | Có câu trả lời kèm bằng chứng hoặc được chuyển thành finding. |
| **Finding** | Đã xác định một tiêu chí chưa đạt, một kiểm soát thiếu hoặc một rủi ro cần xử lý. | Mô tả, tác động, mức độ, hành động, owner, hạn và trạng thái. | Có khắc phục hoặc quyết định chấp nhận rủi ro đúng thẩm quyền. |

Ví dụ: reviewer thấy chưa có bằng chứng kiểm thử cảnh báo nên tạo clarification yêu cầu kết quả thử định tuyến. Nếu nhóm thực hiện kiểm tra và xác nhận cảnh báo không đến người trực, nội dung đó trở thành finding. Nếu cảnh báo hoạt động nhưng chỉ gửi đến một nhóm đã giải thể, finding cần mô tả tác động và biện pháp sửa. Không nên đánh dấu tiêu chí đạt chỉ vì câu hỏi đã được trả lời.

### Ghi nhận finding có thể theo dõi

Một finding nên có tối thiểu:

- Mã và tiêu chí liên quan.
- Mô tả sự kiện hoặc kiểm soát chưa đạt, kèm bằng chứng hỗ trợ.
- Tác động tiềm tàng đến người dùng, độ tin cậy, dữ liệu hoặc khả năng phục hồi.
- Mức độ ưu tiên theo mô hình của tổ chức và lý do xếp mức.
- Hành động khắc phục hoặc biện pháp giảm thiểu.
- Một owner chịu trách nhiệm, người hỗ trợ và hạn hoàn thành.
- Cách kiểm tra điều kiện đóng.
- Quyết định chấp nhận rủi ro, nếu có, cùng người có thẩm quyền, phạm vi và thời hạn xem xét.

Finding chỉ nên đóng khi có bằng chứng xác nhận hành động đã hoàn tất và tiêu chí liên quan đã được đáp ứng hoặc có quyết định thay thế được phê duyệt. Việc tạo ticket hoặc chuyển trạng thái sang “in progress” không tự làm giảm rủi ro.

## 8. Tổ chức evidence register và clarification log

Evidence register là danh mục trung tâm để biết mỗi tiêu chí đang được chứng minh bằng tài liệu nào, ai cung cấp và reviewer đã kiểm tra đến đâu. Clarification log là danh sách câu hỏi còn mở và cách xử lý. Hai danh mục có thể được quản lý trong cùng công cụ, nhưng cần phân biệt loại bản ghi và trạng thái.

### Mẫu evidence register

| Evidence ID | Tiêu chí | Mô tả / nguồn | Evidence owner | Thời điểm / phạm vi | Reviewer | Trạng thái |
|---|---|---|---|---|---|---|
| EV-OWN-01 | Ownership | Hồ sơ dịch vụ và lịch trực | Service owner | Bản hiện hành, production | Reviewer A | Accepted |
| EV-SLO-02 | SLI/SLO | Định nghĩa SLI và truy vấn đo | SLO owner | 30 ngày, checkout | Reviewer B | Under review |
| EV-OBS-03 | Alerting | Cấu hình cảnh báo và kết quả thử định tuyến | Observability owner | Phiên bản cấu hình ghi rõ | Reviewer A | Needs clarification |
| EV-REC-04 | Recovery | Kết quả restore test | Data/platform owner | Phạm vi dữ liệu thử nghiệm ghi rõ | Reviewer C | Submitted |

Các mã trên là ví dụ. Tổ chức có thể dùng quy ước ID khác, miễn là duy nhất và có thể liên kết giữa tiêu chí, bằng chứng, câu hỏi và finding. Nên lưu liên kết đến nguồn gốc thay vì tạo nhiều bản sao không rõ phiên bản. Nếu cần đóng gói bản sao, phải ghi ngày trích xuất và nơi lưu bản chính.

### Mẫu clarification log

| Clarification ID | Tham chiếu | Câu hỏi / điểm chưa rõ | Người phụ trách | Hạn | Ảnh hưởng | Trạng thái |
|---|---|---|---|---|---|---|
| CL-014 | EV-SLO-02 | SLI có phản ánh đơn hàng đã được ghi nhận bền vững không? | SLO owner | Trước ngày review | Độ tin cậy của kết luận SLO | Open |
| CL-015 | EV-OBS-03 | Cấu hình thử có giống định tuyến production không? | Observability owner | Trước ngày review | Khả năng cảnh báo đúng người | Assigned |

Không cần sao chép toàn bộ tài liệu vào register. Danh mục chỉ cần đủ thông tin để reviewer tìm được nguồn, hiểu phạm vi và biết ai có thể giải thích. Với dữ liệu thay đổi thường xuyên, nên ghi phiên bản hoặc thời điểm trích xuất để người đọc không vô tình đánh giá một trạng thái đã cũ.

### Ví dụ cấu trúc một evidence record

```yaml
evidence_id: EV-OBS-03
criterion_id: ORR-ALERT-02
title: Kết quả kiểm tra định tuyến cảnh báo checkout
source: "Liên kết đến cấu hình và bản ghi thử trong hệ thống nội bộ"
evidence_owner: "Observability owner"
captured_at: "2026-11-30T09:30:00+07:00"
scope:
  service: checkout
  environment: staging
  version: "release-candidate"
limitations:
  - "Cần xác nhận tuyến nhận cảnh báo staging tương đương production"
review:
  status: needs_clarification
  reviewer: "Reviewer A"
```

Đây là ví dụ minh họa cách ghi metadata, không phải định dạng bắt buộc. Không đưa bí mật truy cập hoặc dữ liệu khách hàng vào trường mô tả. Nếu một bằng chứng có nhiều phạm vi hoặc nhiều phiên bản, hãy tách bản ghi hoặc ghi rõ từng phạm vi để không làm reviewer hiểu nhầm.

## 9. Lịch chuẩn bị và tiêu chí sẵn sàng trước cuộc họp

Một lịch chuẩn bị có thể được tổ chức theo các mốc tương đối như sau:

| Thời điểm tham khảo | Hoạt động | Kết quả cần có |
|---|---|---|
| T-10 đến T-7 ngày | Chốt phạm vi, tiêu chí, reviewer và evidence owner. | Danh sách yêu cầu bằng chứng, owner và hạn cung cấp. |
| T-7 đến T-4 ngày | Thu thập tài liệu, dữ liệu và kết quả kiểm thử. | Evidence register có nguồn, phạm vi và thời điểm. |
| T-4 đến T-2 ngày | Reviewer xem trước, gửi clarification và xác định finding sơ bộ. | Clarification log, danh sách finding và câu hỏi cho cuộc họp. |
| T-2 đến T-1 ngày | Bổ sung bằng chứng, xác nhận rủi ro còn mở và chốt agenda. | Gói review có phiên bản, người tham dự và quyết định cần đưa ra. |
| Ngày ORR | Xác minh điểm trọng yếu, thảo luận rủi ro và ghi quyết định. | Biên bản, kết luận theo tiêu chí và action register. |
| Sau ORR | Phân công hành động, theo dõi hạn và xác minh điều kiện đóng. | Finding được cập nhật và quyết định được lưu vết. |

Trước khi gửi lời mời họp hoặc chốt agenda, facilitator nên kiểm tra:

- Phạm vi dịch vụ, phiên bản và tiêu chí đánh giá đã được xác nhận.
- Các tiêu chí trọng yếu có evidence owner và bằng chứng hoặc trạng thái thiếu rõ ràng.
- Liên kết nguồn mở được với reviewer dự kiến; quyền truy cập đã được kiểm tra.
- Bằng chứng có thông tin về thời điểm, phạm vi, phiên bản và giới hạn cần thiết.
- Các mâu thuẫn và câu hỏi chưa giải quyết đã có người phụ trách và hạn.
- Finding đã biết có mô tả tác động, mức độ, hành động và người chịu trách nhiệm.
- Người có thẩm quyền cho các quyết định rủi ro hoặc go/no-go đã được xác định.
- Nội dung nhạy cảm đã được xử lý phù hợp trước khi chia sẻ.

Nếu một tiêu chí trọng yếu chưa có bằng chứng, hãy nêu rõ trong agenda và thông báo cho decision owner trước cuộc họp. Tổ chức có thể quyết định tiếp tục review để làm rõ hoặc hoãn quyết định triển khai; điều đó phụ thuộc vào quy tắc và thẩm quyền của tổ chức. Không nên trình bày một mục “chưa biết” như thể đã được xác minh.

## 10. Điều hành việc làm rõ trong buổi ORR

Trong cuộc họp, facilitator cần giữ thảo luận gắn với tiêu chí và bằng chứng. Với mỗi điểm chưa rõ, nhóm nên thống nhất:

1. Dữ liệu hiện có chứng minh được điều gì?
2. Phần nào vẫn là giả định hoặc chưa được kiểm tra?
3. Nếu giả định sai, tác động đến người dùng hoặc vận hành là gì?
4. Cần bằng chứng hoặc phép thử nào để kết luận?
5. Ai chịu trách nhiệm và khi nào có thể hoàn thành?
6. Có cần dừng quyết định, bổ sung điều kiện hay chuyển sang quy trình chấp nhận rủi ro không?

Facilitator nên ghi nhận kết luận bằng câu ngắn, có tham chiếu. Ví dụ: “EV-OBS-03 chứng minh cảnh báo được gửi đến kênh staging; chưa có bằng chứng xác nhận tuyến production. Observability owner kiểm tra cấu hình production trước ngày X; tiêu chí alert routing giữ trạng thái needs clarification đến khi reviewer xác minh.” Cách ghi này làm rõ điều đã biết, điều chưa biết, người phụ trách và điều kiện đóng.

Nếu cuộc họp phát hiện một vấn đề mới, hãy tạo clarification hoặc finding ngay trong action log. Tránh ghi các quyết định quan trọng chỉ trong ghi chú cá nhân hoặc phần chat không được liên kết với hồ sơ ORR.

## 11. Các lỗi thường gặp khi chuẩn bị bằng chứng

**Gửi nhiều tài liệu nhưng không liên kết với tiêu chí.** Reviewer phải tự đoán tài liệu chứng minh điều gì. Hãy ghi mã tiêu chí và mô tả ngắn cho từng bằng chứng.

**Dùng ảnh chụp không có nguồn hoặc thời điểm.** Ảnh có thể bị cũ hoặc thuộc môi trường khác. Hãy kèm liên kết, thời điểm, phiên bản và phạm vi.

**Đồng nhất việc gửi tài liệu với việc đạt tiêu chí.** `Submitted` chỉ là đã nộp. Reviewer phải kiểm tra nội dung và ghi trạng thái xác minh.

**Dùng kết quả staging để kết luận production mà không giải thích khác biệt.** Cần nêu cấu hình tương đương ở điểm nào, khác ở điểm nào và phần nào vẫn chưa được chứng minh.

**Đóng câu hỏi bằng lời giải thích không có bằng chứng.** Nếu câu hỏi yêu cầu xác nhận hành vi kỹ thuật, cần dữ liệu, cấu hình hoặc kết quả thử phù hợp.

**Để câu hỏi không có người theo dõi.** Mỗi clarification cần một owner chính và thời hạn; nếu chưa biết chuyên gia phù hợp, facilitator chịu trách nhiệm tìm đúng owner.

**Gộp clarification và finding.** Câu hỏi chưa rõ chưa chắc là lỗi; finding là vấn đề đã xác định cần khắc phục hoặc chấp nhận rủi ro. Phân biệt chúng giúp ưu tiên chính xác.

**Không ghi giới hạn của bằng chứng.** Một phép thử có phạm vi hẹp không thể chứng minh mọi tải hoặc mọi vùng. Hãy ghi giới hạn để kết luận không vượt quá dữ liệu.

**Chia sẻ dữ liệu nhạy cảm quá mức.** Gói ORR chỉ nên chứa dữ liệu cần thiết, đã che bí mật và được chia sẻ theo quyền truy cập phù hợp.

**Không cập nhật hồ sơ sau khi có thay đổi.** Khi cấu hình, phiên bản hoặc phụ thuộc thay đổi, bằng chứng cũ có thể không còn đại diện. Cần đánh giá lại tiêu chí và thay thế hoặc bổ sung bản ghi tương ứng.

## 12. Duy trì khả năng truy vết sau ORR

Việc thu thập bằng chứng không kết thúc khi cuộc họp kết thúc. Biên bản ORR cần liên kết đến evidence register, clarification log, finding và quyết định. Mỗi hành động cần owner, hạn, điều kiện hoàn tất và bằng chứng đóng. Nếu rủi ro được chấp nhận, hồ sơ phải nêu người chấp nhận, lý do, phạm vi, biện pháp giảm thiểu và thời điểm xem xét lại.

Khi hành động được hoàn tất, reviewer hoặc người được phân công xác minh bằng chứng mới, cập nhật trạng thái và ghi lại ngày kiểm tra. Khi dịch vụ đổi phiên bản, SLO, kiến trúc, nhà cung cấp, lịch trực hoặc quy trình phục hồi, service owner cần xác định bằng chứng nào đã lỗi thời và yêu cầu cập nhật.

Một hồ sơ ORR có thể truy vết cho phép người tiếp nhận sau này hiểu vì sao nhóm kết luận dịch vụ sẵn sàng, những rủi ro nào đã được chấp nhận và điều kiện nào phải được kiểm tra lại. Đó là cơ sở để vận hành có trách nhiệm và duy trì độ tin cậy trong suốt vòng đời dịch vụ.
