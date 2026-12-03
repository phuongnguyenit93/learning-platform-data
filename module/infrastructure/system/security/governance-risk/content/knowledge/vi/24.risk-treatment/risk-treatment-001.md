# Risk treatment là gì?

## Xử lý rủi ro trong quản trị rủi ro an toàn thông tin

**Risk treatment (xử lý rủi ro)** là quá trình lựa chọn và triển khai các phương án để thay đổi rủi ro. Tổ chức có thể tránh hoạt động tạo ra rủi ro, thay đổi khả năng xảy ra, giảm hậu quả, chia sẻ một phần rủi ro hoặc giữ lại rủi ro bằng một quyết định có hiểu biết và đúng thẩm quyền. Xử lý rủi ro cần dựa trên mục tiêu, mức rủi ro hiện tại, khẩu vị rủi ro, nghĩa vụ áp dụng và nguồn lực của tổ chức.

Trong module `SECURITY_GOVERNANCE_RISK`, risk treatment kết nối kết quả nhận diện và đánh giá rủi ro với hành động quản trị cụ thể. Sau khi hiểu tài sản, kịch bản, likelihood và impact, tổ chức cần quyết định sẽ làm gì, ai chịu trách nhiệm, cần nguồn lực nào, hoàn thành khi nào và làm thế nào để chứng minh rủi ro đã thay đổi. Một phương án chỉ được xem là xử lý hiệu quả khi được triển khai, kiểm tra và đánh giá lại bằng bằng chứng phù hợp.

Ví dụ, tổ chức xác định tài khoản quản trị cloud có nguy cơ bị chiếm quyền và hậu quả có thể ảnh hưởng đến dữ liệu khách hàng. Các lựa chọn có thể gồm đóng tài khoản không còn cần thiết, chuyển truy cập sang danh tính được quản lý, áp dụng MFA chống phishing, giới hạn quyền theo thời hạn, giám sát phiên đặc quyền hoặc chuyển một phần trách nhiệm vận hành cho nhà cung cấp. Nếu sau các biện pháp này rủi ro còn lại vẫn vượt khẩu vị, tổ chức cần tiếp tục xử lý hoặc chuyển cấp để quyết định.

## 1. Mục đích của risk treatment

Đánh giá rủi ro giúp tổ chức hiểu mức độ rủi ro và ưu tiên vấn đề. Risk treatment biến kết quả đánh giá thành lựa chọn và hành động để đưa rủi ro về mức phù hợp với mục tiêu, khẩu vị và nghĩa vụ của tổ chức.

Risk treatment giúp tổ chức:

- Giảm khả năng xảy ra hoặc mức độ hậu quả của kịch bản rủi ro.
- Loại bỏ hoạt động, tài sản hoặc điều kiện tạo ra rủi ro khi cần thiết.
- Chia sẻ một phần tác động tài chính hoặc trách nhiệm thông qua cơ chế phù hợp.
- Xác định rủi ro nào có thể được giữ lại và ai có quyền quyết định.
- Phân bổ nguồn lực cho các biện pháp có hiệu quả và khả thi.
- Bảo đảm kiểm soát phù hợp với yêu cầu pháp lý, hợp đồng và chính sách.
- Theo dõi tiến độ, hiệu quả và các rủi ro mới phát sinh từ phương án xử lý.
- Tạo hồ sơ giải trình cho lãnh đạo, khách hàng, cơ quan quản lý và kiểm toán.

Mục tiêu không phải là loại bỏ mọi rủi ro. Trong thực tế, điều đó thường không khả thi hoặc không tương xứng với lợi ích. Mục tiêu là lựa chọn cách ứng xử có căn cứ, giữ rủi ro trong giới hạn được chấp thuận và bảo đảm người có trách nhiệm hiểu rõ phần rủi ro còn lại.

## 2. Risk treatment diễn ra ở đâu trong quy trình quản trị rủi ro?

Risk treatment là một phần của chu trình quản trị rủi ro. Tổ chức cần hiểu bối cảnh và tiêu chí trước khi nhận diện, phân tích và đánh giá rủi ro; sau đó mới lựa chọn phương án xử lý, triển khai, giám sát và trao đổi thông tin.

```mermaid
flowchart TD
    A[Thiết lập bối cảnh và tiêu chí] --> B[Nhận diện rủi ro]
    B --> C[Phân tích likelihood và impact]
    C --> D[Đánh giá so với khẩu vị và tiêu chí]
    D --> E[Lựa chọn phương án treatment]
    E --> F[Lập và phê duyệt kế hoạch]
    F --> G[Triển khai biện pháp]
    G --> H[Kiểm tra hiệu quả và rủi ro còn lại]
    H --> I{Rủi ro còn lại chấp nhận được?}
    I -->|Có| J[Theo dõi và rà soát định kỳ]
    I -->|Không| E
    J --> K[Theo dõi thay đổi và sự kiện kích hoạt]
    K --> B
```

Kết quả đánh giá rủi ro là đầu vào cho quyết định treatment. Trong quá trình triển khai, tổ chức có thể phát hiện thêm tài sản, điểm yếu hoặc phụ thuộc chưa được nhận diện. Khi đó, cần cập nhật hồ sơ và đánh giá lại thay vì tiếp tục thực hiện kế hoạch dựa trên giả định đã lỗi thời.

## 3. Các lựa chọn xử lý rủi ro

ISO 31000 mô tả nhiều lựa chọn xử lý rủi ro. Tùy bối cảnh, một phương án có thể dùng riêng hoặc kết hợp với phương án khác. Trong thực hành an toàn thông tin, các lựa chọn thường được diễn giải thành tránh, giảm, chia sẻ/chuyển giao và giữ lại rủi ro; cần nhớ rằng danh mục đầy đủ còn bao gồm thay đổi nguồn rủi ro hoặc chủ động tăng rủi ro để theo đuổi cơ hội.

