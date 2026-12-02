# Xử lý ngoại lệ

## Mục tiêu

Trong thực tế, một hệ thống có thể chưa đáp ứng ngay yêu cầu về lưu trữ mật khẩu: ứng dụng cũ chỉ hiểu định dạng hash bcrypt, nhà cung cấp dịch vụ chưa hỗ trợ thuật toán được tổ chức phê duyệt, hoặc môi trường vận hành bị ràng buộc bởi một tiêu chuẩn mật mã cụ thể. Những tình huống đó cần được xử lý có kiểm soát để nhóm vận hành tiếp tục phục vụ người dùng mà vẫn biết rõ rủi ro đang được chấp nhận, ai chịu trách nhiệm và khi nào phải khắc phục.

Sau bài học này, bạn có thể xác định khi nào cần lập ngoại lệ, đánh giá rủi ro của một cấu hình password hashing chưa đạt chuẩn, chọn biện pháp bù đắp, thu thập bằng chứng và đóng ngoại lệ sau khi xác minh khắc phục.

## Ngoại lệ trong quản lý password hashing là gì?

Ngoại lệ là sự chấp thuận có thời hạn cho một hệ thống, nhóm tài khoản hoặc giai đoạn triển khai chưa đáp ứng một yêu cầu bảo mật đã được quy định. Ví dụ, chính sách yêu cầu dùng Argon2id với tham số đã được kiểm thử, nhưng một dịch vụ cũ chỉ có thể xác minh hash bcrypt được tạo từ trước. Ngoại lệ ghi nhận khoảng cách này, phạm vi ảnh hưởng, rủi ro còn lại, các kiểm soát bù đắp và kế hoạch đưa hệ thống về trạng thái tuân thủ.

Ngoại lệ không làm cho cấu hình yếu trở thành an toàn. Nó chỉ làm rõ rằng người có thẩm quyền đã hiểu và tạm thời chấp nhận rủi ro trong một phạm vi cụ thể. Một ngoại lệ tốt luôn có chủ sở hữu, người phê duyệt, ngày hết hạn và điều kiện đóng. Nếu không có hạn hoàn thành hoặc cách kiểm chứng, ngoại lệ dễ biến thành một lối tắt tồn tại vô thời hạn.

Một số nguyên tắc cần giữ:

- **Có phạm vi rõ ràng:** xác định hệ thống, môi trường, loại tài khoản và số lượng bản ghi chịu ảnh hưởng. Không dùng một ngoại lệ chung cho mọi ứng dụng.
- **Có căn cứ:** nêu yêu cầu nào chưa đáp ứng, bằng chứng kỹ thuật cho thấy khoảng cách đó và lý do chưa thể khắc phục ngay.
- **Có đánh giá rủi ro:** xem xét khả năng kẻ tấn công lấy được cơ sở dữ liệu hash, khả năng dò đoán ngoại tuyến, mức độ phổ biến của mật khẩu yếu hoặc bị tái sử dụng và hậu quả nếu tài khoản bị chiếm.
- **Có biện pháp bù đắp:** giảm xác suất hoặc tác động của rủi ro trong thời gian ngoại lệ còn hiệu lực.
- **Có thời hạn và lộ trình:** xác định mốc triển khai, người chịu trách nhiệm, tiêu chí hoàn tất và ngày rà soát.
- **Có thể kiểm tra độc lập:** lưu bằng chứng đủ để người đánh giá xác minh quyết định và việc thực hiện kiểm soát.

## Phân biệt ngoại lệ với lỗi vận hành và sự cố

Không phải mọi sai lệch đều nên được ghi thành ngoại lệ.

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Một dịch vụ cũ đang xác minh hash bcrypt, trong khi chính sách mới yêu cầu Argon2id; việc chuyển đổi cần một đợt nâng cấp có kế hoạch | Đề xuất ngoại lệ có thời hạn, kèm lộ trình chuyển đổi và kiểm soát bù đắp |
| Cấu hình Argon2id bị triển khai sai do lỗi phát hành và có thể sửa ngay | Xử lý như lỗi cấu hình, khôi phục cấu hình đúng và ghi nhận thay đổi theo quy trình vận hành |
| Một bảng tài khoản mới được phát hiện lưu mật khẩu dạng văn bản thuần hoặc dùng hash nhanh như SHA-256 không có cơ chế password hashing phù hợp | Khắc phục khẩn cấp; đánh giá phạm vi và xử lý như sự cố nếu dữ liệu đã có nguy cơ bị truy cập |
| Cơ sở dữ liệu hash bị truy cập trái phép hoặc bị đánh cắp | Kích hoạt quy trình ứng phó sự cố, đánh giá khả năng dò đoán và nguy cơ chiếm tài khoản; không dùng ngoại lệ để thay thế xử lý sự cố |
| Một nhóm tài khoản thử nghiệm không có mật khẩu thật, được cô lập và quản lý riêng | Ghi nhận phân loại môi trường và kiểm soát tương ứng; chỉ lập ngoại lệ nếu vẫn vi phạm một yêu cầu áp dụng |

