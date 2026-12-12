# Quy trình loại bỏ chứng chỉ cũ, xử lý mất thiết bị và chuyển chủ sở hữu

Chứng chỉ số gắn một khóa công khai với danh tính và mục đích sử dụng của một chủ thể như người dùng, thiết bị hoặc dịch vụ. Khi thiết bị bị mất, tài sản được chuyển cho người khác hoặc chứng chỉ không còn cần thiết, tổ chức phải xử lý cả chứng chỉ, khóa riêng, danh tính và các quyền liên quan. Chỉ xóa tệp chứng chỉ khỏi thiết bị không làm cho chứng chỉ mất hiệu lực; bên khác vẫn có thể chấp nhận nó cho đến khi hết hạn hoặc được thông báo thu hồi theo cơ chế mà họ kiểm tra.

Quy trình loại bỏ an toàn cần xác định khi nào phải thu hồi chứng chỉ, cách vô hiệu hóa quyền truy cập, cách xử lý khóa riêng và phiên đang hoạt động, cũng như bằng chứng xác nhận tài sản đã được bàn giao hoặc ngừng sử dụng. Khi chuyển chủ sở hữu, không nên chuyển giao khóa riêng và danh tính của chủ sở hữu cũ như thể chúng thuộc về người mới. Chủ thể mới cần được xác minh, cấp danh tính và thông tin xác thực phù hợp.

Bài học này trình bày các nguyên tắc quản lý vòng đời chứng chỉ ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt xóa chứng chỉ khỏi thiết bị, thu hồi chứng chỉ và để chứng chỉ hết hạn.
- Lập quy trình xử lý khi thiết bị chứa khóa riêng hoặc chứng chỉ bị mất, bị đánh cắp hay không còn kiểm soát được.
- Giải thích vì sao cần xử lý cả phiên, token, tài khoản và quyền truy cập liên quan.
- Xây dựng quy trình chuyển chủ sở hữu mà không chuyển giao danh tính hoặc khóa riêng của người cũ.
- Xác định các bước ngừng sử dụng, hủy khóa, cập nhật danh mục tài sản và lưu bằng chứng kiểm toán.

## 1. Vì sao phải quản lý việc loại bỏ chứng chỉ?

Một chứng chỉ có thể tiếp tục được trình cho bên xác minh ngay cả khi tổ chức đã xóa bản sao chứng chỉ khỏi thiết bị phát hành hoặc máy chủ. Chứng chỉ chứa khóa công khai và thông tin chủ thể; nó không phải bí mật cần xóa để làm cho khóa mất tác dụng. Khả năng chấp nhận chứng chỉ phụ thuộc vào thời hạn, chuỗi tin cậy, mục đích sử dụng, trạng thái thu hồi và chính sách của bên xác minh.

Khóa riêng tương ứng mới là vật liệu cần bảo vệ nghiêm ngặt. Nếu khóa riêng còn được lưu trong thiết bị bị mất hoặc nằm trong bản sao lưu mà tổ chức không kiểm soát, chủ thể khác có thể tiếp tục sử dụng nó để chứng minh quyền kiểm soát khóa. Vì vậy, xử lý chứng chỉ cũ thường cần phối hợp nhiều hành động:

- Thu hồi chứng chỉ nếu không còn được phép tin cậy.
- Chặn hoặc vô hiệu hóa danh tính, tài khoản và quyền của chủ thể liên quan.
- Thu hồi phiên, token hoặc thông tin xác thực khác có thể tiếp tục cấp quyền.
- Vô hiệu hóa, xóa hoặc hủy khóa riêng theo khả năng kiểm soát và chính sách.
- Cập nhật các bên xác minh, hệ thống phụ thuộc và danh mục tài sản.
- Ghi nhận nguyên nhân, thời điểm, người phê duyệt và kết quả xử lý.

Không phải mọi chứng chỉ cũ đều cần thu hồi ngay. Ví dụ, một chứng chỉ hết hạn theo lịch và không có dấu hiệu xâm phạm có thể được xử lý theo quy trình ngừng sử dụng thông thường. Nhưng khi khóa riêng bị mất kiểm soát hoặc chủ thể không còn được phép sử dụng, cần đánh giá và thu hồi sớm thay vì chờ hết hạn.