### 3.1. Tránh rủi ro (avoid the risk)

Tránh rủi ro là quyết định không bắt đầu, không tiếp tục hoặc thay đổi hoạt động để không còn tiếp xúc với kịch bản rủi ro đó. Đây có thể là lựa chọn phù hợp khi rủi ro quá cao, nghĩa vụ không thể đáp ứng hoặc biện pháp giảm thiểu không khả thi.

Ví dụ:

- Không triển khai một ứng dụng chưa đáp ứng yêu cầu bảo vệ dữ liệu nhạy cảm.
- Ngừng sử dụng giao thức quản trị không an toàn.
- Không cho phép nhà cung cấp truy cập production khi chưa đáp ứng điều kiện bắt buộc.
- Loại bỏ chức năng không còn cần thiết nhưng tạo ra bề mặt tấn công đáng kể.
- Dừng xử lý một loại dữ liệu khi tổ chức không có mục đích hoặc cơ sở phù hợp.

Tránh rủi ro có thể làm mất lợi ích kinh doanh hoặc tạo ra rủi ro khác. Ví dụ, ngừng một dịch vụ cloud ngay lập tức có thể tránh rủi ro từ nhà cung cấp nhưng gây gián đoạn hoạt động và rủi ro chuyển đổi. Cần đánh giá hệ quả của quyết định trước khi thực hiện.

### 3.2. Thay đổi hoặc loại bỏ nguồn rủi ro

Tổ chức có thể loại bỏ nguồn rủi ro hoặc thay đổi điều kiện tạo ra rủi ro. Cách này khác với việc chỉ thêm một lớp kiểm soát vào quy trình hiện tại.

Ví dụ:

- Loại bỏ tài khoản dùng chung để giảm nguồn gây khó truy vết.
- Thay thành phần phần mềm đã hết hỗ trợ bằng phiên bản còn được vá lỗi.
- Loại bỏ dữ liệu không còn mục đích lưu giữ để giảm hậu quả nếu bị truy cập trái phép.
- Thay đổi kiến trúc để bỏ đường truy cập trực tiếp từ Internet vào hệ thống quản trị.
- Sửa quy trình cấp quyền để loại bỏ bước phê duyệt không có giá trị kiểm soát.

Việc loại bỏ nguồn rủi ro cần được xác minh. Ví dụ, xóa ứng dụng khỏi danh sách sử dụng chưa đủ nếu tài khoản, API key, bản sao dữ liệu và kết nối vẫn tồn tại.

### 3.3. Giảm likelihood (change the likelihood)

Giảm likelihood là thay đổi điều kiện để kịch bản ít có khả năng xảy ra hơn. Trong an toàn thông tin, đây thường là nhóm biện pháp phòng ngừa.

Ví dụ:

- Bật MFA và xác thực chống phishing cho tài khoản có quyền cao.
- Áp dụng quyền tối thiểu, phân tách nhiệm vụ và cấp quyền theo thời hạn.
- Vá lỗ hổng, harden cấu hình và loại bỏ dịch vụ không cần thiết.
- Phân đoạn mạng, giới hạn truy cập từ xa và kiểm soát API.
- Kiểm tra đầu vào, phê duyệt kép và xác nhận độc lập cho giao dịch nhạy cảm.
- Đào tạo nhân viên và kiểm tra quy trình nhằm giảm lỗi con người.
- Đánh giá bảo mật nhà cung cấp trước khi cấp quyền hoặc chia sẻ dữ liệu.

Biện pháp giảm likelihood cần gắn với nguyên nhân và đường xảy ra của kịch bản. Ví dụ, đào tạo chung có thể không đủ để xử lý nguy cơ lộ thông tin xác thực qua phishing nếu hệ thống vẫn cho phép đăng nhập bằng mật khẩu đơn yếu.

### 3.4. Giảm hậu quả (change the consequences)

Giảm hậu quả là thay đổi cách sự kiện ảnh hưởng đến tổ chức, ngay cả khi sự kiện vẫn có thể xảy ra. Nhóm biện pháp này thường bao gồm phát hiện sớm, cô lập, giới hạn phạm vi và phục hồi.

Ví dụ:

- Phân đoạn hệ thống để hạn chế di chuyển ngang sau khi một máy chủ bị xâm nhập.
- Giới hạn giá trị hoặc số lượng giao dịch trước khi cần phê duyệt bổ sung.
- Sao lưu bất biến và kiểm thử khôi phục để giảm hậu quả của phá hoại dữ liệu.
- Lưu log độc lập để hỗ trợ điều tra và xác định phạm vi.
- Cơ chế rollback, versioning và đối soát để khôi phục dữ liệu đúng.
- Kế hoạch ứng phó sự cố và liên tục kinh doanh để rút ngắn thời gian gián đoạn.
- Tách môi trường phát triển, thử nghiệm và production để hạn chế ảnh hưởng dây chuyền.

Một số biện pháp phát hiện không ngăn sự kiện ban đầu nhưng giúp giảm thời gian tồn tại hoặc phạm vi hậu quả. Khi đánh giá, cần nói rõ biện pháp tác động đến likelihood hay impact để tránh ghi nhận lợi ích hai lần.

### 3.5. Chia sẻ hoặc chuyển giao rủi ro (share the risk)

Chia sẻ rủi ro là phân bổ một phần hậu quả hoặc trách nhiệm với bên khác thông qua hợp đồng, bảo hiểm, đối tác hoặc mô hình cung cấp dịch vụ. Đây không phải là cách làm cho rủi ro biến mất.

Ví dụ:

- Mua bảo hiểm an ninh mạng để chia sẻ một số tổn thất tài chính đủ điều kiện.
- Thuê nhà cung cấp dịch vụ giám sát hoặc sao lưu theo hợp đồng có SLA và nghĩa vụ rõ ràng.
- Phân bổ trách nhiệm xử lý sự cố, bồi thường và hỗ trợ điều tra trong hợp đồng.
- Sử dụng dịch vụ thanh toán có cơ chế xử lý gian lận và phân định trách nhiệm.

Trước khi chọn phương án này, cần kiểm tra phạm vi bảo hiểm hoặc hợp đồng, điều kiện loại trừ, giới hạn bồi thường, khả năng thanh toán của đối tác, nghĩa vụ thông báo và rủi ro phụ thuộc nhà cung cấp. Tổ chức vẫn có thể chịu trách nhiệm pháp lý, quản trị hoặc ảnh hưởng uy tín đối với khách hàng và cơ quan quản lý.

### 3.6. Giữ lại rủi ro bằng quyết định có hiểu biết (retain the risk)

Giữ lại rủi ro là quyết định tiếp tục hoạt động và chấp nhận phần rủi ro còn lại sau khi đã xem xét thông tin phù hợp. Quyết định này phải được đưa ra bởi người có thẩm quyền, dựa trên tiêu chí, khẩu vị rủi ro và hồ sơ rõ ràng.

Ví dụ, tổ chức có thể chấp nhận một rủi ro thấp trong thời hạn ngắn khi chi phí giảm thiểu không tương xứng, đã có biện pháp bù trừ và có kế hoạch rà soát. Tuy nhiên, việc “không có ngân sách” hoặc “chưa có thời gian xử lý” tự nó không phải là quyết định chấp nhận rủi ro hợp lệ.

Hồ sơ chấp nhận cần nêu kịch bản, mức rủi ro còn lại, lý do, người phê duyệt, thời hạn, điều kiện, biện pháp theo dõi và trigger xem xét lại. Rủi ro vượt khẩu vị hoặc nghĩa vụ bắt buộc không được chấp nhận chỉ bằng quyết định của người không có thẩm quyền.

### 3.7. Chủ động tăng rủi ro để theo đuổi cơ hội

Trong một số trường hợp, tổ chức có thể chủ động chấp nhận hoặc tăng rủi ro để đạt lợi ích lớn hơn, miễn là hiểu và quản lý các giới hạn. Ví dụ, mở một kênh dịch vụ số mới có thể tạo thêm bề mặt tấn công nhưng giúp mở rộng thị trường. Tổ chức cần đánh giá lợi ích, điều kiện, biện pháp bảo vệ và giới hạn phơi nhiễm trước khi quyết định.

Không nên diễn giải lựa chọn này thành việc bỏ qua kiểm soát. Rủi ro được tăng có chủ đích vẫn cần được nhận diện, phê duyệt, theo dõi và giữ trong phạm vi chấp nhận được.

## 4. So sánh các lựa chọn treatment

| Lựa chọn | Cách thay đổi rủi ro | Khi thường phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| Tránh | Ngừng hoặc không thực hiện hoạt động tạo rủi ro | Rủi ro không thể chấp nhận hoặc không thể giảm đủ | Có thể mất lợi ích hoặc tạo rủi ro chuyển đổi |
| Loại bỏ nguồn | Loại bỏ nguyên nhân hoặc điều kiện tạo ra kịch bản | Có thể sửa tận gốc nguồn rủi ro | Cần xác minh không còn bản sao, quyền hoặc phụ thuộc |
| Giảm likelihood | Làm sự kiện ít có khả năng xảy ra hơn | Có nguyên nhân hoặc đường khai thác có thể kiểm soát | Phải chứng minh kiểm soát hoạt động và bao phủ đúng phạm vi |
| Giảm hậu quả | Giới hạn phạm vi, thời gian hoặc mức độ thiệt hại | Không thể ngăn hoàn toàn sự kiện | Cần kiểm thử phát hiện, cô lập và phục hồi |
| Chia sẻ/chuyển giao | Phân bổ một phần tổn thất hoặc trách nhiệm | Có bảo hiểm, hợp đồng hoặc đối tác phù hợp | Trách nhiệm và rủi ro còn lại vẫn tồn tại |
| Giữ lại | Tiếp tục hoạt động với quyết định chấp nhận có hiểu biết | Rủi ro nằm trong giới hạn và có người đủ thẩm quyền chấp thuận | Cần thời hạn, điều kiện và giám sát |
| Tăng có chủ đích | Chấp nhận thêm rủi ro để đạt cơ hội | Lợi ích chiến lược được xác định và quản lý | Cần giới hạn và phê duyệt rõ ràng |

Một kế hoạch có thể kết hợp nhiều lựa chọn. Ví dụ, tổ chức giữ dịch vụ cloud, giảm likelihood bằng MFA và phân quyền, giảm impact bằng backup bất biến, chia sẻ một phần tổn thất tài chính bằng bảo hiểm và chấp nhận một rủi ro còn lại trong giới hạn được phê duyệt.

## 5. Chọn phương án xử lý phù hợp

Việc chọn phương án cần dựa trên đánh giá có cấu trúc, không chỉ dựa vào sở thích kỹ thuật hoặc chi phí triển khai ban đầu. Tổ chức nên xem xét các yếu tố sau:

- **Mức rủi ro hiện tại:** likelihood, impact, mức rủi ro và độ tin cậy của đánh giá.
- **Khẩu vị và dung sai:** rủi ro có nằm trong giới hạn được phê duyệt không?
- **Nghĩa vụ bắt buộc:** có yêu cầu pháp lý, hợp đồng hoặc chính sách không thể miễn trừ không?
- **Hiệu quả dự kiến:** phương án làm giảm likelihood, impact hoặc cả hai đến mức nào?
- **Tính khả thi:** công nghệ, nhân lực, kỹ năng, thời gian và phụ thuộc cần thiết.
- **Chi phí toàn vòng đời:** mua sắm, triển khai, vận hành, bảo trì, đào tạo và thay thế.
- **Tác động nghiệp vụ:** trải nghiệm khách hàng, hiệu suất, tính sẵn sàng và quy trình.
- **Rủi ro mới:** phương án có tạo thêm điểm lỗi, phụ thuộc hoặc bề mặt tấn công không?
- **Khả năng kiểm chứng:** có thể đo và chứng minh hiệu quả bằng bằng chứng không?
- **Tính đảo ngược:** có thể điều chỉnh hoặc quay lại nếu phương án không hiệu quả không?

### Đánh giá chi phí và lợi ích

Chi phí treatment cần được so sánh với lợi ích giảm rủi ro và nghĩa vụ phải đáp ứng. Không nên chỉ so sánh chi phí mua công cụ với một ước lượng tổn thất đơn lẻ. Cần tính cả chi phí vận hành, thời gian gián đoạn triển khai, nguồn lực nội bộ và các tác động phụ.

Một phân tích đơn giản có thể xem xét:

\[
\text{Lợi ích kỳ vọng} = \text{Tổn thất kỳ vọng trước xử lý} - \text{Tổn thất kỳ vọng sau xử lý}
\]

Sau đó so sánh lợi ích kỳ vọng với tổng chi phí của phương án trong cùng thời hạn. Công thức chỉ là một góc nhìn kinh tế; nó không thay thế nghĩa vụ bắt buộc, tác động phi tài chính hoặc các rủi ro khó định lượng. Nếu phương án giúp đáp ứng yêu cầu pháp lý hoặc bảo vệ an toàn con người, quyết định không thể chỉ dựa trên phép so sánh tiền tệ.

### Ưu tiên treatment

Khi có nhiều rủi ro, tổ chức có thể ưu tiên theo:

- Mức rủi ro và mức vượt khẩu vị.
- Tính trọng yếu của tài sản và dịch vụ.
- Nghĩa vụ pháp lý, hợp đồng và thời hạn bắt buộc.
- Khả năng khai thác hoặc mức độ đe dọa đang diễn ra.
- Phạm vi ảnh hưởng và khả năng lan truyền.
- Mức giảm rủi ro trên mỗi đơn vị nguồn lực.
- Thời gian triển khai và thời gian rủi ro tiếp tục tồn tại.
- Phụ thuộc giữa các hành động và cơ hội xử lý chung.

Không nên chỉ ưu tiên theo điểm rủi ro nếu các đánh giá có độ tin cậy rất khác nhau. Một rủi ro có confidence thấp do thiếu dữ liệu có thể cần điều tra hoặc kiểm soát tạm thời trước khi xếp thứ tự đầu tư.

## 6. Từ lựa chọn treatment đến kế hoạch thực hiện

Sau khi chọn phương án, tổ chức cần chuyển nó thành một kế hoạch có thể giao việc, theo dõi và xác minh. Một tuyên bố như “tăng cường bảo mật” không đủ để quản lý tiến độ hoặc chứng minh kết quả.

Kế hoạch treatment nên xác định:

- **Risk ID và kịch bản:** rủi ro nào cần xử lý, tài sản và quy trình liên quan.
- **Mục tiêu:** mức rủi ro hoặc kết quả kiểm soát mong muốn.
- **Phương án:** tránh, loại bỏ nguồn, giảm likelihood, giảm impact, chia sẻ hoặc giữ lại.
- **Hành động cụ thể:** thay đổi nào sẽ được thực hiện và phạm vi áp dụng.
- **Risk owner:** người chịu trách nhiệm về rủi ro và kết quả xử lý.
- **Action owner:** người hoặc nhóm chịu trách nhiệm triển khai từng hành động.
- **Nguồn lực:** ngân sách, nhân lực, công cụ, kỹ năng và hỗ trợ cần thiết.
- **Mốc thời gian:** ngày bắt đầu, mốc trung gian, thời hạn và phụ thuộc.
- **Biện pháp tạm thời:** cách kiểm soát trong thời gian chờ hoàn thành.
- **Tiêu chí nghiệm thu:** điều kiện để xác định hành động đã hoàn thành.
- **Cách kiểm tra:** phép thử, mẫu, dữ liệu hoặc bằng chứng dùng để xác minh.
- **Rủi ro còn lại:** mức dự kiến sau treatment và cách đánh giá lại.
- **Phê duyệt:** người có quyền chấp thuận kế hoạch, ngoại lệ và rủi ro còn lại.

### Ví dụ chuyển mục tiêu thành hành động

Mục tiêu “giảm nguy cơ tài khoản quản trị bị chiếm quyền” có thể được chuyển thành các hành động:

1. Xác định đầy đủ tài khoản quản trị con người, tài khoản dịch vụ và tài khoản nhà cung cấp trong phạm vi.
2. Loại bỏ tài khoản không còn cần thiết và chỉ định owner cho tài khoản còn lại.
3. Bật MFA chống phishing cho tài khoản quản trị con người theo chính sách.
4. Giới hạn quyền quản trị theo vai trò, thời hạn và nhu cầu công việc.
5. Chuyển truy cập đặc quyền qua kênh được kiểm soát và ghi log.
6. Thiết lập cảnh báo cho thay đổi quyền, đăng nhập bất thường và phiên quản trị.
7. Kiểm tra mẫu hoặc toàn bộ phạm vi theo tiêu chí nghiệm thu.
8. Đánh giá lại likelihood, impact và residual risk; chuyển cấp nếu vẫn vượt khẩu vị.

## 7. Thiết kế tiêu chí thành công và bằng chứng

