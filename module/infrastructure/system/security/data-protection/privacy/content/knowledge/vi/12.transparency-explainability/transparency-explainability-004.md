# Giải thích vừa đủ cho từng đối tượng

**Chương:** Minh bạch và giải thích  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một nền tảng học trực tuyến dự đoán học viên có nguy cơ không hoàn thành khóa. Khi người học hỏi “Vì sao tôi nhận lời nhắc học này?”, một bản mô tả hàng trăm trang về mô hình máy học không giúp họ hiểu hơn. Nhưng câu trả lời “Vì hệ thống đánh giá bạn cần hỗ trợ” lại không cho biết hệ thống đã dùng dữ liệu gì, kết quả có được gửi cho ai hay người học có thể làm gì nếu thông tin sai. Trong khi đó, kỹ sư cần phiên bản thuật toán và nguồn đặc trưng để kiểm tra lỗi; bộ phận Privacy cần mục đích, căn cứ xử lý và tác động; quản trị viên doanh nghiệp chỉ nên được xem dữ liệu trong phạm vi quyền đã xác định.

**Giải thích vừa đủ cho từng đối tượng** là thiết kế nội dung minh bạch phù hợp với **vai trò, quyền được biết, mục tiêu hành động và khả năng hiểu** của người nhận. “Vừa đủ” **không có nghĩa là giấu bớt những thông tin bắt buộc**. Đó là việc đưa **thông tin cốt lõi đúng và dễ hiểu**, sắp xếp thành nhiều lớp, bổ sung chiều sâu cho người cần xử lý hoặc kiểm chứng, đồng thời bảo vệ dữ liệu cá nhân của người khác, bí mật an toàn hệ thống và phạm vi phân quyền.

> **Lưu ý phạm vi:** Những nghĩa vụ cụ thể về thông báo, giải thích quyết định tự động, quyền của cá nhân, bảo mật và cách phản hồi cơ quan có thẩm quyền thay đổi theo pháp luật và bối cảnh. Một số chế độ như GDPR có yêu cầu riêng đối với thông tin xử lý và một số quyết định tự động; không suy ra mọi hệ thống hoặc mọi gợi ý AI đều chịu cùng một nghĩa vụ. Bài học là hướng dẫn thiết kế và quản trị, không thay thế việc rà soát yêu cầu pháp lý áp dụng cho tổ chức.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **minh bạch (transparency)**, **khả năng giải thích (explainability)**, **khả năng kiểm chứng (auditability)** và **khả năng hành động (actionability)**.
2. Xác định những nhóm người nhận giải thích khác nhau và nhu cầu/giới hạn của từng nhóm.
3. Thiết kế **thông tin cốt lõi chung** và các **lớp giải thích bổ sung** mà không làm sai lệch nội dung hay bỏ sót nghĩa vụ bắt buộc.
4. Viết ví dụ giải thích phù hợp cho học viên, khách hàng doanh nghiệp, hỗ trợ, kỹ thuật và bộ phận quyền riêng tư.
5. Trình bày giới hạn của giải thích AI, tính bất định, dữ liệu đầu vào, hệ quả và cách yêu cầu sửa hoặc xem xét khi phù hợp.
6. Kiểm tra chất lượng giải thích bằng câu hỏi thực tế, phân quyền, minh bạch vòng đời và bằng chứng vận hành.

## 2. “Vừa đủ” được đánh giá bằng điều gì?

Một lời giải thích được coi là đủ khi **đúng với hoạt động thực**, người nhận **hiểu được những điểm cần biết**, **không bị dẫn đến nhận định sai**, và có thể **thực hiện hành động hoặc kiểm tra trách nhiệm** phù hợp với vai trò của mình.

| Tiêu chí | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Chính xác** | Nội dung có khớp dữ liệu và hoạt động thực tế? | Không nói “chúng tôi không chia sẻ” nếu hệ thống đang gửi tiến độ cho nhà cung cấp hoặc quản trị viên có quyền. |
| **Đầy đủ trong phạm vi áp dụng** | Có bỏ sót mục đích, dữ liệu, bên nhận, thời hạn, quyền hoặc thông tin quan trọng theo quy định? | Nêu dữ liệu học tập được dùng để tạo gợi ý, không chỉ nói “AI cải thiện trải nghiệm”. |
| **Dễ hiểu** | Người nhận có thể diễn đạt lại bằng ngôn ngữ của họ? | “Bài gần nhất bạn hoàn thành” dễ hiểu hơn “biến trạng thái học `completion_state`”. |
| **Có liên quan** | Nội dung giúp giải quyết câu hỏi hoặc trách nhiệm cụ thể? | Kỹ sư cần nguồn dữ liệu, phiên bản mô hình và log thay vì câu khẩu hiệu “AI công bằng”. |
| **Có thể hành động** | Người nhận biết bước tiếp theo hoặc kênh hỗ trợ/quyền của mình? | Nêu nơi sửa tiến độ, thay đổi lựa chọn, gửi yêu cầu hoặc liên hệ hỗ trợ. |
| **Đúng phạm vi quyền** | Có tiết lộ dữ liệu cá nhân, bí mật bảo mật hoặc thông tin ngoài thẩm quyền không? | Quản lý doanh nghiệp A không được xem học viên của doanh nghiệp B chỉ vì cần báo cáo. |
| **Có thể kiểm chứng** | Có nguồn, Owner, phiên bản và bằng chứng cho nhận định quan trọng? | Báo cáo sự cố nêu quyết định, thời điểm và kết quả đã xác minh, không tự tuyên bố “đã xóa mọi nơi”. |

**Không có một độ dài chuẩn duy nhất.** Giải thích 40 từ có thể đủ cho một nút bật/tắt tính năng đơn giản; một quyết định ảnh hưởng đến cơ hội học tập hoặc việc làm có thể cần nội dung, quá trình đánh giá và kênh phản hồi sâu hơn. Độ dài không thay thế chất lượng.

### Hai cực đoan cần tránh

- **Quá ít:** “Hệ thống quyết định theo thuật toán”, “Chúng tôi giữ dữ liệu khi cần” hoặc “Bạn không đạt vì điểm thấp” mà không nêu phạm vi, nguyên nhân có thể kiểm chứng và đường xử lý.
- **Quá nhiều, không cấu trúc:** đổ toàn bộ đặc tả dữ liệu, nhật ký hoặc công thức mô hình cho người dùng; họ không tìm được câu trả lời thiết yếu, đồng thời có nguy cơ lộ dữ liệu hoặc gây hiểu nhầm.

Thiết kế nhiều lớp giúp tránh cả hai: **nội dung cốt lõi luôn có**, phần kỹ thuật hoặc thủ tục sâu hơn được cung cấp cho người có nhu cầu và quyền tương ứng.

## 3. Bốn khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Minh họa |
|---|---|---|
| **Minh bạch (transparency)** | Tổ chức xử lý loại dữ liệu nào, vì sao, bởi ai, trong bao lâu, với quyền nào? | Thông báo quyền riêng tư nêu việc sử dụng tiến độ học để gợi ý bài tiếp theo. |
| **Giải thích (explainability)** | Cách xử lý hoặc kết quả cụ thể hình thành như thế nào, trong mức có thể và cần thiết? | “Lời nhắc được tạo vì khóa sắp đến hạn và hệ thống chưa ghi nhận hoàn thành phần cuối.” |
| **Khả năng kiểm chứng (auditability)** | Có thể xác minh sự kiện, quy tắc, dữ liệu và phiên bản đã tạo kết quả không? | Lưu mã sự kiện, phiên bản quy tắc, thời điểm và kết quả job để điều tra. |
| **Khả năng hành động (actionability)** | Người nhận cần làm gì khi dữ liệu sai hoặc không đồng ý với kết quả? | “Kiểm tra tiến độ tại mục Học tập hoặc gửi yêu cầu hỗ trợ nếu bạn đã hoàn thành.” |