## 2. Phân biệt xóa, hết hạn và thu hồi

Ba khái niệm này có tác động khác nhau:

| Hành động hoặc trạng thái | Ý nghĩa | Tác động tới bên xác minh |
|---|---|---|
| Xóa bản sao chứng chỉ | Loại bỏ tệp hoặc bản ghi chứng chỉ khỏi một nơi lưu trữ | Không tự thay đổi trạng thái chứng chỉ ở các bên khác |
| Hết hạn | Thời điểm đánh giá đã sau Not After | Chứng chỉ không còn nằm trong khoảng hiệu lực thông thường |
| Thu hồi | Tổ chức phát hành hoặc cơ chế có thẩm quyền đánh dấu chứng chỉ không còn được tin cậy trước thời điểm hết hạn | Bên xác minh cần nhận biết và xử lý trạng thái thu hồi theo chính sách |
| Hủy khóa riêng | Làm cho khóa riêng không còn khả năng được sử dụng từ các bản sao mà tổ chức kiểm soát | Giảm khả năng tiếp tục chứng minh quyền kiểm soát khóa, nhưng không thay thế việc thu hồi chứng chỉ |

Xóa chứng chỉ khỏi một thiết bị không xóa được bản sao mà đối tác đã lưu, cũng không làm thay đổi danh sách thu hồi. Hủy khóa riêng trên thiết bị không bảo đảm mọi bản sao lưu hoặc bản sao trái phép đều đã bị xóa. Thu hồi chứng chỉ giúp các bên xác minh có cơ sở từ chối chứng chỉ trước ngày hết hạn, nhưng hiệu quả phụ thuộc việc họ kiểm tra trạng thái và nhận được thông tin cập nhật.

Do đó, quy trình ngừng sử dụng cần ghi rõ hành động nào đã hoàn thành và hành động nào còn phụ thuộc bên ngoài. Không nên dùng từ "đã xóa" để hàm ý rằng chứng chỉ đã bị thu hồi hoặc khóa riêng chắc chắn không còn tồn tại ở bất kỳ nơi nào.

## 3. Các sự kiện kích hoạt quy trình loại bỏ

Quy trình có thể được kích hoạt bởi nhiều sự kiện:

| Sự kiện | Mối quan tâm chính | Hành động cần đánh giá |
|---|---|---|
| Chứng chỉ hết hạn hoặc được thay thế | Ngừng sử dụng vật liệu cũ theo lịch | Xác nhận không còn phụ thuộc, thu hồi nếu chính sách yêu cầu, xử lý khóa cũ |
| Thiết bị bị mất hoặc bị đánh cắp | Khóa riêng có thể bị truy cập trái phép | Thu hồi chứng chỉ, chặn thiết bị và phiên, đánh giá phạm vi dữ liệu |
| Thiết bị bị hỏng hoặc thanh lý | Khóa và dữ liệu có thể còn trên bộ nhớ | Xóa an toàn hoặc hủy vật liệu lưu trữ, thu hồi nếu không còn kiểm soát |
| Người dùng rời tổ chức | Danh tính và quyền không còn hợp lệ | Thu hồi chứng chỉ, khóa quyền truy cập và chuyển giao tài sản |
| Thiết bị chuyển sang người dùng khác | Danh tính cũ không còn đại diện cho người sử dụng | Thu hồi hoặc loại bỏ thông tin xác thực cũ, cấp danh tính và chứng chỉ mới |
| Dịch vụ ngừng hoạt động | Không còn nhu cầu xác thực bằng chứng chỉ | Thu hồi hoặc kết thúc chứng chỉ, loại bỏ cấu hình và phụ thuộc |
| Khóa riêng bị nghi ngờ xâm phạm | Không còn tin cậy vào bằng chứng sử dụng khóa | Thu hồi khẩn cấp, thay khóa và điều tra sự cố |
| CA hoặc chính sách thay đổi | Đường dẫn tin cậy cũ không còn được chấp nhận | Đánh giá chứng chỉ phụ thuộc và kế hoạch chuyển đổi hoặc thu hồi |