Mỗi hành động cần có tiêu chí để biết nó đã hoàn thành và có hiệu quả. Tiêu chí nên đo được hoặc kiểm chứng được, gắn với mục tiêu rủi ro và phạm vi.

Ví dụ:

| Hành động | Tiêu chí hoàn thành | Bằng chứng |
|---|---|---|
| Bật MFA cho tài khoản quản trị | Tất cả tài khoản con người trong phạm vi đáp ứng phương thức MFA được phê duyệt; ngoại lệ có owner và thời hạn | Báo cáo cấu hình IAM, danh sách tài khoản, kết quả kiểm tra ngoại lệ |
| Loại bỏ tài khoản cũ | Tài khoản không còn nhu cầu bị vô hiệu hóa/xóa theo quy trình; quyền liên quan được thu hồi | Phiếu yêu cầu, log thay đổi, kết quả xác minh đăng nhập |
| Thiết lập backup bất biến | Bản sao được tạo, bảo vệ và thử khôi phục đạt tiêu chí | Cấu hình backup, báo cáo restore test, biên bản kiểm tra tính toàn vẹn |
| Rà soát nhà cung cấp | Nhà cung cấp trọng yếu được đánh giá theo phạm vi dịch vụ; phát hiện có owner và kế hoạch | Hồ sơ due diligence, báo cáo assurance, risk register và action plan |
| Cải thiện đối soát | Sai lệch vượt ngưỡng được phát hiện và xử lý trong thời hạn đã quy định | Báo cáo đối soát, cảnh báo, hồ sơ xử lý ngoại lệ |

Ảnh chụp màn hình hoặc lời xác nhận có thể là bằng chứng hỗ trợ nhưng cần xem xét nguồn, thời điểm, phạm vi và khả năng bị thay đổi. Với kiểm soát trọng yếu, nên dùng log hoặc báo cáo được tạo từ nguồn có thẩm quyền, có dấu thời gian và có thể truy xuất.

## 8. Triển khai treatment và quản lý thay đổi

Triển khai kiểm soát có thể tác động đến hệ thống production, người dùng, nhà cung cấp và quy trình nghiệp vụ. Vì vậy, kế hoạch cần phối hợp với quản lý thay đổi, kiến trúc, vận hành, phát triển, mua sắm và các đơn vị liên quan.

Trước khi triển khai, cần xác định:

- Phạm vi và môi trường áp dụng.
- Chủ sở hữu thay đổi, người phê duyệt và người thực hiện.
- Tác động đến dịch vụ, dữ liệu, hiệu suất và khả năng sẵn sàng.
- Phụ thuộc kỹ thuật, hợp đồng và nhà cung cấp.
- Kế hoạch kiểm thử, triển khai từng bước và rollback.
- Cách thông báo, đào tạo và hỗ trợ người dùng.
- Cách thu thập bằng chứng và cập nhật tài liệu.

Sau triển khai, cần xác nhận trạng thái thực tế và theo dõi trong một khoảng thời gian phù hợp. Một thay đổi cấu hình có thể được áp dụng đúng lúc đầu nhưng bị ghi đè bởi pipeline, thay đổi thủ công hoặc quy trình provisioning. Do đó, cần kiểm tra cả tính bền vững của kiểm soát.

## 9. Đánh giá rủi ro còn lại sau treatment

Sau khi triển khai, tổ chức cần đánh giá lại rủi ro dựa trên hiệu quả thực tế của các biện pháp. **Residual risk (rủi ro còn lại)** là phần rủi ro vẫn tồn tại sau khi xem xét các kiểm soát và biện pháp xử lý đã được áp dụng.

Việc đánh giá cần xem xét:

- Hành động đã triển khai đúng phạm vi chưa?
- Kiểm soát có được thiết kế phù hợp và vận hành hiệu quả không?
- Có ngoại lệ, tài khoản, hệ thống hoặc dữ liệu nào chưa được bao phủ không?
- Likelihood có thay đổi không?
- Impact có thay đổi nhờ phát hiện, cô lập hoặc phục hồi không?
- Có rủi ro mới phát sinh từ phương án treatment không?
- Độ tin cậy của bằng chứng và đánh giá còn lại ở mức nào?
- Rủi ro còn lại có nằm trong khẩu vị và dung sai được phê duyệt không?

Không nên tự động giảm điểm rủi ro chỉ vì dự án treatment đã đóng. Điểm rủi ro chỉ thay đổi khi có bằng chứng về kiểm soát hoặc điều kiện rủi ro đã thay đổi. Nếu hành động mới chỉ hoàn thành một phần, cần ghi trạng thái và đánh giá rủi ro trong giai đoạn chuyển tiếp.

### Nếu rủi ro còn lại vẫn vượt khẩu vị

Tổ chức cần xem xét một hoặc nhiều hướng:

- Bổ sung hoặc thay đổi biện pháp treatment.
- Mở rộng phạm vi kiểm soát hoặc xử lý ngoại lệ.
- Giảm hoạt động, giới hạn dữ liệu hoặc tạm dừng dịch vụ.
- Thay đổi nhà cung cấp hoặc kiến trúc.
- Chuyển cấp để quyết định theo thẩm quyền.
- Chỉ chấp nhận nếu chính sách và nghĩa vụ cho phép, đúng người phê duyệt và có căn cứ.

Nếu không có phương án khả thi để đưa rủi ro về giới hạn, người có thẩm quyền cần cân nhắc tránh hoạt động hoặc thay đổi mục tiêu. Việc ghi “accepted” không làm rủi ro vượt ngưỡng trở nên phù hợp.

## 10. Chấp nhận rủi ro và thẩm quyền phê duyệt

Chấp nhận rủi ro là một quyết định quản trị. Người phê duyệt cần có thẩm quyền tương ứng với mức rủi ro, hiểu tác động và nhận được thông tin đủ để quyết định.