Giải thích không phải lúc nào cũng là tiết lộ mã nguồn hay hệ số mô hình. Ngược lại, một sơ đồ mô hình đẹp không chứng minh hệ thống đã minh bạch về mục đích, căn cứ xử lý, bên nhận hoặc quyền của người học.

**Các khái niệm liên quan:** thông báo quyền riêng tư thường mô tả **hoạt động xử lý**; giải thích một kết quả cá nhân mô tả **điều gì xảy ra trong một trường hợp**; báo cáo kiểm toán mô tả **quy tắc và bằng chứng để kiểm tra trách nhiệm**. Ba tài liệu có thể chia sẻ dữ kiện nhưng khác cấu trúc, độ sâu và đối tượng.

## 4. Bản đồ các nhóm người nhận và quyền cần biết

“Đối tượng” không chỉ là vai trò công việc. Cần xét **quan hệ với dữ liệu**, **thẩm quyền**, **mức chịu ảnh hưởng**, **khả năng hiểu** và **mục tiêu của yêu cầu**.

| Nhóm người nhận | Câu hỏi thường gặp | Nội dung ưu tiên | Giới hạn phải giữ |
|---|---|---|---|
| **Học viên/người dùng cá nhân** | Dữ liệu của tôi được dùng thế nào? Vì sao có gợi ý/cảnh báo này? | Mục đích, nhóm dữ liệu, kết quả, bên nhận, thời hạn/tiêu chí, quyền và cách sửa hoặc yêu cầu hỗ trợ. | Không tiết lộ hồ sơ học viên khác. |
| **Người được đại diện/người giám hộ khi phù hợp** | Dữ liệu nào của trẻ hoặc người được đại diện đang được xử lý? | Ngôn ngữ phù hợp tuổi, tác động, quyền và kênh hỗ trợ, kiểm tra tư cách đại diện. | Không mặc định mọi người thân đều có quyền xem. |
| **Quản trị viên khách hàng B2B** | Vì sao hệ thống xuất báo cáo này và ai thuộc phạm vi? | Mục đích đào tạo, trường báo cáo, chương trình/tenant, thời hạn, trách nhiệm và giới hạn chia sẻ. | Không hiển thị dữ liệu B2C hoặc tenant khác ngoài quyền đã xác định. |
| **Đội hỗ trợ (Support)** | Cần giải thích sự cố hoặc yêu cầu của cá nhân ra sao? | Trạng thái xử lý, câu trả lời đã kiểm chứng, hướng sửa và đường chuyển cấp. | Không có quyền tự xem mọi trường hoặc công bố nhận định chưa xác minh. |
| **Product/Business Owner** | Tính năng phục vụ kết quả gì và gây tác động nào? | Mục đích, đối tượng, dữ liệu cần thiết, trải nghiệm, lựa chọn và chỉ số chất lượng. | Không dùng ngôn ngữ marketing thay cho đánh giá quyền riêng tư. |
| **Kỹ sư, Data/AI, SRE** | Hệ thống xử lý dựa trên quy tắc nào, phiên bản nào, dữ liệu từ đâu? | Sơ đồ luồng, schema, feature lineage, event, truy cập, kiểm thử, log có giới hạn và retention. | Phân quyền theo nhiệm vụ, tránh log dữ liệu cá nhân dư thừa. |
| **Privacy/Legal/DPO hoặc đầu mối tương ứng** | Có căn cứ, minh bạch, minimization và quyền phù hợp không? | Hồ sơ mục đích, đánh giá căn cứ, bên nhận, luật áp dụng, rủi ro, quyền và bằng chứng. | Truy cập theo nguyên tắc cần biết, không mặc định xem toàn bộ nội dung riêng tư. |
| **Security/Incident Response** | Có vi phạm, ai bị ảnh hưởng và biện pháp nào đã được thực hiện? | Phạm vi, thời điểm, hệ thống, đường lan truyền và bằng chứng kỹ thuật cần cho điều tra. | Bảo vệ chi tiết khai thác và dữ liệu bên thứ ba; áp quy trình thông báo khi có nghĩa vụ. |
| **Kiểm toán/đơn vị giám sát có thẩm quyền** | Có bằng chứng chứng minh hoạt động và quyết định? | Quy trình, kiểm soát, nhật ký, phiên bản, đánh giá và kết quả trong phạm vi thẩm quyền. | Cung cấp đúng phạm vi yêu cầu và căn cứ; không mở rộng truy cập vô điều kiện. |
| **Nhà cung cấp/bên xử lý theo chỉ dẫn** | Cần làm gì và không được dùng dữ liệu cho việc gì? | Mục đích theo hợp đồng, dữ liệu tối thiểu, chỉ dẫn, an toàn, lưu giữ/xóa và báo cáo. | Không được tự biến dữ liệu nhận được thành tài nguyên cho mục đích riêng khi chưa được đánh giá hợp lệ. |

**Lưu ý:** bảng không tự xác lập quyền pháp lý cho từng vai trò. Ví dụ, việc là “quản lý” không đồng nghĩa có quyền truy cập mọi dữ liệu của nhân viên. Phải xác định quyền theo luật, hợp đồng, mục đích, vai trò và ngữ cảnh xử lý cụ thể.

## 5. Một lõi thông tin chung, nhiều lớp giải thích

Phân tầng giải thích không phải là tạo các “sự thật” khác nhau cho các nhóm người nhận. Các lớp phải dựa trên **cùng một hoạt động xử lý thực tế** và không mâu thuẫn.

### Lớp 1 — Trả lời nhanh đúng bối cảnh

Trong màn hình sản phẩm hoặc thông điệp gửi cho cá nhân, ưu tiên: **điều gì đang xảy ra**, **vì sao**, **dữ liệu chính nào**, **người đó có thể làm gì**. Ví dụ:

> Bạn nhận được nhắc học vì khóa PRIV-101 sắp đến hạn và tiến độ của bạn chưa ghi nhận hoàn tất. Chúng tôi dùng trạng thái hoàn thành và hạn của khóa để gửi lời nhắc. Nếu tiến độ không đúng, bạn có thể kiểm tra tại trang Học tập hoặc liên hệ hỗ trợ.

Đây là **ví dụ giả định**. Không nên gửi thông tin chi tiết tiến độ qua kênh không bảo đảm đúng người nhận.

### Lớp 2 — Giải thích hoạt động xử lý và quyền riêng tư

Người dùng có thể mở phần chi tiết để biết: loại dữ liệu, nguồn, mục đích, căn cứ khi cần, người nhận, tiêu chí lưu giữ, quyền/lựa chọn, kênh hỗ trợ và tình trạng xử lý khi có yêu cầu. Lớp này có thể là bảng theo hoạt động, trang quyền riêng tư hoặc phần giải thích gắn với tính năng.

### Lớp 3 — Giải thích trường hợp hoặc quyết định cụ thể

Khi cá nhân hỏi “Vì sao **tôi** nhận cảnh báo này?” hoặc phản đối một kết quả, có thể cần giải thích **đầu vào liên quan, quy tắc/mô hình, thời điểm và giới hạn của kết luận**, phù hợp quyền và luật áp dụng. Nội dung phải phân biệt **dữ kiện xác minh được** với **suy luận có bất định**.

### Lớp 4 — Bằng chứng và đặc tả nội bộ được phân quyền

Kỹ thuật, Privacy, Security và kiểm toán cần bản đồ dữ liệu, phiên bản logic, chính sách, sự kiện, kiểm thử, quyết định và biện pháp khắc phục. Không dùng lớp này làm lý do từ chối cung cấp **thông tin cá nhân có quyền được nhận** ở các lớp trước.