Điểm quan trọng là phân biệt ngừng sử dụng theo kế hoạch với sự cố mất kiểm soát. Sự kiện bảo mật như mất thiết bị hoặc lộ khóa có thể cần hành động tức thời, trong khi quy trình thanh lý có thể được thực hiện theo lịch với các bước kiểm tra và phê duyệt.

## 4. Xử lý khi thiết bị bị mất hoặc bị đánh cắp

Thiết bị có thể chứa chứng chỉ, khóa riêng, thông tin phiên, token, dữ liệu xác thực và bản sao lưu. Khi thiết bị biến mất khỏi quyền kiểm soát, tổ chức không thể giả định rằng khóa riêng vẫn an toàn, kể cả khi thiết bị có mã khóa hoặc vùng lưu trữ bảo vệ.

### Giai đoạn 1: tiếp nhận và phân loại sự cố

1. Ghi nhận người báo mất, thời điểm phát hiện, thời điểm cuối cùng thiết bị còn được kiểm soát và địa điểm hoặc hoàn cảnh liên quan.
2. Xác định mã tài sản, loại thiết bị, chủ sở hữu được ghi nhận và mục đích sử dụng.
3. Xác định chứng chỉ, danh tính thiết bị, khóa hoặc thông tin xác thực có thể nằm trên thiết bị.
4. Đánh giá thiết bị có chứa dữ liệu nhạy cảm, quyền quản trị, thông tin truy cập từ xa hoặc khả năng kết nối tới hệ thống quan trọng hay không.
5. Phân loại mức độ rủi ro và kích hoạt quy trình ứng phó phù hợp.

Không nên trì hoãn việc chặn truy cập chỉ vì chưa xác định được mọi chi tiết. Có thể thực hiện biện pháp ngăn chặn ban đầu rồi tiếp tục điều tra để điều chỉnh phạm vi xử lý.

### Giai đoạn 2: ngăn thiết bị tiếp tục truy cập

Các hành động có thể cần phối hợp:

- Vô hiệu hóa hoặc cách ly danh tính thiết bị trong hệ thống quản lý danh tính.
- Thu hồi chứng chỉ gắn với thiết bị nếu khóa riêng có thể đã mất kiểm soát.
- Chặn thiết bị khỏi mạng, dịch vụ hoặc cổng truy cập từ xa theo khả năng quản trị.
- Thu hồi phiên đang hoạt động và các token có thể tiếp tục đại diện cho thiết bị hoặc người dùng.
- Vô hiệu hóa thông tin xác thực khác đã lưu trên thiết bị nếu có nguy cơ bị lộ.
- Yêu cầu xác thực lại hoặc cấp thông tin xác thực mới cho chủ thể bị ảnh hưởng.

Việc thu hồi chứng chỉ và việc vô hiệu hóa tài khoản là hai hành động riêng. Một thiết bị có thể còn chứng chỉ hợp lệ nhưng tài khoản người dùng đã bị khóa; ngược lại, khóa tài khoản không nhất thiết làm chứng chỉ thiết bị mất hiệu lực ở mọi hệ thống. Cần xử lý mọi đường truy cập có liên quan.

### Giai đoạn 3: thu hồi và truyền bá trạng thái

Nếu chứng chỉ có thể bị sử dụng trái phép, cần yêu cầu CA hoặc cơ chế quản lý có thẩm quyền thu hồi theo quy trình. Sau khi thu hồi:

1. Xác nhận yêu cầu thu hồi đã được tiếp nhận và trạng thái được ghi nhận đúng.
2. Kiểm tra thông tin trạng thái chứng chỉ được cập nhật qua cơ chế áp dụng, chẳng hạn CRL hoặc OCSP.
3. Xác định các bên xác minh có kiểm tra trạng thái thu hồi hay dùng dữ liệu được lưu đệm.
4. Theo dõi các hệ thống quan trọng để phát hiện nơi vẫn chấp nhận chứng chỉ đã thu hồi.
5. Ghi lại những bên không thể cập nhật ngay và biện pháp giảm thiểu tạm thời.