Nếu hash hoặc dữ liệu xác thực có thể đã bị lộ, cần coi đó là vấn đề an ninh cần điều tra. Việc có một ngoại lệ được phê duyệt trước đó không miễn trừ nghĩa vụ đánh giá sự cố.

## Quy trình đề xuất ngoại lệ

### 1. Xác định chính xác yêu cầu chưa đáp ứng

Trích dẫn mã yêu cầu hoặc điều khoản chính sách liên quan. Ghi lại trạng thái hiện tại của hệ thống: thuật toán, phiên bản thư viện, tham số chi phí, cách tạo salt, định dạng lưu hash và luồng xác minh mật khẩu. Không chỉ ghi chung chung rằng hệ thống “dùng thuật toán cũ”.

Ví dụ, hồ sơ có thể nêu: “Dịch vụ kế thừa xác minh các bản ghi bcrypt hiện có; chính sách hiện hành yêu cầu hash mới dùng Argon2id theo cấu hình đã được đội bảo mật phê duyệt. Dịch vụ chưa thể đọc định dạng mới cho đến khi hoàn tất nâng cấp bộ xác minh.” Cần phân biệt bản ghi cũ với mật khẩu mới được đăng ký hoặc thay đổi trong thời gian ngoại lệ.

### 2. Giới hạn phạm vi và đánh giá rủi ro

Liệt kê các ứng dụng, môi trường, nhóm tài khoản và số lượng bản ghi bị ảnh hưởng. Xác định liệu hệ thống có tạo hash mới bằng cấu hình cũ hay chỉ xác minh hash đã tồn tại. Hai trường hợp này có mức độ rủi ro khác nhau: tiếp tục tạo hash yếu sẽ làm tăng số bản ghi cần xử lý, trong khi chỉ xác minh dữ liệu kế thừa có thể giới hạn được phạm vi.

Đánh giá tối thiểu các câu hỏi sau:

- Kẻ tấn công có thể lấy được bản sao cơ sở dữ liệu, bản sao lưu hoặc log chứa hash hay không?
- Thuật toán và tham số hiện tại làm cho việc dò đoán ngoại tuyến tốn kém đến mức nào trên phần cứng hiện đại?
- Salt có được sinh ngẫu nhiên, đủ độ dài và riêng cho từng mật khẩu không? Salt có được lưu cùng hash để xác minh không?
- Có giới hạn độ dài mật khẩu hoặc hành vi cắt ngắn đầu vào không? Ví dụ, bcrypt có giới hạn đầu vào 72 byte trong nhiều cách triển khai; cần xác minh hành vi cụ thể của thư viện đang dùng để tránh hai mật khẩu khác nhau bị xử lý như cùng một đầu vào.
- Người dùng có khả năng tái sử dụng mật khẩu ở dịch vụ khác không, và tài khoản nào có quyền cao hoặc dữ liệu nhạy cảm?
- Hệ thống có MFA, giám sát đăng nhập bất thường, quy trình đặt lại mật khẩu và khả năng thu hồi phiên hay không?

Không cần đưa mật khẩu thật hoặc chuỗi hash của người dùng vào hồ sơ rủi ro. Dùng số liệu tổng hợp, cấu hình đã loại bỏ bí mật và ví dụ giả lập. Bản thân hash mật khẩu là dữ liệu xác thực nhạy cảm: người có được hash có thể thử dò đoán ngoại tuyến mà không bị bộ giới hạn đăng nhập trực tuyến ngăn cản.

### 3. Chọn biện pháp bù đắp

Biện pháp bù đắp phải gắn với nguyên nhân và đường tấn công cụ thể. Tùy trường hợp, có thể kết hợp:

- Chặn việc tạo thêm hash theo cấu hình cũ. Mọi đăng ký mới và mọi lần đổi mật khẩu phải dùng cấu hình hiện hành đã được phê duyệt.
- Nâng cấp hash sau lần đăng nhập thành công. Sau khi thư viện xác minh mật khẩu với hash cũ, ứng dụng tạo hash mới theo chính sách hiện hành và lưu thay thế một cách an toàn.
- Yêu cầu đặt lại mật khẩu đối với tài khoản không đăng nhập trong thời hạn chuyển đổi đã được phê duyệt, hoặc tài khoản có rủi ro cao mà không thể nâng cấp qua đăng nhập.
- Bật MFA cho tài khoản có quyền cao và tăng cường phát hiện đăng nhập bất thường. MFA làm giảm khả năng chiếm tài khoản khi mật khẩu bị đoán ra, nhưng không làm cho hash yếu trở nên an toàn.
- Giới hạn quyền truy cập cơ sở dữ liệu, tách quyền vận hành khỏi quyền đọc dữ liệu xác thực, bảo vệ bản sao lưu và kiểm soát việc xuất dữ liệu.
- Nếu kiến trúc có sử dụng pepper, lưu pepper tách khỏi cơ sở dữ liệu trong kho bí mật hoặc HSM phù hợp, kiểm soát quyền truy cập và có kế hoạch luân chuyển. Pepper là lớp bảo vệ bổ sung; nó không thay thế salt riêng cho từng mật khẩu hoặc thuật toán password hashing phù hợp.
- Theo dõi tiến độ nâng cấp theo số bản ghi còn dùng định dạng cũ, cảnh báo khi số lượng không giảm như dự kiến và ghi nhận các trường hợp lỗi chuyển đổi.

Mã hóa ổ đĩa, cơ sở dữ liệu và bản sao lưu vẫn cần thiết để bảo vệ dữ liệu lưu trữ, nhưng không thay thế password hashing. Nếu kẻ tấn công lấy được cả dữ liệu hash và khóa giải mã, họ vẫn có thể dò đoán ngoại tuyến. Tương tự, rate limiting ở màn hình đăng nhập không ngăn được việc thử mật khẩu trực tiếp trên bản sao hash đã bị đánh cắp.

### 4. Phê duyệt trước khi áp dụng

Chủ sở hữu hệ thống cung cấp căn cứ kỹ thuật và kế hoạch khắc phục. Người chịu trách nhiệm rủi ro của đơn vị chấp nhận rủi ro còn lại; bộ phận bảo mật đánh giá các kiểm soát bù đắp; bộ phận tuân thủ hoặc pháp chế tham gia khi yêu cầu hợp đồng, tiêu chuẩn hoặc quy định có liên quan. Phân quyền phê duyệt cụ thể phải theo quy trình quản trị của tổ chức.

Người đề xuất không nên tự phê duyệt rủi ro do chính mình quản lý. Nếu ngoại lệ không được phê duyệt, hệ thống cần có phương án đưa về tuân thủ, chẳng hạn trì hoãn phát hành, tắt luồng bị ảnh hưởng hoặc buộc nâng cấp trước khi tiếp tục xử lý mật khẩu.

### 5. Triển khai, theo dõi và rà soát

Sau khi được phê duyệt, chỉ triển khai trong phạm vi và thời hạn đã ghi. Theo dõi các chỉ số có thể kiểm chứng như số hash cũ còn lại, tỷ lệ nâng cấp thành công sau đăng nhập, số tài khoản phải đặt lại mật khẩu, lỗi xác minh và sự kiện đăng nhập bất thường. Không ghi mật khẩu, pepper, khóa bí mật hoặc hash thực vào log để chứng minh tiến độ.

Rà soát lại khi có thay đổi lớn: phát hiện lỗ hổng của thuật toán hoặc thư viện, xuất hiện bằng chứng cơ sở dữ liệu bị truy cập, số lượng tài khoản bị ảnh hưởng tăng, biện pháp bù đắp không hoạt động hoặc kế hoạch chuyển đổi bị trễ. Nếu rủi ro tăng vượt mức đã phê duyệt, cần thu hẹp phạm vi, bổ sung kiểm soát hoặc chấm dứt ngoại lệ sớm.

### 6. Đóng ngoại lệ

Chỉ đóng khi đã xác minh các tiêu chí hoàn tất. Ví dụ: bộ xác minh hỗ trợ định dạng mới; mọi mật khẩu mới dùng cấu hình được phê duyệt; số hash cũ còn lại bằng không hoặc các tài khoản còn lại đã được xử lý theo quyết định được phê duyệt; kiểm thử xác minh và nâng cấp hash đạt yêu cầu; cấu hình cũ đã bị loại bỏ khỏi đường tạo hash.