~~~mermaid
flowchart TD
    A["Một hoạt động xử lý có nguồn và Owner rõ ràng"] --> B["Lõi dữ kiện nhất quán: mục đích, dữ liệu, tác động"]
    B --> C["Lớp 1: câu trả lời ngắn, đúng bối cảnh"]
    B --> D["Lớp 2: thông báo và quyền"]
    B --> E["Lớp 3: giải thích kết quả/trường hợp cụ thể"]
    B --> F["Lớp 4: bằng chứng kỹ thuật/kiểm toán"]
    C --> G["Người dùng cần biết và hành động"]
    D --> G
    E --> G
    F --> H["Nhân sự được phân quyền và chủ thể có thẩm quyền khi áp dụng"]
~~~

## 6. Giải thích ở đúng thời điểm trong vòng đời dữ liệu

**Một bản thông báo đăng trên website không giải quyết mọi tình huống.** Thời điểm và kênh giải thích phải phản ánh cách dữ liệu được thu và sử dụng.

| Giai đoạn | Khi nào cần xem xét giải thích | Ví dụ diễn đạt |
|---|---|---|
| **Trước hoặc tại điểm thu** | Biểu mẫu, SDK, cookie, tài khoản, tệp tải lên. | “Chúng tôi cần email để tạo tài khoản và gửi thông báo dịch vụ; bản tin quảng bá có lựa chọn riêng nếu phù hợp.” |
| **Bắt đầu xử lý theo mục đích** | Khi kích hoạt phân tích hoặc gợi ý mới. | “Nếu bật gợi ý nâng cao, hệ thống sử dụng những khóa đã hoàn tất để sắp xếp khóa nên học tiếp.” |
| **Khi chia sẻ/báo cáo** | Dữ liệu chuyển cho đơn vị hỗ trợ hoặc quản trị viên B2B có quyền. | “Tiến độ khóa do doanh nghiệp phân công có thể xuất hiện trong báo cáo đào tạo của doanh nghiệp trong phạm vi đã xác định.” |
| **Khi tạo kết quả ảnh hưởng tới cá nhân** | Cảnh báo, phân loại, đề xuất hoặc quyết định tự động. | “Cảnh báo được tạo từ trạng thái bài chưa hoàn thành và hạn được cấu hình; đây là tín hiệu hỗ trợ, không phải kết luận về năng lực.” |
| **Khi thay đổi mục đích/bên nhận** | Tính năng mới, tích hợp mới, phân tích lại dữ liệu cũ. | Mô tả điều gì thay đổi, dữ liệu nào, hệ quả và lựa chọn/quyền nếu có. |
| **Khi cá nhân thực hiện quyền** | Truy cập, chỉnh sửa, phản đối, rút đồng ý, xóa/hạn chế. | Giải thích phạm vi đã xử lý, phần còn chờ và ngoại lệ có căn cứ khi áp dụng. |
| **Khi hết hạn lưu hoặc sau xóa** | Đóng tài khoản, retention, xử lý bản sao. | Nêu chính xác dữ liệu nào đã xóa, còn lưu do nghĩa vụ nào và tiêu chí hoàn tất. |

**Quy tắc thực hành:** giải thích **đủ sớm để người liên quan hiểu trước tác động** khi luật đòi hỏi, và cập nhật khi hoạt động thay đổi. Không tự cho rằng chỉnh sửa trang thông báo sau khi tính năng đã hoạt động sẽ hợp thức hóa mọi xử lý trước đó.

## 7. Viết cho học viên hoặc người sử dụng cá nhân

Đối với người học, câu trả lời thường cần gắn với **một sự kiện của họ**, có ngôn ngữ đời thường, giới hạn của kết luận và đường hành động.

### Một mẫu câu có cấu trúc

> **Điều gì xảy ra:** [kết quả hoặc thông báo người học đang thấy].  
> **Vì sao:** [dữ liệu và quy tắc có liên quan, ở mức chính xác và có thể kiểm chứng].  
> **Ai có thể thấy:** [nhóm người nhận nếu liên quan].  
> **Bạn có thể làm gì:** [cập nhật, thay đổi lựa chọn, yêu cầu hỗ trợ hoặc quyền theo quy định].

Ví dụ, thay vì “Tài khoản của bạn bị hệ thống đánh dấu rủi ro”, có thể viết:

> Chúng tôi tạm yêu cầu bạn xác minh lại đăng nhập vì hệ thống ghi nhận một lần thử truy cập khác thường. Đây là biện pháp bảo vệ tài khoản, không phải kết luận bạn đã làm sai. Nếu đây là hoạt động của bạn, hãy dùng bước xác minh được cung cấp; nếu không, hãy liên hệ hỗ trợ qua kênh chính thức.

Không phải lúc nào cũng có thể hoặc nên công bố tất cả dấu hiệu phát hiện gian lận, vì có thể làm lộ biện pháp an toàn hoặc thông tin của người khác. Tuy nhiên, phải cung cấp **mức thông tin và quyền cần thiết theo luật**, lý do chung đúng sự thật, con đường kiểm tra và xử lý khi phù hợp; không dùng “bảo mật” như lý do chung để từ chối mọi giải thích.

### Lưu ý về chữ “chúng tôi biết”

Nếu hệ thống **dự đoán** rằng người học có khả năng bỏ khóa, đừng viết “Chúng tôi biết bạn sẽ bỏ học”. Hãy nêu đó là **ước lượng từ dữ liệu**, có thể sai, và giải thích cách phản hồi trong phạm vi kỹ thuật và pháp lý có thể hỗ trợ.

## 8. Giải thích cho khách hàng doanh nghiệp và quản trị viên B2B

Quản trị viên doanh nghiệp thường muốn biết cách tạo báo cáo, độ tin cậy của dữ liệu, cách đọc chỉ số và phạm vi được xem. Họ **không tự có quyền** xem mọi dữ liệu cá nhân của nhân viên hoặc học viên.

### Cần làm rõ ba ranh giới

1. **Ranh giới chương trình:** chỉ những khóa và học viên thuộc chương trình đào tạo đã được xác định.
2. **Ranh giới trường dữ liệu:** chỉ cột báo cáo thực sự cần cho mục đích có căn cứ phù hợp, ví dụ trạng thái hoàn thành theo chương trình; không tự xuất ticket cá nhân hoặc khóa tự mua.
3. **Ranh giới diễn giải:** tỷ lệ hoàn thành là chỉ số học tập trong một chương trình, **không mặc nhiên là thước đo năng suất, thái độ hay phẩm chất lao động**.

### Ví dụ giải thích báo cáo

**Thông báo báo cáo tốt hơn:**

> Báo cáo này tổng hợp trạng thái hoàn thành các khóa do tổ chức của bạn phân công trong kỳ đã chọn. Chỉ những tài khoản thuộc chương trình và phạm vi phân quyền hiện tại được tính. Dữ liệu có thể cập nhật sau khi học viên hoàn tất bài; số liệu hiển thị không phải kết luận về hiệu suất công việc hoặc năng lực ngoài chương trình.

Nếu quản trị viên yêu cầu danh sách tên, điểm cá nhân hoặc dữ liệu hỗ trợ ngoài phạm vi, cần **kiểm tra quyền và mục đích** chứ không chỉ tạo truy vấn mới. Việc một tổ chức mua dịch vụ không tự xác lập quyền xem toàn bộ đời sống học tập của nhân viên.

### Giải thích trách nhiệm giữa các tổ chức

Đối với mỗi hoạt động, nêu rõ bên nào quyết định mục đích, bên nào xử lý theo chỉ dẫn, điều kiện chia sẻ, thời hạn và đầu mối quyền riêng tư theo vai trò thực tế. Các thuật ngữ “controller”, “processor” hoặc quan hệ khác cần xác định theo luật và hoạt động, không chỉ theo nhãn trên hợp đồng.

## 9. Giải thích cho Support và bộ phận vận hành