Không nên cho rằng việc gửi yêu cầu thu hồi đồng nghĩa mọi bên trên mạng lập tức biết trạng thái mới. Thời gian cập nhật, chính sách khi không truy cập được dịch vụ trạng thái và hành vi lưu đệm có thể khác nhau giữa các bên xác minh.

### Giai đoạn 4: đánh giá dữ liệu và khôi phục

Sau khi ngăn chặn truy cập, cần xác định thiết bị có thể đã bị truy cập trái phép hay không, loại dữ liệu nào có nguy cơ lộ và những hệ thống nào đã được thiết bị truy cập. Nếu có bằng chứng xâm phạm, mở rộng ứng phó sang tài khoản, khóa, phiên và dữ liệu liên quan.

Thiết bị thay thế cần được đăng ký lại theo quy trình. Tạo cặp khóa mới, cấp chứng chỉ mới và gắn danh tính thiết bị mới hoặc được tái xác minh. Không sao chép khóa riêng từ thiết bị mất sang thiết bị thay thế chỉ để khôi phục nhanh.

## 5. Xử lý khi thiết bị hỏng, thanh lý hoặc không còn sử dụng

Thiết bị ngừng hoạt động không đồng nghĩa vật liệu khóa đã biến mất. Bộ nhớ có thể còn dữ liệu, khóa có thể nằm trong vùng bảo vệ phần cứng, hoặc bản sao lưu có thể được lưu ở hệ thống khác.

Quy trình thanh lý nên bao gồm:

1. Xác định chứng chỉ và danh tính gắn với thiết bị.
2. Xác nhận thiết bị không còn được sử dụng để xác thực hoặc cung cấp dịch vụ.
3. Thu hồi chứng chỉ nếu không còn nhu cầu tin cậy hoặc nếu tổ chức không còn kiểm soát được khóa.
4. Thu hồi phiên, token và quyền truy cập liên quan.
5. Xóa dữ liệu và khóa theo chính sách xóa an toàn; nếu không thể xác minh việc xóa, sử dụng phương pháp hủy phương tiện lưu trữ phù hợp.
6. Xác nhận các bản sao lưu hoặc bản sao khóa liên quan được xử lý theo chính sách lưu giữ.
7. Cập nhật trạng thái tài sản, danh mục chứng chỉ và hồ sơ thanh lý.

Nếu thiết bị được tái sử dụng nội bộ, cần đánh giá liệu có thể xóa sạch và tái cấp phát an toàn hay không. Việc cài đặt lại hệ điều hành hoặc xóa tệp thông thường không nhất thiết xóa được mọi vật liệu khóa. Mức xử lý phải phù hợp với loại bộ nhớ, khả năng bảo vệ khóa và mức độ nhạy cảm của dữ liệu.

## 6. Chuyển chủ sở hữu thiết bị hoặc tài sản

Chuyển chủ sở hữu xảy ra khi thiết bị, dịch vụ hoặc tài sản được giao cho người khác, nhóm khác hoặc tổ chức khác. Quyền sở hữu tài sản vật lý và danh tính mật mã là hai vấn đề cần được xử lý riêng.

Ví dụ, một máy tính đang được cấp chứng chỉ đại diện cho nhân viên A được bàn giao cho nhân viên B. Nếu chứng chỉ và khóa riêng cũ vẫn được sử dụng, B có thể tiếp tục xác thực dưới danh tính của A. Điều này làm sai lệch trách nhiệm, nhật ký và chính sách truy cập.

### Nguyên tắc chuyển giao