Hồ sơ chấp nhận nên gồm:

- Kịch bản và tài sản chịu ảnh hưởng.
- Mức rủi ro còn lại, likelihood, impact và độ tin cậy.
- Khẩu vị, dung sai hoặc nghĩa vụ liên quan.
- Các phương án đã xem xét và lý do không chọn phương án khác.
- Lý do chấp nhận và lợi ích nghiệp vụ liên quan.
- Biện pháp bù trừ, giám sát và giới hạn áp dụng.
- Người phê duyệt, căn cứ thẩm quyền và ngày quyết định.
- Thời hạn chấp nhận hoặc ngày xem xét lại.
- Trigger làm quyết định hết hiệu lực hoặc cần đánh giá lại.

Một số nguyên tắc cần tuân thủ:

- Risk owner đề xuất hoặc chịu trách nhiệm theo dõi rủi ro; người phê duyệt phải đúng cấp theo chính sách.
- Control owner không tự chấp nhận rủi ro chỉ vì kiểm soát do mình vận hành.
- Không dùng chấp nhận rủi ro để miễn trừ nghĩa vụ pháp lý hoặc hợp đồng không thể miễn trừ.
- Ngoại lệ cần có thời hạn và biện pháp bù trừ, không để kéo dài vô thời hạn.
- Khi bối cảnh thay đổi hoặc có sự cố, quyết định cần được xem xét lại.

## 11. Rủi ro mới phát sinh từ treatment

Biện pháp xử lý có thể tạo ra rủi ro thứ cấp hoặc thay đổi phân bố rủi ro. Tổ chức cần xem xét tác động phụ trước và sau triển khai.

Ví dụ:

- Bắt buộc phê duyệt nhiều bước có thể giảm gian lận nhưng làm chậm xử lý giao dịch khẩn cấp.
- Chuyển toàn bộ dịch vụ sang một nhà cung cấp bảo mật có thể tạo rủi ro tập trung.
- Tăng logging có thể cải thiện điều tra nhưng tạo thêm dữ liệu nhạy cảm cần bảo vệ.
- Mã hóa dữ liệu có thể giảm rủi ro lộ thông tin nhưng mất khóa có thể làm dữ liệu không thể khôi phục.
- Tự động hóa thu hồi quyền có thể giảm quyền tồn đọng nhưng cấu hình sai có thể khóa nhầm tài khoản vận hành.
- Chuyển dịch vụ sang nền tảng mới có thể giảm rủi ro công nghệ cũ nhưng tạo rủi ro migration và gián đoạn.

Rủi ro thứ cấp cần được nhận diện, đánh giá và quản lý trong cùng quy trình. Không nên coi phương án treatment là an toàn tuyệt đối chỉ vì nó được thiết kế để giảm một rủi ro ban đầu.

## 12. Vai trò và trách nhiệm trong risk treatment

Quản trị treatment cần phân biệt người chịu trách nhiệm về rủi ro, người sở hữu kiểm soát, người triển khai hành động và người phê duyệt.

| Vai trò | Trách nhiệm trong treatment |
|---|---|
| **Risk owner** | Chịu trách nhiệm về rủi ro, đề xuất phương án, theo dõi mức còn lại và trình quyết định theo thẩm quyền |
| **Control owner** | Thiết kế hoặc vận hành kiểm soát, cung cấp bằng chứng hiệu quả và xử lý sai lệch |
| **Action owner** | Thực hiện hành động cụ thể, quản lý tiến độ, phụ thuộc và tiêu chí nghiệm thu |
| **Asset/service owner** | Xác nhận tác động đến tài sản, dịch vụ, dữ liệu và quy trình nghiệp vụ |
| **Security/risk function** | Cung cấp phương pháp, hỗ trợ phân tích, challenge lựa chọn và giám sát danh mục |
| **IT/engineering/operations** | Thiết kế, triển khai, kiểm thử và duy trì biện pháp kỹ thuật/vận hành |
| **Procurement/legal/privacy** | Hỗ trợ điều khoản, nhà cung cấp, quyền dữ liệu và nghĩa vụ liên quan |
| **Cấp phê duyệt/steering committee** | Phê duyệt nguồn lực, ngoại lệ hoặc chấp nhận rủi ro theo thẩm quyền |
| **Internal audit/assurance** | Đánh giá độc lập theo mandate; không nhận quyền sở hữu hành động quản lý |

### Ma trận RACI tham khảo

| Hoạt động | Risk owner | Control owner | Action owner | Security/risk | Cấp phê duyệt |
|---|---|---|---|---|---|
| Đề xuất phương án treatment | A/R | C | C | C | I |
| Đánh giá tính khả thi và hiệu quả | A | R/C | R/C | C | I |
| Lập kế hoạch và nguồn lực | A | C | R | C | I hoặc A theo ngưỡng |
| Phê duyệt kế hoạch | R | C | C | C | A |
| Triển khai hành động | A | R/C | R | C | I |
| Xác minh hiệu quả kiểm soát | A | C | C | R/C hoặc reviewer độc lập | I |
| Đánh giá residual risk | A/R | C | C | C/challenge | I hoặc A theo ngưỡng |
| Chấp nhận rủi ro còn lại | R/đề xuất | C | I | C/challenge | A |

RACI cần được điều chỉnh theo cơ cấu và chính sách ủy quyền. Với rủi ro trọng yếu, người đánh giá hiệu quả nên có mức độc lập phù hợp với vai trò thiết kế hoặc vận hành kiểm soát.

## 13. Theo dõi tiến độ và hiệu quả treatment

Theo dõi treatment cần phân biệt tiến độ thực hiện với hiệu quả giảm rủi ro. Một hành động có thể đúng hạn nhưng không làm thay đổi rủi ro như kỳ vọng.