Support cần **câu trả lời đúng và có thể kiểm chứng**, nhưng không phải nhân viên hỗ trợ nào cũng có quyền xem mọi trường hoặc log gốc.

### Mẫu kịch bản phản hồi

**Người học hỏi:** “Tại sao hệ thống báo tôi chưa hoàn thành trong khi đã làm bài cuối?”

**Lời đáp thiếu cơ sở:**

> Hệ thống chắc chắn đúng. Bạn hãy làm lại bài.

**Lời đáp có trách nhiệm hơn:**

> Hiện hệ thống chưa ghi nhận trạng thái hoàn thành cho bài cuối của khóa này. Chúng tôi sẽ kiểm tra sự kiện nộp bài và quá trình đồng bộ trong phạm vi cần thiết. Nếu có lỗi cập nhật, đội phụ trách sẽ khắc phục và thông báo kết quả. Bạn không cần gửi mật khẩu hoặc toàn bộ dữ liệu cá nhân để chúng tôi kiểm tra.

Support cần biết:

- **Thông tin nào đã xác minh** và thông tin nào còn là giả thuyết.
- **Nguồn dữ liệu** có quyền truy cập và mức tối thiểu đủ xử lý yêu cầu.
- **Ngưỡng chuyển cấp** cho Engineering, Security hoặc Privacy.
- **Mẫu giải thích được phê duyệt**, tránh hứa xóa mọi nơi hoặc khẳng định nguyên nhân chưa điều tra.
- **Kênh thực hiện quyền** hoặc khiếu nại theo luật và quy trình áp dụng.

**Không đăng nội dung ticket, dữ liệu nhạy cảm hoặc ảnh màn hình của người dùng vào kênh công khai** để nhờ xử lý nhanh. Cần dùng hệ thống hỗ trợ phân quyền và giảm dữ liệu trước khi chia sẻ.

## 10. Giải thích cho Product, kỹ sư, Data/AI và SRE

Nhóm kỹ thuật có nhu cầu hiểu **cơ chế tạo ra kết quả và cách tái hiện lỗi**, nhưng vẫn phải giới hạn quyền truy cập theo công việc.

| Nhóm | Cần mô tả gì? | Bằng chứng/hiện vật đi kèm |
|---|---|---|
| **Product** | Mục đích, hành vi mong đợi, dữ liệu thực sự cần, rủi ro tới người học. | Product requirement, bản đồ luồng, mẫu lời giải thích hướng người dùng. |
| **Backend/frontend** | Trường dữ liệu, API/event, điều kiện kích hoạt, nơi hiển thị, quyền và xử lý lỗi. | Data contract, schema, test chức năng và test phân quyền. |
| **Data/AI** | Định nghĩa mục tiêu, dữ liệu huấn luyện, đặc trưng, phiên bản mô hình, độ tin cậy, sai lệch. | Model card, data lineage, đánh giá hiệu năng, kiểm thử nhóm có rủi ro. |
| **SRE/Operations** | Hệ thống, hàng đợi, trạng thái đồng bộ, khôi phục, dữ liệu log cần cho điều tra. | Runbook, correlation ID, audit log, retention/restore procedure. |
| **Security** | Nguy cơ tiết lộ, vượt quyền, lạm dụng logic và phản hồi sự cố. | Threat model, kiểm soát truy cập, kiểm chứng tính toàn vẹn. |

### Giải thích ở cấp hệ thống và ở cấp trường hợp

- **Cấp hệ thống:** mô hình/quy tắc thường dùng dữ liệu nào, có giới hạn gì, đo chất lượng thế nào, ai sở hữu và khi nào rà soát.
- **Cấp trường hợp:** phiên bản nào, dữ liệu và sự kiện nào liên quan tới kết quả cụ thể, thời điểm nào, kết quả có thể sai ở đâu.

Trong mô hình AI phức tạp, **giải thích trung thực đôi khi chỉ có thể mô tả các yếu tố ảnh hưởng hoặc kết quả kiểm thử, không thể khẳng định một quan hệ nhân quả đơn giản**. Không biến giá trị tầm quan trọng của đặc trưng thành câu “vì bạn làm X nên chắc chắn kết quả Y” nếu phương pháp không hỗ trợ kết luận đó.

### Nhật ký cần đủ để đối soát nhưng không trở thành kho dữ liệu mới

Lưu mã yêu cầu, phiên bản mô hình hoặc quy tắc, thời điểm, trạng thái và liên kết bằng chứng phù hợp. Tránh đưa tên, email, nội dung ticket hoặc dữ liệu đầu vào chi tiết vào log ở mọi sự kiện. Mã giả vẫn có thể là dữ liệu cá nhân nếu liên kết được với người; nhật ký cũng cần phân quyền, bảo mật và thời hạn lưu riêng.

## 11. Giải thích cho Privacy, Legal, kiểm toán và bên có thẩm quyền

Những người đánh giá trách nhiệm cần khả năng nối **lời công bố** với **hoạt động thực tế**.

| Điều cần kiểm tra | Câu hỏi phù hợp | Bằng chứng thường hữu ích |
|---|---|---|
| **Mục đích và căn cứ** | Mục đích đủ cụ thể chưa? Căn cứ hoặc điều kiện áp dụng là gì? | Hồ sơ hoạt động, đánh giá căn cứ, quyết định phê duyệt. |
| **Minh bạch** | Người dùng đã được thông tin gì, vào lúc nào? | Phiên bản thông báo, bản chụp UI/luồng lựa chọn theo phạm vi cần thiết. |
| **Giảm thiểu** | Trường nào cần, có phương án ít xâm phạm hơn không? | Ma trận trường dữ liệu, data contract, kết quả review. |
| **Dữ liệu và chia sẻ** | Dữ liệu đến từ đâu, đi đến đâu, ai được xem? | Inventory, lineage, hợp đồng và danh mục bên nhận. |
| **Kết quả AI / tác động** | Hệ thống tạo kết quả gì, rủi ro nào cho cá nhân? | Mô tả mô hình, kiểm thử, PIA/DPIA khi phù hợp. |
| **Lưu giữ/xóa** | Thời hạn/tiêu chí nào, ngoại lệ và bằng chứng thực thi? | Retention schedule, trạng thái job, báo cáo đối soát từng bản sao. |
| **Thực hiện quyền** | Yêu cầu được xác minh, đánh giá và phản hồi như thế nào? | Workflow, trạng thái, lý do và bằng chứng trong phạm vi thích hợp. |

Không phải mọi kiểm toán viên hay người nhận yêu cầu đều có quyền truy cập thẳng dữ liệu cá nhân chi tiết. Áp dụng **cơ sở cung cấp, thẩm quyền, nguyên tắc cần biết, bảo vệ truyền dữ liệu và kiểm soát nhật ký truy cập**. Đồng thời không dùng “bí mật kinh doanh” như một lời từ chối chung đối với thông tin bắt buộc phải cung cấp theo luật.

## 12. Giải thích kết quả AI: từ mô tả tổng quan đến lý do trường hợp

Giả sử LearnHub có một bộ gợi ý khóa học. Người học nhìn thấy “Đề xuất khóa Bảo mật ứng dụng”. Có ít nhất bốn loại thông tin khác nhau:

1. **Mục đích:** giúp người học tìm khóa có thể phù hợp với chủ đề quan tâm.
2. **Dữ liệu được dùng:** ví dụ những khóa đã hoàn thành và chủ đề học viên đã chọn, nếu đó là dữ liệu thực sự được dùng.
3. **Cơ chế tổng quan:** hệ thống xếp hạng khóa theo các tín hiệu phù hợp, không phải kết luận học viên bắt buộc nên học khóa ấy.
4. **Giải thích trường hợp:** khóa này xuất hiện vì các chủ đề có liên quan tới khóa người học đã chọn hoặc hoàn thành, **nếu hệ thống có thể chứng minh và truy ra tín hiệu tương ứng**.