- Không chuyển giao danh tính của chủ sở hữu cũ cho chủ sở hữu mới.
- Không chia sẻ hoặc bàn giao khóa riêng cá nhân của chủ cũ như một phần của tài sản.
- Thu hồi hoặc loại bỏ chứng chỉ gắn với danh tính cũ theo chính sách.
- Xóa hoặc hủy khóa riêng cũ khỏi thiết bị và bản sao lưu được kiểm soát.
- Xác minh danh tính và thẩm quyền của chủ sở hữu mới.
- Cấp chứng chỉ mới với danh tính, mục đích và phạm vi quyền phù hợp.
- Cập nhật hồ sơ tài sản, người chịu trách nhiệm và hệ thống phụ thuộc.

### Quy trình chuyển chủ sở hữu

**Bước 1: phê duyệt và xác nhận bàn giao**

Ghi nhận tài sản, chủ sở hữu hiện tại, chủ sở hữu mới, lý do chuyển giao, thời điểm hiệu lực và người phê duyệt. Kiểm tra xem tài sản có đang gắn với danh tính cá nhân, vai trò tổ chức hay danh tính thiết bị độc lập.

**Bước 2: kết thúc quyền của chủ sở hữu cũ**

Thu hồi quyền truy cập không còn cần thiết, đóng phiên, thu hồi token và xử lý chứng chỉ đại diện cho chủ sở hữu cũ. Nếu chủ cũ vẫn cần truy cập qua tài sản khác, cấp hoặc giữ thông tin xác thực phù hợp trên tài sản đó theo chính sách riêng.

**Bước 3: xử lý khóa và dữ liệu cũ**

Xóa hoặc hủy khóa riêng cũ theo chính sách và khả năng kỹ thuật. Xóa dữ liệu cá nhân hoặc dữ liệu nghiệp vụ không thuộc phạm vi người nhận mới. Nếu cần lưu trữ để đáp ứng yêu cầu pháp lý hoặc kiểm toán, lưu theo cơ chế kiểm soát riêng thay vì để người nhận mới truy cập tùy ý.

**Bước 4: đăng ký chủ sở hữu mới**

Xác minh danh tính, vai trò, thẩm quyền và nhu cầu sử dụng của người nhận mới. Đăng ký lại thiết bị hoặc tài sản dưới danh tính phù hợp. Tạo khóa mới trong phạm vi kiểm soát của chủ thể hoặc thiết bị mới.

**Bước 5: cấp và kiểm tra chứng chỉ mới**

Yêu cầu cấp chứng chỉ mới với thông tin chủ thể và mục đích phù hợp. Kiểm tra chuỗi tin cậy, thời hạn, giới hạn sử dụng và trạng thái. Xác nhận khóa riêng mới được bảo vệ và chỉ chủ thể được phép mới sử dụng.

**Bước 6: xác nhận hoàn tất**

Kiểm tra chủ cũ không còn quyền qua tài sản đã bàn giao, chủ mới truy cập được đúng phạm vi và các hệ thống phụ thuộc đã nhận thay đổi. Cập nhật danh mục tài sản và chứng chỉ.

### Chuyển thiết bị nhưng giữ danh tính thiết bị?

Một số thiết bị được quản lý như tài sản dùng chung, không đại diện cho một cá nhân. Trong trường hợp đó, chứng chỉ có thể đại diện cho danh tính thiết bị hoặc dịch vụ thay vì người đang cầm thiết bị. Tuy nhiên, việc chuyển người quản lý vẫn cần cập nhật quyền quản trị và hồ sơ sở hữu. Nếu mục đích, nhóm quản lý hoặc ranh giới tin cậy thay đổi, cần đánh giá lại việc cấp chứng chỉ và khóa mới.

Không nên mặc định rằng mọi thiết bị đều phải có chứng chỉ cá nhân hoặc mọi chứng chỉ thiết bị đều phải đổi khi người vận hành thay đổi. Quyết định dựa trên danh tính mà chứng chỉ đại diện và chính sách của tổ chức.

## 7. Khi nào cần thu hồi ngay?

Một số tình huống yêu cầu hành động nhanh vì tiếp tục tin cậy có thể gây thiệt hại:

- Thiết bị có khóa riêng bị mất hoặc bị đánh cắp và không thể xác nhận khóa được bảo vệ an toàn.
- Khóa riêng bị lộ, bị sao chép hoặc có dấu hiệu được sử dụng trái phép.
- Chủ thể không còn được phép đại diện cho danh tính ghi trong chứng chỉ.
- Chứng chỉ được cấp sai danh tính, sai mục đích hoặc vượt thẩm quyền.
- Thiết bị bị xâm nhập và có thể bị điều khiển để xác thực.
- CA hoặc khóa phát hành bị xâm phạm và chứng chỉ thuộc phạm vi ảnh hưởng.
- Tài sản bị chuyển giao ngoài quy trình và không xác định được ai đang kiểm soát khóa.

Trong tình huống có rủi ro cao, ưu tiên là ngăn tiếp tục truy cập, thu hồi chứng chỉ và các thông tin xác thực liên quan, sau đó mới hoàn tất điều tra chi tiết. Nếu chưa thể thu hồi ngay vì phụ thuộc CA hoặc hạ tầng, áp dụng biện pháp giảm thiểu như chặn danh tính, chặn thiết bị, giới hạn quyền hoặc từ chối kết nối tại các hệ thống do tổ chức quản lý.

Không phải mọi thay đổi nhân sự đều là sự cố. Khi người dùng rời tổ chức theo quy trình thông thường, việc thu hồi vẫn cần thực hiện đúng thời điểm hiệu lực của quyết định nhân sự và phối hợp với các hệ thống truy cập. Khi có dấu hiệu đánh cắp hoặc lộ khóa, quy trình ứng phó sự cố cần được kích hoạt.

## 8. Thu hồi phiên, token và quyền không gắn trực tiếp với chứng chỉ

Một chứng chỉ có thể được dùng để thiết lập phiên xác thực, sau đó hệ thống cấp token hoặc cookie phiên. Thu hồi chứng chỉ không nhất thiết làm phiên đã thiết lập tự động kết thúc. Tương tự, vô hiệu hóa tài khoản không phải lúc nào cũng hủy mọi token đã phát hành.

Khi xử lý mất thiết bị hoặc chuyển chủ sở hữu, cần kiểm tra:

- Phiên đăng nhập đang hoạt động trên thiết bị.
- Token truy cập, token làm mới hoặc thông tin xác thực tương đương.
- Khóa API, thông tin truy cập từ xa hoặc bí mật dịch vụ được lưu trên thiết bị.
- Chứng chỉ khác được dùng cho mục đích riêng.
- Quyền quản trị, quyền truy cập dữ liệu và quyền đăng ký thiết bị.
- Cơ chế ủy quyền hoặc phiên liên kết tới hệ thống bên ngoài.

Tổ chức cần biết hệ thống nào có khả năng thu hồi từng loại thông tin xác thực. Có thể phải thực hiện nhiều thao tác độc lập để bảo đảm thiết bị hoặc chủ sở hữu cũ không tiếp tục truy cập qua một đường khác.

## 9. Quản lý danh mục và bằng chứng kiểm toán

Không thể xử lý vòng đời hiệu quả nếu tổ chức không biết chứng chỉ nào đang được sử dụng, thuộc về ai và nằm trên tài sản nào. Danh mục chứng chỉ nên lưu các thông tin cần thiết để truy vết:

- Mã định danh chứng chỉ, dấu vân tay hoặc số sê-ri.
- Chủ thể và loại danh tính mà chứng chỉ đại diện.
- Thiết bị, dịch vụ hoặc tài sản liên quan.
- CA phát hành và đường dẫn tin cậy.
- Mục đích sử dụng và phạm vi môi trường.
- Not Before, Not After và trạng thái thu hồi.
- Chủ sở hữu, người quản lý và đơn vị chịu trách nhiệm.
- Ngày cấp, ngày triển khai, ngày thay thế và ngày ngừng sử dụng.
- Tham chiếu tới hồ sơ sự cố, thay đổi hoặc phê duyệt có liên quan.

Không ghi khóa riêng hoặc bí mật xác thực vào danh mục. Danh mục chỉ nên lưu tham chiếu an toàn tới nơi quản lý khóa hoặc thông tin trạng thái cần thiết.