Các chỉ số có thể gồm:

| Chỉ số | Ý nghĩa | Câu hỏi cần xem xét |
|---|---|---|
| Tỷ lệ hành động hoàn thành đúng hạn | Khả năng thực hiện kế hoạch | Hành động có tạo kết quả kiểm soát thực tế không? |
| Số hành động quá hạn theo mức rủi ro | Mức tồn đọng của vấn đề ưu tiên | Có phụ thuộc hoặc thiếu nguồn lực nào cần chuyển cấp? |
| Tỷ lệ hành động có bằng chứng nghiệm thu | Khả năng chứng minh hoàn thành | Bằng chứng có bao phủ đúng phạm vi và kỳ không? |
| Mức giảm residual risk | Hiệu quả treatment theo đánh giá lại | Điểm giảm có được hỗ trợ bởi kiểm tra kiểm soát không? |
| Số phát hiện tái diễn | Khả năng xử lý nguyên nhân gốc | Biện pháp có bền vững hay chỉ xử lý triệu chứng? |
| Tỷ lệ ngoại lệ còn hiệu lực | Mức phụ thuộc vào ngoại lệ | Ngoại lệ có owner, thời hạn và biện pháp bù trừ không? |
| Rủi ro thứ cấp phát sinh | Tác động phụ của treatment | Có cần điều chỉnh kiến trúc hoặc kế hoạch không? |

Mỗi chỉ số cần có định nghĩa, nguồn, owner, tần suất và ngưỡng chuyển cấp. Không nên chỉ báo cáo số hành động đã đóng; cần nêu số hành động được xác minh, mức rủi ro còn lại và các vấn đề chưa xử lý.

## 14. Ví dụ thực hành: xử lý rủi ro tài khoản đặc quyền cloud

Một doanh nghiệp sử dụng cloud để vận hành CRM và lưu dữ liệu khách hàng. Đánh giá rủi ro cho thấy một số tài khoản quản trị có quyền rộng, có thể truy cập từ Internet và chưa được rà soát thường xuyên. Kịch bản là tài khoản bị chiếm quyền, dẫn đến truy cập hoặc thay đổi dữ liệu production.

### Đánh giá ban đầu

Risk owner xác định tài sản là tenant production, dữ liệu CRM và các dịch vụ phụ thuộc. Likelihood được đánh giá ở mức cao do bề mặt truy cập rộng và có ngoại lệ MFA; impact ở mức cao do tài khoản có quyền trên dữ liệu và cấu hình quan trọng. Mức rủi ro vượt ngưỡng nội bộ nên cần treatment.

### Xem xét các lựa chọn

| Lựa chọn | Phương án cụ thể | Nhận định |
|---|---|---|
| Tránh | Ngừng cấp quyền quản trị trực tiếp từ Internet | Giảm phơi nhiễm nhưng cần bảo đảm có kênh quản trị thay thế |
| Loại bỏ nguồn | Xóa tài khoản cũ và tài khoản dùng chung | Loại bỏ các danh tính không cần thiết |
| Giảm likelihood | Bật MFA chống phishing, quyền tối thiểu, JIT access và phê duyệt | Giảm cơ hội chiếm quyền hoặc lạm dụng quyền |
| Giảm impact | Phân đoạn, giới hạn quyền, log độc lập và backup bất biến | Hạn chế phạm vi và hỗ trợ phát hiện/khôi phục |
| Chia sẻ | Bổ sung nghĩa vụ hỗ trợ sự cố và trách nhiệm nhà cung cấp | Hỗ trợ phối hợp và phân bổ một phần chi phí; không thay thế kiểm soát nội bộ |
| Giữ lại | Chấp nhận ngoại lệ kỹ thuật có thời hạn cho một tài khoản dịch vụ | Chỉ thực hiện khi có biện pháp bù trừ và phê duyệt đúng thẩm quyền |

### Kế hoạch triển khai

Tổ chức giao nhóm IAM lập danh mục đầy đủ, xóa tài khoản không cần thiết, tích hợp tài khoản cục bộ vào quản lý danh tính, áp dụng MFA cho tài khoản con người, thiết lập quyền theo thời hạn và bật cảnh báo thay đổi quyền. Nhóm cloud operations phân đoạn đường quản trị, lưu log độc lập và thử khôi phục. Risk owner phê duyệt thời hạn xử lý ngoại lệ và biện pháp tạm thời.

### Xác minh và đánh giá lại

Reviewer đối chiếu danh sách tài khoản giữa IAM, cloud và ứng dụng; kiểm tra cấu hình MFA; xem log cấp quyền; kiểm tra ngoại lệ; và xem kết quả restore test. Chỉ sau khi có bằng chứng phù hợp, tổ chức mới cập nhật likelihood, impact và residual risk. Nếu tài khoản dịch vụ vẫn chưa có cơ chế xác thực phù hợp, rủi ro cần được ghi nhận riêng và xử lý theo thẩm quyền.

Tình huống cho thấy treatment thường là một tổ hợp biện pháp. Việc hoàn thành triển khai không tự động chứng minh rủi ro đã nằm trong khẩu vị; cần xác minh kết quả và đánh giá phần còn lại.

## 15. Mẫu kế hoạch risk treatment