**Không nên bịa lý do** từ một mẫu văn bản marketing. Nếu mô hình không có khả năng cung cấp lý do trường hợp có độ tin cậy, hãy mô tả thành thật về các tín hiệu chung và giới hạn giải thích; cân nhắc bổ sung cơ chế quan sát, kiểm tra hoặc thiết kế lại nếu yêu cầu sản phẩm/pháp luật cần mức giải thích sâu hơn.

### Các cấp độ giải thích AI

| Cấp độ | Người nhận điển hình | Ví dụ |
|---|---|---|
| **Mô tả có dùng AI hay không** | Người dùng | “Danh sách gợi ý được sắp xếp tự động theo thông tin học tập trong ứng dụng”. |
| **Nguồn dữ liệu và mục đích** | Người dùng, Privacy | “Dùng khóa đã hoàn tất và chủ đề bạn chọn để gợi ý khóa tiếp theo”. |
| **Những yếu tố liên quan tới kết quả** | Người dùng khi cần, Support | “Gợi ý này có liên hệ với chủ đề bạn đã chọn”; chỉ nói khi dữ liệu thực sự hỗ trợ. |
| **Giới hạn và độ bất định** | Người dùng chịu tác động, Product | “Đây là gợi ý, có thể không phản ánh đầy đủ nhu cầu hoặc sở thích của bạn”. |
| **Đánh giá mô hình và dữ liệu** | Data/AI, Security, Privacy | Phương pháp kiểm thử, phân bố dữ liệu, lỗi, thiên lệch, phiên bản. |
| **Bằng chứng quyết định cụ thể** | Người có thẩm quyền theo phạm vi | Dấu thời gian, dữ liệu đầu vào thuộc trường hợp, phiên bản và đường kiểm tra. |

### Giải thích dự đoán không phải xác nhận nguyên nhân

Một mô hình có thể cho thấy “số ngày không đăng nhập” có liên hệ với điểm nguy cơ bỏ học. Điều đó **không chứng minh** thiếu đăng nhập là nguyên nhân trực tiếp khiến học viên sẽ bỏ khóa. Phải phân biệt **tương quan**, **độ quan trọng trong mô hình**, **lý do theo quy tắc** và **kết luận nhân quả**, nếu không người nhận sẽ hiểu sai khả năng hệ thống.

### Quyết định có tác động đáng kể

Nếu đầu ra tự động ảnh hưởng nghiêm trọng đến quyền lợi, cơ hội hoặc đánh giá cá nhân, cần rà soát **điều kiện pháp luật về quyết định tự động**, khả năng giải thích có ý nghĩa, biện pháp bảo vệ, kênh xem xét và phản hồi tương ứng. Không mặc định một gợi ý khóa học thông thường và một quyết định từ chối cơ hội đào tạo/việc làm có cùng hệ quả hoặc cùng nghĩa vụ.

## 13. Tình huống xuyên suốt: một kết quả, nhiều cách giải thích

**Bối cảnh giả định:** bộ phận đào tạo của doanh nghiệp A sử dụng LearnHub để phân công khóa Bảo vệ dữ liệu. Hệ thống tự động tạo nhắc học khi khóa sắp đến hạn và phần cuối chưa ghi nhận hoàn thành. Một số học viên có tiến độ bị đồng bộ chậm.

### Giải thích cho học viên

> Bạn nhận lời nhắc vì hạn hoàn thành khóa này đang đến gần và hệ thống chưa ghi nhận bạn hoàn tất bài cuối. Bạn có thể mở mục Tiến độ để kiểm tra. Nếu đã nộp bài, hãy báo cho hỗ trợ; tiến độ có thể cần thời gian đồng bộ. Thông báo này không phải đánh giá về năng lực làm việc của bạn.

**Tốt ở đâu?** Cho biết sự kiện, lý do có thể kiểm chứng, giới hạn và cách hành động. Không nêu tên học viên khác hoặc dữ liệu nội bộ không cần thiết.

### Giải thích cho quản trị viên doanh nghiệp

> Báo cáo nhắc học được tạo cho các học viên trong chương trình đào tạo đã phân công của doanh nghiệp A. Quy tắc kiểm tra trạng thái hoàn thành và hạn của khóa; số liệu có thể thay đổi sau khi sự kiện nộp bài được đồng bộ. Báo cáo không bao gồm khóa cá nhân ngoài chương trình và không nên được xem là đánh giá năng suất.

**Tốt ở đâu?** Nêu phạm vi tenant, bản chất quy tắc, rủi ro đồng bộ và giới hạn ý nghĩa. Không tiết lộ dữ liệu ngoài quyền báo cáo.

### Giải thích cho Support

> Kiểm tra mã khóa, ID bài cuối, timestamp nộp bài và trạng thái đồng bộ theo quy trình có phân quyền. Nếu có sự kiện nộp bài nhưng trạng thái chưa cập nhật, chuyển ticket cho Learning Backend. Không yêu cầu người học gửi mật khẩu hoặc toàn bộ nhật ký thiết bị.

**Tốt ở đâu?** Cụ thể hóa quy trình và trường cần kiểm tra, tránh giả định lỗi do người học.

### Giải thích cho Engineering/SRE

> Quy tắc nhắc học: trước thời điểm đến hạn theo cấu hình, kiểm tra trạng thái hoàn thành trong Learning DB. Có nguy cơ độ trễ giữa Submission Service và Progress Projection. Cần đối soát correlation ID, event timestamp, trạng thái consumer và phiên bản quy tắc, nhưng không log nội dung bài làm đầy đủ.

**Tốt ở đâu?** Có nơi điều tra, điều kiện và giới hạn dữ liệu. Tên hệ thống chỉ là ví dụ của tình huống giả định.

### Giải thích cho Privacy/kiểm toán

> Hoạt động tạo nhắc học dùng trạng thái hoàn thành và hạn khóa trong phạm vi chương trình được phân công, nhằm hỗ trợ hoàn tất đào tạo. Cần kiểm tra căn cứ xử lý, thông báo, quyền truy cập B2B, lịch giữ log và cơ chế xử lý sai lệch. Quy tắc, phiên bản và kết quả khắc phục phải truy được qua bằng chứng được phân quyền.

**Tốt ở đâu?** Liên kết mục đích, dữ liệu, chia sẻ, quyền và giải trình mà không nhầm tài liệu kiểm toán với tin nhắn gửi người học.

### Ma trận tóm tắt

| Người nhận | Cần trả lời trước tiên | Không cần mặc định cung cấp |
|---|---|---|
| Người học | Vì sao tôi nhận tin, có thể sai không, tôi làm gì? | Toàn bộ cấu trúc dữ liệu, log người khác. |
| Quản trị viên B2B | Báo cáo này tính những ai, kết quả có giới hạn gì? | Dữ liệu cá nhân ngoài chương trình hoặc ngoài quyền. |
| Support | Kiểm tra gì và chuyển cấp cho ai? | Toàn bộ cơ sở dữ liệu hoặc khóa bí mật. |
| Engineering | Quy tắc/event nào tạo kết quả, lỗi ở đâu? | Thông tin nhận dạng không cần cho debug. |
| Privacy/kiểm toán | Mục đích, căn cứ, minh bạch, giới hạn, bằng chứng? | Dữ liệu gốc vượt phạm vi điều tra hoặc thẩm quyền. |

## 14. Bảo vệ quyền riêng tư trong chính lời giải thích

Một lời giải thích có thể **tự gây ra sự cố quyền riêng tư** nếu vô tình tiết lộ dữ liệu người thứ ba hoặc chi tiết bảo mật.

### Các điểm kiểm tra