### Bằng chứng cần lưu

Hồ sơ loại bỏ hoặc chuyển giao có thể bao gồm:

| Bằng chứng | Mục đích |
|---|---|
| Yêu cầu và phê duyệt | Chứng minh hành động có thẩm quyền và lý do rõ ràng |
| Mã tài sản và danh tính liên quan | Xác định đúng thiết bị, chứng chỉ và chủ thể |
| Kết quả yêu cầu thu hồi | Chứng minh yêu cầu đã được xử lý ở CA hoặc hệ thống quản lý |
| Kết quả kiểm tra trạng thái | Xác nhận bên xác minh có thể nhận biết trạng thái mới |
| Nhật ký vô hiệu hóa tài khoản, phiên và token | Chứng minh các đường truy cập liên quan đã được xử lý |
| Biên bản xóa hoặc hủy vật liệu khóa | Ghi nhận phạm vi và phương pháp xử lý khóa |
| Xác nhận bàn giao | Ghi nhận thời điểm và trách nhiệm giữa chủ cũ và chủ mới |
| Kiểm tra sau thay đổi | Xác nhận quyền cũ đã bị loại bỏ và quyền mới đúng phạm vi |

Hồ sơ cần bảo vệ khỏi sửa đổi trái phép và chỉ cho người có thẩm quyền truy cập. Không lưu dữ liệu nhạy cảm vượt quá nhu cầu kiểm toán.

## 10. Quy trình tổng hợp theo tình huống

| Tình huống | Thu hồi chứng chỉ | Xử lý khóa riêng | Xử lý quyền và phiên | Cấp mới |
|---|---|---|---|---|
| Chứng chỉ hết hạn theo lịch, khóa không có dấu hiệu xâm phạm | Theo chính sách và kế hoạch thay thế | Hủy hoặc lưu trữ theo chính sách | Kiểm tra phiên và quyền phụ thuộc | Cấp chứng chỉ mới nếu tiếp tục sử dụng |
| Thiết bị bị mất | Thường cần thu hồi sớm nếu khóa có thể mất kiểm soát | Coi khóa là có nguy cơ lộ; vô hiệu hóa hoặc thay thế | Chặn thiết bị, thu hồi phiên/token và đánh giá tài khoản | Đăng ký thiết bị thay thế, tạo khóa và chứng chỉ mới |
| Thiết bị thanh lý | Thu hồi nếu không còn được phép sử dụng | Xóa an toàn hoặc hủy vật liệu lưu trữ | Gỡ quyền, dịch vụ và thông tin truy cập | Không cấp nếu tài sản ngừng hoạt động |
| Chuyển thiết bị cho chủ sở hữu mới | Thu hồi chứng chỉ đại diện chủ cũ nếu không còn phù hợp | Loại bỏ khóa riêng cũ, tạo khóa mới khi cần | Gỡ quyền cũ, cấp quyền mới đúng phạm vi | Cấp chứng chỉ theo danh tính mới hoặc danh tính thiết bị đã xác minh |
| Khóa riêng bị lộ | Thu hồi khẩn cấp | Thay khóa; điều tra và xử lý bản sao | Chặn phiên, token và quyền liên quan | Cấp chứng chỉ mới cho khóa mới sau khi xác minh |
| Dịch vụ ngừng hoạt động | Thu hồi hoặc kết thúc theo chính sách | Hủy hoặc lưu giữ có kiểm soát | Gỡ quyền và kết nối phụ thuộc | Không cấp mới trừ khi dịch vụ được tái lập |

Bảng này là khung quyết định ban đầu. Mức độ khẩn cấp, nghĩa vụ lưu giữ và phương pháp hủy khóa phụ thuộc vào loại tài sản, chính sách tổ chức và yêu cầu pháp lý.

## 11. Những lỗi thường gặp