Một mẫu kế hoạch có thể gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Risk ID | Mã rủi ro và liên kết risk register |
| Risk scenario | Tài sản, nguồn gây ra, sự kiện và hậu quả |
| Current risk | Likelihood, impact, mức rủi ro và confidence |
| Appetite/criteria | Ngưỡng, dung sai và nghĩa vụ áp dụng |
| Treatment option | Tránh, loại bỏ nguồn, giảm likelihood, giảm impact, chia sẻ hoặc giữ lại |
| Rationale | Lý do lựa chọn và các phương án đã xem xét |
| Target outcome | Mức rủi ro hoặc kết quả kiểm soát mong muốn |
| Actions | Hành động cụ thể, phạm vi và tiêu chí nghiệm thu |
| Risk owner | Người chịu trách nhiệm về rủi ro |
| Action/control owner | Người thực hiện từng hành động và người sở hữu kiểm soát |
| Resources | Ngân sách, nhân lực, công cụ và phụ thuộc |
| Milestones | Ngày bắt đầu, mốc trung gian và hạn hoàn thành |
| Interim measures | Biện pháp tạm thời trong khi chờ triển khai |
| Evidence | Bằng chứng cần có để xác minh kết quả |
| Residual risk | Đánh giá sau treatment và độ tin cậy |
| Approval | Người phê duyệt kế hoạch, ngoại lệ và chấp nhận rủi ro |
| Review/trigger | Ngày rà soát và sự kiện yêu cầu đánh giá lại |

Hồ sơ cần liên kết đến bằng chứng gốc hoặc bản trích xuất có kiểm soát. Không lưu mật khẩu, token hoặc dữ liệu nhạy cảm không cần thiết trong kế hoạch.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Coi treatment chỉ là mua công cụ | Biện pháp không xử lý đúng nguyên nhân hoặc thiếu quy trình vận hành | Bắt đầu từ kịch bản, nguyên nhân và mục tiêu rủi ro |
| Chỉ chọn giảm likelihood | Bỏ qua khả năng sự kiện vẫn xảy ra và hậu quả lớn | Kết hợp biện pháp giảm impact, phát hiện và phục hồi |
| Coi chuyển giao là loại bỏ rủi ro | Tổ chức vẫn chịu nghĩa vụ và tác động uy tín | Đánh giá điều khoản, giới hạn, năng lực đối tác và trách nhiệm còn lại |
| Chấp nhận rủi ro vì thiếu ngân sách mà không phê duyệt | Rủi ro không được quản trị đúng thẩm quyền | Ghi lý do, phương án, người phê duyệt và thời hạn |
| Kế hoạch chỉ ghi “tăng cường bảo mật” | Không thể giao việc hoặc nghiệm thu | Viết hành động, owner, thời hạn và bằng chứng cụ thể |
| Đóng hành động nhưng không kiểm tra hiệu quả | Rủi ro có thể không giảm như dự kiến | Xác minh thiết kế, phạm vi và vận hành kiểm soát |
| Giảm điểm rủi ro khi dự án vừa hoàn thành | Đánh giá không dựa trên bằng chứng | Chỉ cập nhật sau khi xác minh kiểm soát và đánh giá lại |
| Bỏ qua rủi ro thứ cấp | Treatment tạo ra vấn đề mới | Đánh giá tác động phụ trước và sau triển khai |
| Không có biện pháp tạm thời | Rủi ro tiếp tục tồn tại trong thời gian triển khai | Xác định kiểm soát bù trừ và giám sát chuyển tiếp |
| Không rà soát quyết định chấp nhận | Ngoại lệ kéo dài dù bối cảnh thay đổi | Đặt ngày hết hạn và trigger xem xét lại |

## Tự kiểm tra

Trước khi phê duyệt hoặc kết thúc một kế hoạch risk treatment, hãy tự hỏi:

- Kịch bản và mức rủi ro hiện tại đã rõ chưa?
- Phương án có xử lý nguyên nhân hoặc hậu quả của kịch bản không?
- Đã xem xét tránh, loại bỏ nguồn, giảm likelihood, giảm impact, chia sẻ và giữ lại chưa?
- Lựa chọn có phù hợp với khẩu vị, nghĩa vụ và mục tiêu nghiệp vụ không?
- Chi phí, lợi ích, tính khả thi và rủi ro thứ cấp đã được xem xét chưa?
- Mỗi hành động có owner, nguồn lực, thời hạn và tiêu chí nghiệm thu không?
- Có biện pháp tạm thời trong thời gian triển khai không?
- Bằng chứng có thể xác minh phạm vi và hiệu quả thực tế không?
- Residual risk có được đánh giá lại sau khi kiểm soát hoạt động không?
- Nếu rủi ro vượt khẩu vị, đã có quyết định đúng thẩm quyền hoặc phương án bổ sung chưa?
- Có ngày rà soát và trigger cập nhật kế hoạch không?

Nếu một câu hỏi chưa có câu trả lời, cần ghi rõ khoảng trống, người phụ trách và bước tiếp theo. Một quyết định treatment tốt phải giải thích được vì sao chọn phương án, ai thực hiện, kết quả cần đạt và cách tổ chức biết rủi ro đã thay đổi.

## Kết luận

Risk treatment là quá trình lựa chọn và triển khai phương án để thay đổi rủi ro theo mục tiêu, khẩu vị và nghĩa vụ của tổ chức. Các lựa chọn có thể gồm tránh hoạt động, loại bỏ nguồn rủi ro, thay đổi likelihood, giảm hậu quả, chia sẻ rủi ro, giữ lại bằng quyết định có hiểu biết hoặc chủ động tăng rủi ro để theo đuổi cơ hội.

Để treatment có hiệu quả, tổ chức cần so sánh phương án theo mức rủi ro, lợi ích, chi phí, tính khả thi và rủi ro thứ cấp; lập kế hoạch có owner, nguồn lực, thời hạn và tiêu chí nghiệm thu; triển khai theo quy trình thay đổi; sau đó xác minh kiểm soát và đánh giá residual risk. Việc chấp nhận rủi ro phải đúng thẩm quyền, có căn cứ và được rà soát khi bối cảnh thay đổi. Chuỗi quyết định, hành động và bằng chứng này giúp quản trị rủi ro minh bạch và có thể giải trình.