- **Xác minh người nhận:** tránh gửi tiến độ học, điểm hoặc dữ liệu giao dịch đến email không được xác minh phù hợp.
- **Giới hạn theo tenant, mục đích và quyền:** không nhúng tên người học khác trong báo cáo chỉ vì một người yêu cầu biết “vì sao điểm trung bình thấp”.
- **Không công bố dữ liệu mật:** loại mật khẩu, token, khóa API và thông tin đủ để vượt qua kiểm soát an toàn.
- **Không sao chép dữ liệu cá nhân thừa:** một câu giải thích không cần đính kèm toàn bộ hồ sơ hoặc log.
- **Kiểm tra suy diễn từ tập nhỏ:** dashboard một nhóm chỉ có một người có thể làm lộ thông tin cá nhân dù không nêu tên.
- **Không dùng bí mật làm lý do từ chối tất cả:** phân biệt phần thông tin bắt buộc phải cung cấp với chi tiết có thể giới hạn và tìm phương thức cung cấp phù hợp.

### Ví dụ về ranh giới

Khi một học viên hỏi “Vì sao lớp của tôi không được mở?”, không trả lời “Vì các học viên X, Y, Z có điểm thấp và chưa thanh toán”. Một câu trả lời có thể nêu **điều kiện mở lớp và trạng thái chung đã kiểm chứng**, không làm lộ tình trạng riêng tư của người khác. Nếu cá nhân có quyền nhận thông tin cụ thể về chính họ theo luật, tổ chức cần xử lý đúng yêu cầu thay vì chỉ trả lời chung chung.

## 15. Giải thích về quyền, lưu giữ và tình trạng yêu cầu

“Vừa đủ” có nghĩa người nhận hiểu **quyền/lựa chọn thực tế** và **phạm vi công việc còn chờ**. Một số thông báo không nên được nén đến mức sai sự thật.

| Tình huống | Phát biểu có vấn đề | Cách trình bày chính xác hơn |
|---|---|---|
| **Rút đồng ý tiếp thị** | “Chúng tôi đã xóa mọi dữ liệu của bạn”. | “Đã ghi nhận việc ngừng nhận bản tin; chúng tôi đang đồng bộ yêu cầu với các hệ thống liên quan. Dữ liệu phục vụ mục đích khác được xử lý theo căn cứ và lịch giữ riêng”. |
| **Đóng tài khoản** | “Toàn bộ dữ liệu đã biến mất ngay lập tức”. | “Tài khoản đã bị vô hiệu hóa; các nhóm dữ liệu thuộc diện xóa được xử lý theo quy trình, một số chứng từ có thể cần lưu theo nghĩa vụ hợp lệ”. |
| **Sửa tiến độ** | “Điểm đã sửa ở mọi nơi”. | “Điểm hiển thị trong Learning DB đã cập nhật; chúng tôi đang xác minh báo cáo đồng bộ tới các hệ thống liên quan”. |
| **Yêu cầu truy cập** | “Đây là toàn bộ dữ liệu của bạn” khi chỉ xuất hồ sơ tài khoản. | “Đây là phần dữ liệu tài khoản thuộc phạm vi yêu cầu đã xác định; nếu còn nhóm dữ liệu khác cần tìm, chúng tôi sẽ xử lý theo quy trình tương ứng”. |
| **Từ chối yêu cầu do ngoại lệ** | “Chính sách công ty không cho phép”. | “Yêu cầu được đánh giá theo điều kiện/ngoại lệ áp dụng cho nhóm dữ liệu này; chúng tôi cung cấp lý do và đường phản hồi trong phạm vi được phép và bắt buộc”. |

Một ngoại lệ giữ dữ liệu cần **căn cứ, phạm vi, thời hạn hoặc tiêu chí kết thúc và đầu mối rà soát**. Không nên giải thích “để bảo đảm tuân thủ” như một tấm vé giữ mọi dữ liệu vĩnh viễn.

### Cách truyền đạt trạng thái qua nhiều hệ thống

Khi có nhiều bản sao, nên phân biệt:

- **Yêu cầu đã tiếp nhận** — mới bắt đầu quy trình.
- **Đang xác minh/đánh giá** — chưa kết luận phạm vi hoặc ngoại lệ.
- **Đang thực thi** — đã tạo tác vụ nhưng một số hệ thống/bên nhận chưa xác nhận.
- **Hoàn tất trong phạm vi xác định** — có bằng chứng đối soát tương ứng.
- **Hoàn tất một phần / còn chờ** — nêu minh bạch điều chưa thực hiện và bước tiếp, theo yêu cầu áp dụng.

Không dùng thông báo “đã hoàn tất” chỉ vì API trả mã thành công khi tác vụ ở nhà cung cấp vẫn đang chờ.

## 16. Quy trình thiết kế lời giải thích theo đối tượng

### Bước 1 — Xác định hoạt động và sự kiện cần giải thích

Đó là một quy tắc nhắc học, một kết quả AI, một hoạt động chia sẻ hay một yêu cầu xóa? Nếu không xác định được **điều gì thực sự xảy ra**, nội dung sẽ trở thành mô tả chung khó kiểm chứng.

### Bước 2 — Xác định người nhận, nhu cầu và quyền

Người này là chủ thể dữ liệu, đại diện được xác minh, quản trị viên B2B, Support hay kiểm toán? Họ cần biết để **ra quyết định, thực hiện quyền, xử lý lỗi hay đánh giá trách nhiệm**? Họ được phép xem thông tin đến đâu?

### Bước 3 — Tập hợp lõi dữ kiện

Xác định mục đích, loại dữ liệu, nguồn, hệ thống/bên nhận, quy tắc kết quả, thời điểm, phạm vi lưu giữ và quyền. Đánh dấu thông tin nào **đã xác minh**, **chưa biết**, **còn tranh chấp** hoặc **chỉ là suy luận**.

### Bước 4 — Viết phiên bản ngắn bằng ngôn ngữ người nhận

Ưu tiên câu chủ động, ví dụ cụ thể và thuật ngữ được giải thích. Đừng mở đầu bằng định nghĩa AI dài dòng nếu người học đang hỏi vì sao họ bị khóa tài khoản.

### Bước 5 — Tạo lớp chi tiết và đường hành động

Liên kết thông báo đầy đủ, lý do trường hợp, kênh sửa thông tin hoặc thực hiện quyền khi có căn cứ. Với đội nội bộ, liên kết tới model card, data contract, audit log hoặc runbook được phân quyền.

### Bước 6 — Kiểm tra tính đúng, đủ và rủi ro tiết lộ

Đối chiếu với nguồn dữ liệu và bản ghi thực; thử xem liệu lời giải thích có bịa nhân quả, bỏ sót thông tin bắt buộc hoặc tiết lộ hồ sơ của người khác không.

### Bước 7 — Duy trì phiên bản và rà soát sau thay đổi

Khi thêm trường dữ liệu, đổi mục đích, điều chỉnh thuật toán, thêm bên nhận hoặc thay retention rule, xem lại **toàn bộ các lớp giải thích** có bị lỗi thời không.

~~~mermaid
flowchart LR
    A["Hoạt động/kết quả cụ thể"] --> B["Người nhận, mục tiêu và quyền"]
    B --> C["Lõi dữ kiện có thể xác minh"]
    C --> D["Giải thích ngắn, dễ hiểu"]
    C --> E["Lớp chi tiết và bằng chứng có phân quyền"]
    D --> F["Kiểm tra hiểu, đúng, đủ và an toàn"]
    E --> F
    F --> G{"Đã đạt?"}
    G -->|"Chưa"| C
    G -->|"Đạt"| H["Công bố/phản hồi và quản lý phiên bản"]
    H -->|"Thay đổi hoạt động"| A
~~~

## 17. Mẫu cấu trúc nội bộ và ví dụ YAML