- **Chỉ xóa tệp chứng chỉ:** các bên khác vẫn có thể chấp nhận chứng chỉ; cần đánh giá và thu hồi nếu không còn được tin cậy.
- **Chờ chứng chỉ hết hạn sau khi thiết bị bị mất:** khóa riêng có thể bị sử dụng trái phép trong thời gian còn lại; cần xử lý theo rủi ro.
- **Chỉ thu hồi chứng chỉ mà quên phiên và token:** phiên đã thiết lập có thể tiếp tục hoạt động theo cơ chế riêng.
- **Khóa tài khoản nhưng bỏ qua danh tính thiết bị:** thiết bị có thể tiếp tục xác thực bằng chứng chỉ độc lập.
- **Bàn giao nguyên khóa riêng cho chủ mới:** làm mất khả năng quy trách nhiệm và có thể cho phép chủ mới đại diện danh tính cũ.
- **Cấp chứng chỉ mới nhưng dùng lại khóa bị lộ:** không loại bỏ nguy cơ từ khóa riêng đã bị sao chép.
- **Không kiểm tra truyền bá trạng thái thu hồi:** một số bên xác minh có thể còn dùng dữ liệu cũ hoặc không kiểm tra trạng thái.
- **Không cập nhật danh mục:** chứng chỉ đã thu hồi vẫn bị ghi nhận là đang hoạt động, gây nhầm lẫn trong các lần kiểm tra sau.
- **Xóa dữ liệu trước khi lưu bằng chứng cần thiết:** có thể làm mất thông tin phục vụ điều tra hoặc kiểm toán.
- **Không xác nhận quyền của chủ mới:** tài sản đã bàn giao nhưng chủ mới chưa được cấp quyền phù hợp, hoặc quyền cũ vẫn tồn tại.

## 12. Bài tập tự kiểm tra

1. Một máy tính chứa chứng chỉ thiết bị và khóa riêng bị thất lạc. Hãy lập danh sách hành động trong giờ đầu tiên, trong đó phân biệt thu hồi chứng chỉ, chặn thiết bị và thu hồi phiên.
2. Một chứng chỉ đã bị xóa khỏi máy chủ nhưng chưa hết hạn. Vì sao đối tác vẫn có thể chấp nhận nó? Cần làm gì để thông báo trạng thái không còn tin cậy?
3. Một nhân viên chuyển sang bộ phận khác và nhận lại thiết bị cũ của người tiền nhiệm. Xác định thông tin xác thực nào cần loại bỏ và quy trình cấp danh tính mới.
4. Một thiết bị dùng chứng chỉ đại diện cho chính thiết bị, không đại diện cho người sử dụng. Khi thay người quản lý thiết bị, trường hợp nào cần cấp chứng chỉ mới và trường hợp nào có thể giữ danh tính thiết bị?
5. Khóa riêng bị nghi ngờ đã được sao chép nhưng thiết bị vẫn đang hoạt động. Hãy xác định biện pháp ngăn chặn, thu hồi, thay khóa và điều tra cần thực hiện.
6. Xây dựng danh sách bằng chứng kiểm toán cho một lần thanh lý thiết bị có chứng chỉ và khóa riêng.
7. Một hệ thống xác nhận đã thu hồi chứng chỉ nhưng một dịch vụ phụ thuộc vẫn chấp nhận kết nối. Hãy phân tích các nguyên nhân có thể có và cách xác minh từng bên đang kiểm tra trạng thái thu hồi như thế nào.

## Kết luận

Loại bỏ chứng chỉ an toàn đòi hỏi xử lý trạng thái tin cậy của chứng chỉ, khóa riêng, danh tính, phiên và quyền truy cập. Khi thiết bị bị mất hoặc khóa có thể bị lộ, cần ngăn truy cập và thu hồi sớm theo quy trình ứng phó. Khi chuyển chủ sở hữu, phải kết thúc quyền và thông tin xác thực của chủ cũ, xử lý khóa cũ, xác minh chủ mới và cấp thông tin xác thực phù hợp. Xóa tệp không thay thế thu hồi; thu hồi cũng không tự động kết thúc mọi phiên. Danh mục chính xác và bằng chứng kiểm toán giúp tổ chức xác nhận việc loại bỏ hoặc chuyển giao đã hoàn tất.