Nếu đến ngày hết hạn mà chưa hoàn thành, phải xin gia hạn trước khi hết hạn, kèm đánh giá rủi ro cập nhật và lý do chậm trễ. Gia hạn là một quyết định mới cần được phê duyệt; không tự động kéo dài ngoại lệ bằng cách để trạng thái mở.

## Ví dụ: chuyển đổi hash bcrypt kế thừa

Giả sử một dịch vụ có 40.000 tài khoản dùng bcrypt từ nhiều năm trước. Chính sách hiện hành yêu cầu dùng Argon2id với tham số đã được kiểm thử trên hạ tầng sản xuất. Bộ xác minh của phiên bản ứng dụng hiện tại chưa hỗ trợ định dạng Argon2id, nên việc đổi thuật toán cần một đợt nâng cấp dịch vụ.

Một ngoại lệ có thể được đề xuất với phạm vi chỉ gồm 40.000 bản ghi bcrypt đang tồn tại và thời gian đủ để triển khai phiên bản mới. Kế hoạch khắc phục có thể gồm:

1. Phát hành bộ xác minh hỗ trợ cả định dạng bcrypt cũ và Argon2id mới.
2. Chuyển đăng ký mới và đổi mật khẩu sang Argon2id ngay khi phiên bản mới được triển khai.
3. Khi người dùng đăng nhập thành công bằng mật khẩu hợp lệ, kiểm tra metadata của hash bằng chức năng do thư viện cung cấp. Nếu hash cần nâng cấp, tạo hash Argon2id mới và cập nhật bản ghi.
4. Theo dõi số hash bcrypt còn lại. Với tài khoản không hoạt động đến hạn đã duyệt, yêu cầu đặt lại mật khẩu trong lần sử dụng tiếp theo hoặc áp dụng quy trình xử lý tài khoản đã thống nhất.
5. Kiểm thử rằng mật khẩu đúng được chấp nhận, mật khẩu sai bị từ chối, hash cũ được nâng cấp đúng một lần và không có đường đi nào tiếp tục tạo hash bcrypt.
6. Đối chiếu số liệu sau chuyển đổi, lưu kết quả kiểm thử và phê duyệt đóng ngoại lệ.

Luồng xử lý khái quát:

```mermaid
flowchart TD
    A[Người dùng gửi mật khẩu] --> B[Thư viện xác minh hash hiện có]
    B -->|Sai| C[Từ chối đăng nhập]
    B -->|Đúng| D{Hash đã đạt chính sách?}
    D -->|Có| E[Tạo phiên đăng nhập]
    D -->|Chưa| F[Tạo hash theo cấu hình hiện hành]
    F --> G[Lưu thay thế an toàn]
    G --> E
```

Trong triển khai thực tế, hãy dùng API xác minh và kiểm tra nhu cầu nâng cấp của thư viện password hashing đang được duy trì. Không tự phân tích chuỗi hash để đoán tham số, không tự viết thuật toán và không giữ bản hash cũ trong log. Việc thay thế cần xử lý an toàn khi có hai lần đăng nhập đồng thời, chẳng hạn chỉ cập nhật nếu giá trị hash trong bản ghi vẫn là giá trị vừa được xác minh.

## Hồ sơ ngoại lệ và bằng chứng cần lưu

Hồ sơ nên đủ ngắn để người phê duyệt hiểu được quyết định, nhưng đủ chi tiết để kiểm toán viên tái kiểm tra. Một bản ghi mẫu:

```yaml
exception_id: PW-HASH-LEGACY-001
requirement: "Mã yêu cầu password hashing trong chính sách hiện hành"
system: "Dịch vụ xác thực kế thừa"
scope:
  environment: "production"
  account_population: "Các tài khoản còn lưu hash bcrypt hiện hữu"
  record_count_at_approval: 40000
deviation:
  current_state: "Xác minh hash bcrypt đã tồn tại"
  required_state: "Hash mới theo cấu hình Argon2id được phê duyệt"
  reason: "Bộ xác minh cần được nâng cấp để hỗ trợ định dạng mới"
risk:
  scenario: "Kẻ tấn công lấy được bản sao cơ sở dữ liệu và dò đoán hash ngoại tuyến"
  impact: "Có thể chiếm tài khoản nếu đoán được mật khẩu"
  assessment_reference: "Mã hồ sơ đánh giá rủi ro"
compensating_controls:
  - "Không tạo thêm hash bcrypt"
  - "Nâng cấp hash sau đăng nhập thành công"
  - "Bật MFA cho tài khoản đặc quyền"
  - "Giám sát số hash cũ còn lại"
remediation:
  owner: "Chủ sở hữu dịch vụ"
  milestones:
    - "Triển khai bộ xác minh hỗ trợ định dạng mới"
    - "Chuyển đăng ký mới và đổi mật khẩu sang cấu hình mới"
    - "Xử lý tài khoản còn hash cũ"
  completion_criteria: "Không còn luồng tạo hash theo cấu hình cũ; số bản ghi cũ được xử lý"
approval:
  risk_owner: "Vai trò/người phê duyệt"
  security_reviewer: "Vai trò/người đánh giá"
  approved_at: "YYYY-MM-DD"
  expires_at: "YYYY-MM-DD"
review:
  cadence: "Theo chu kỳ đã được tổ chức phê duyệt"
  evidence_location: "Kho bằng chứng có kiểm soát truy cập"
  status: "approved"
```

Đây là cấu trúc minh họa để tổ chức điều chỉnh theo biểu mẫu quản trị của mình; không điền dữ liệu giả định vào hồ sơ sản xuất. Bằng chứng thường gồm:

- Điều khoản chính sách và mô tả cấu hình hiện tại đã loại bỏ bí mật.
- Danh sách hệ thống, môi trường, nhóm tài khoản và số lượng bản ghi bị ảnh hưởng tại thời điểm phê duyệt.
- Kết quả đánh giá rủi ro và lý do kỹ thuật khiến việc khắc phục chưa thể hoàn tất ngay.
- Bằng chứng cấu hình cho thấy salt được tạo riêng, thuật toán và tham số được ghi nhận, cùng phiên bản thư viện đang dùng.
- Kết quả kiểm thử xác minh mật khẩu đúng/sai, xử lý hash lỗi, nâng cấp hash và việc chặn tạo hash theo cấu hình cũ.
- Bằng chứng kiểm soát bù đắp đã hoạt động, chẳng hạn cấu hình MFA, quyền truy cập cơ sở dữ liệu và báo cáo tiến độ tổng hợp.
- Quyết định phê duyệt, ngày hết hạn, lịch rà soát, các lần gia hạn và bằng chứng đóng ngoại lệ.

Lưu bằng chứng trong kho được kiểm soát quyền truy cập và thời hạn lưu giữ. Ticket, báo cáo hoặc ảnh chụp cấu hình phải che thông tin bí mật. Không đưa mật khẩu, salt/pepper bí mật, khóa mã hóa, token phiên hoặc hash mật khẩu thực vào tài liệu kiểm toán. Salt của từng bản ghi thường được lưu cùng hash để xác minh; dù không phải bí mật như pepper, vẫn nên hạn chế việc sao chép dữ liệu xác thực ra khỏi hệ thống.

## Kiểm tra trước khi trình phê duyệt

Người đề xuất có thể tự rà soát bằng các câu hỏi sau:

- Yêu cầu cụ thể nào đang bị vi phạm, và phạm vi ảnh hưởng đã được định lượng chưa?
- Hệ thống có tiếp tục tạo hash mới bằng cấu hình không đạt yêu cầu không?
- Rủi ro dò đoán ngoại tuyến đã được đánh giá cùng các kịch bản rò rỉ bản sao lưu và cơ sở dữ liệu chưa?
- Biện pháp bù đắp có người phụ trách và có bằng chứng vận hành không?
- Kế hoạch chuyển đổi có mốc, tiêu chí hoàn tất và cách xử lý tài khoản không hoạt động không?
- Người có thẩm quyền đã chấp nhận rủi ro và ngày hết hạn đã được ghi chưa?
- Bằng chứng có thể kiểm tra mà không làm lộ mật khẩu hoặc dữ liệu xác thực không?

Nếu thiếu phạm vi, chủ sở hữu, biện pháp bù đắp, thời hạn hoặc người phê duyệt, hồ sơ chưa đủ điều kiện để trình duyệt. Nếu phát hiện dữ liệu xác thực bị lộ, hãy chuyển sang quy trình ứng phó sự cố song song với việc khắc phục nguyên nhân.