Để các lớp giải thích dùng chung nguồn sự thật, có thể quản lý một **hồ sơ giải thích** cho hoạt động hoặc loại kết quả. Mẫu sau mang tính minh họa, không thay thế đánh giá pháp lý hoặc phê duyệt nội dung thực tế.

~~~yaml
explanation_spec_id: EXPL-REMINDER-01
version: draft_1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
activity: course_deadline_reminder
status: DRAFT_NOT_FOR_PUBLICATION
purpose:
  code: TRAINING_REMINDER
  description: remind_learner_of_assigned_course_deadline
data_categories:
  - course_assignment
  - due_date
  - completion_status
data_sources:
  - authorized_training_program
  - learning_progress_service
result_type: reminder_not_personnel_assessment
claim_limits:
  - sync_delay_possible
  - not_proof_of_learner_intent
audiences:
  learner:
    primary_question: why_am_i_receiving_this
    detail_level: plain_language_with_next_steps
  b2b_admin:
    primary_question: who_is_in_report_scope
    detail_level: program_scope_and_metric_definition
  support:
    primary_question: where_to_check_sync_error
    detail_level: approved_ticket_runbook
  engineering:
    primary_question: which_rule_and_events_fired
    detail_level: versioned_trace_and_data_contract
  privacy:
    primary_question: is_processing_justified_and_transparent
    detail_level: purpose_basis_rights_retention_review
access_policy_ref: APPROVED_SCOPE_BASED_ACCESS
privacy_notice_ref: REVIEW_REQUIRED
retention_ref: REVIEW_REQUIRED
rights_workflow_ref: PRIVACY_REQUESTS
decision_owner: training_product_team
review_triggers:
  - new_data_field
  - new_recipient
  - algorithm_change
  - new_purpose
  - retention_change
~~~

Các giá trị `DRAFT_NOT_FOR_PUBLICATION` và `REVIEW_REQUIRED` có nghĩa cần hoàn tất kiểm tra. Không nên công bố lời giải thích chưa xác minh hoặc mô tả một tính năng chưa tồn tại như đang hoạt động. **Lưu ý:** `explanation_spec_id` là tham chiếu quản trị; thông tin cá nhân gắn vào sự kiện thực thi vẫn phải có phân quyền và thời hạn.

### Data contract cho một thông điệp giải thích

Một thông điệp hướng người học có thể nhận:

~~~json
{
  "explanation_type": "course_reminder",
  "message_version": "v2",
  "course_ref": "PRIV-101",
  "rule_ref": "deadline_rule_v3",
  "status": "REMINDER_ISSUED",
  "reason_codes": [
    "DEADLINE_APPROACHING",
    "COMPLETION_NOT_RECORDED"
  ],
  "action_codes": [
    "OPEN_PROGRESS",
    "CONTACT_SUPPORT"
  ]
}
~~~

Đây là dữ liệu giả định. Hệ thống thực tế phải **xác thực đúng người nhận** và dùng một lớp nội dung đã được phê duyệt để chuyển mã lý do thành câu dễ hiểu. Không đưa dữ liệu cá nhân của người khác vào payload, tránh biến thông điệp giải thích thành một bản sao hồ sơ học tập.

## 18. Đo chất lượng giải thích: không chỉ đo tỷ lệ người bấm “Đã hiểu”

Một mẫu khảo sát hoặc nút xác nhận có thể tăng tương tác mà chưa chắc cải thiện khả năng hiểu. Nên kết hợp kiểm thử nội dung với hành vi thật của hệ thống.

| Thước đo/kiểm tra | Cách thực hiện | Cảnh báo |
|---|---|---|
| **Người nhận diễn đạt lại được** | Hỏi người thử nghiệm: “Hệ thống dùng dữ liệu gì? Kết quả có nghĩa gì? Bạn làm gì nếu sai?” | Nếu chỉ lặp lại thuật ngữ “AI tối ưu” là chưa hiểu. |
| **Tìm được thông tin cần thiết** | Đo khả năng tìm mục đích, bên nhận, thời hạn và kênh quyền trong nội dung. | Thông tin có tồn tại nhưng chôn sâu vẫn có thể thiếu minh bạch thực chất. |
| **Tính chính xác** | So sánh bản giải thích với API/event, luồng dữ liệu và phiên bản quy tắc. | Văn bản không được nói khác với hệ thống đang vận hành. |
| **Phân quyền** | Test B2B cross-tenant, dữ liệu người thứ ba, truy cập Support và tài khoản không được xác minh. | Câu trả lời hay nhưng tiết lộ dữ liệu sai người là thất bại. |
| **Tính hành động** | Test đường chỉnh sửa, rút đồng ý, hỗ trợ, khiếu nại hoặc yêu cầu quyền theo điều kiện áp dụng. | Nút “Yêu cầu xem xét” không có ai xử lý là hình thức. |
| **Giới hạn của mô hình** | Kiểm tra câu giải thích có gán nhân quả hoặc chắc chắn quá mức không. | Diễn giải dự đoán như sự thật về cá nhân. |
| **Tính nhất quán phiên bản** | So sánh UI, notice, help center, FAQ, runbook, model card, retention. | Một kênh nói dữ liệu được xóa, kênh khác nói giữ vô thời hạn. |
| **Khả năng tiếp cận** | Kiểm thử thiết bị di động, đọc màn hình, ngôn ngữ và trình độ người dùng. | Chỉ làm rõ với người biết thuật ngữ kỹ thuật. |

### Một phép thử đơn giản

Chọn ba người thử nghiệm: học viên không chuyên kỹ thuật, nhân viên Support mới và kỹ sư có trách nhiệm về luồng. Đưa họ **cùng một tình huống nhắc học** và phiên bản giải thích tương ứng. Hỏi họ:

1. Điều gì thực sự xảy ra?
2. Dữ liệu nào liên quan và ai có thể nhận kết quả?
3. Điều gì chắc chắn, điều gì có thể sai hoặc chưa được xác minh?
4. Nếu phát hiện dữ liệu sai, họ phải làm gì?
5. Có thông tin quan trọng nào họ **cần biết theo vai trò nhưng không thấy**?

Phân tích câu trả lời để điều chỉnh cấu trúc; không chỉ hỏi “Nội dung có dễ hiểu không?”. Với yêu cầu pháp lý, vẫn cần kiểm tra riêng bởi người có chuyên môn.

## 19. Những sai lầm phổ biến

1. **“Vừa đủ là càng ngắn càng tốt.”** Có thể bỏ sót mục đích, dữ liệu, bên nhận, quyền hoặc thông tin bắt buộc.
2. **Một văn bản cho mọi đối tượng.** Người dùng không hiểu thuật ngữ kỹ thuật; kỹ sư lại thiếu bằng chứng để kiểm tra.
3. **Tạo nhiều phiên bản mâu thuẫn.** Màn hình nói chỉ dùng tiến độ, nhưng tài liệu AI nói có dùng ticket và dữ liệu giao dịch.
4. **Dùng “AI quyết định” như lời giải thích.** Không nêu dữ liệu, loại kết quả, giới hạn hay kênh phản hồi.
5. **Bịa lý do trường hợp.** Tạo câu “vì bạn thích chủ đề X” mà mô hình không có bằng chứng về sở thích ấy.
6. **Biến dự đoán thành sự thật.** Gọi điểm nguy cơ bỏ học là bằng chứng người học thiếu ý chí.
7. **Dùng bảo mật để từ chối mọi thông tin.** Không phân biệt chi tiết nhạy cảm với nội dung cá nhân có quyền được biết.
8. **Công bố quá nhiều dữ liệu.** Trả kèm tên, điểm hoặc log của người khác cho một quản trị viên không có quyền.
9. **Đánh đồng vai trò B2B với quyền xem toàn bộ.** Vượt ranh giới chương trình hoặc tenant.
10. **Lời hứa không có đường thực thi.** Nói “Bạn có thể sửa” nhưng không có quy trình tiếp nhận hoặc cập nhật bản sao.
11. **Không nêu trạng thái đang chờ.** Khẳng định xóa hoàn tất khi chỉ một hệ thống đã thực thi.
12. **Chỉ lưu bản mô tả kỹ thuật.** Không có bản giải thích dễ hiểu cho người bị ảnh hưởng.
13. **Quên khả năng tiếp cận.** Dùng tiếng Anh chuyên ngành, câu quá dài hoặc chỉ cung cấp nội dung không đọc được bằng công cụ hỗ trợ.
14. **Không xem lại khi thuật toán đổi.** Lời giải thích cũ không còn đúng với đặc trưng hoặc bên nhận mới.
15. **Dùng một sự đồng ý chung thay cho minh bạch.** Bấm đồng ý không có nghĩa cá nhân hiểu mọi hoạt động và không miễn nghĩa vụ giải thích.

## 20. Bài tập thực hành có lời giải

### Câu 1 — Giải thích quá kỹ thuật

**Tình huống:** học viên hỏi vì sao có gợi ý khóa mới. Hệ thống trả “Mô hình learning-to-rank sử dụng embedding 768 chiều với đặc trưng CTR và latent factors”.

**Gợi ý:** Câu trả lời này chưa giải thích **mục đích, nhóm dữ liệu, ý nghĩa gợi ý hoặc cách hành động** theo ngôn ngữ người học. Nên mô tả những dữ liệu và tín hiệu thực tế được sử dụng, giới hạn của gợi ý và lựa chọn liên quan; phần embedding dành cho tài liệu kỹ thuật có quyền truy cập phù hợp.

### Câu 2 — Giải thích quá mơ hồ

**Tình huống:** người dùng hỏi vì sao email của họ được gửi sang nhà cung cấp, Support trả “Để nâng cao trải nghiệm”.

**Gợi ý:** Cần xác định mục đích cụ thể, ví dụ gửi thông báo khóa học theo chỉ dẫn, dữ liệu nào được chuyển, vai trò bên nhận, thời hạn hoặc tiêu chí lưu và quyền khi áp dụng. Không được tự bịa căn cứ hoặc khẳng định mục đích khi chưa kiểm chứng.

### Câu 3 — Báo cáo B2B vượt phạm vi

**Tình huống:** quản trị viên doanh nghiệp yêu cầu xem mọi khóa mà một nhân viên đã mua ngoài chương trình để giải thích vì sao tỷ lệ hoàn thành thấp.

**Gợi ý:** Không suy ra quyền đó từ việc là quản trị viên. Kiểm tra mục đích, luật, quan hệ doanh nghiệp và quyền trong phạm vi chương trình; giải thích tỷ lệ hoàn thành bằng dữ liệu được phép và không tiết lộ khóa cá nhân ngoài phạm vi.

### Câu 4 — Lý do mô hình không chắc chắn

**Tình huống:** hệ thống dự đoán học viên có nguy cơ bỏ học 0,72. Product muốn viết “Bạn chắc chắn sẽ bỏ học vì ít đăng nhập”.

**Gợi ý:** Không phù hợp: 0,72 là đầu ra mô hình trong ngữ cảnh cụ thể, không chứng minh nhân quả hoặc sự chắc chắn. Hãy mô tả đây là dự đoán có thể sai, các tín hiệu được xác minh và cách người học phản hồi. Nếu kết quả dùng cho quyết định có tác động đáng kể, đánh giá nghĩa vụ bổ sung.

### Câu 5 — Đã xóa “mọi nơi”?

**Tình huống:** dữ liệu tài khoản đã xóa ở database chính nhưng kho BI và nhà cung cấp chưa xác nhận. Bộ phận CS định nói “Mọi dữ liệu của bạn đã bị xóa vĩnh viễn”.

**Gợi ý:** Không nên. Cần nêu kết quả **trong phạm vi đã xác minh**, những nơi còn chờ, ngoại lệ giữ hợp lệ và bước tiếp theo; theo dõi đối soát để thông tin cuối cùng phản ánh sự thật.

### Câu 6 — Trẻ em hoặc người được đại diện

**Tình huống:** hệ thống chỉ cung cấp một thông báo phức tạp bằng tiếng Anh cho mọi học viên, bao gồm trẻ em trong trường hợp pháp luật yêu cầu bảo vệ đặc biệt.

**Gợi ý:** Cần xem luật áp dụng, khả năng hiểu theo độ tuổi, hình thức ngôn ngữ, người đại diện có thẩm quyền và kênh giải thích phù hợp. Không mặc định người giám hộ được xem toàn bộ dữ liệu khi chưa xác minh quyền đại diện.

## 21. Checklist xây giải thích vừa đủ cho từng đối tượng

- [ ] Đã xác định **hoạt động/kết quả cụ thể**, dữ liệu và quy tắc thật sự tạo ra kết quả?
- [ ] Đã phân loại người nhận theo **vai trò, quyền được biết, mức chịu tác động và nhu cầu hành động**?
- [ ] Có **lõi thông tin nhất quán** giữa giao diện, thông báo quyền riêng tư, help center, tài liệu kỹ thuật và hồ sơ kiểm toán?
- [ ] Bản hướng người dùng trả lời được **điều gì xảy ra, vì sao, dữ liệu chính nào, ai nhận và làm gì tiếp** trong phạm vi cần thiết?
- [ ] Các thông tin bắt buộc theo luật **không bị bỏ sót** chỉ vì muốn viết ngắn?
- [ ] Có giải thích **mức độ bất định và giới hạn** khi kết quả đến từ dự đoán hoặc suy luận?
- [ ] Không có câu **khẳng định nhân quả hoặc độ chính xác** mà quy tắc/mô hình không hỗ trợ?
- [ ] Có lớp chi tiết và bằng chứng cho **Support, Engineering, Privacy, Security và kiểm toán** theo quyền?
- [ ] Có kiểm tra **cross-tenant, dữ liệu người thứ ba, dữ liệu nhạy cảm, quyền đại diện và bảo mật hệ thống** trước khi công bố?
- [ ] Đã liên kết với **mục đích, căn cứ xử lý, minimization, bên nhận, lưu giữ/xóa và quyền của cá nhân**?
- [ ] Trạng thái yêu cầu đã được diễn giải chính xác, phân biệt **đã nhận, đang xử lý, hoàn tất một phần và đã xác minh**?
- [ ] Có **kênh hành động** thực sự cho sửa thông tin, hỗ trợ, rút đồng ý hoặc thực hiện quyền theo điều kiện áp dụng?
- [ ] Đã kiểm thử **khả năng hiểu, khả năng tiếp cận, tính đúng của API/event và tính nhất quán giữa phiên bản**?
- [ ] Có **Owner, phiên bản, trigger rà soát** khi thay đổi mục đích, dữ liệu, thuật toán, bên nhận hoặc thời hạn?
- [ ] Đã xem xét **rủi ro và nhu cầu PIA/DPIA** đối với xử lý suy luận hoặc quyết định ảnh hưởng đáng kể khi phù hợp?

**Ghi nhớ:** **Giải thích vừa đủ không phải giải thích ít nhất**, mà là **giải thích đúng và đủ để người nhận hiểu, hành động và kiểm chứng trong phạm vi quyền của họ**. Cùng một hoạt động xử lý có thể cần câu trả lời đơn giản cho học viên, ngữ cảnh báo cáo cho khách hàng B2B, runbook cho Support, dữ liệu kỹ thuật cho Engineering và bằng chứng trách nhiệm cho Privacy/kiểm toán. Khi các lớp đều dựa trên cùng sự thật, có giới hạn truy cập và được duy trì theo vòng đời dữ liệu, minh bạch trở thành một phần vận hành của **Privacy by Design**, thay vì một lời hứa trên giao diện.
