# Xác định mục đích, đối tượng đọc và mức chi tiết của mô hình BPMN

Một mô hình BPMN có ích khi người đọc dùng nó để trả lời được một câu hỏi cụ thể về công việc. Một sơ đồ rất nhiều ký hiệu vẫn có thể không giúp trưởng bộ phận quyết định điều gì; một sơ đồ quá ngắn lại có thể che mất nhánh ngoại lệ khiến người thực hiện hiểu sai quy tắc. Trước khi vẽ, Business Analyst cần chốt mô hình được dùng để làm gì, ai sẽ đọc và chi tiết nào cần thiết cho quyết định đó.

Trong công việc BA, mô hình có thể phục vụ khảo sát hiện trạng, thống nhất cách vận hành, phân tích chênh lệch, đặc tả thay đổi hoặc chuẩn bị nghiệm thu. Mỗi mục đích đòi hỏi một cách trình bày và một bộ bằng chứng phù hợp. BPMN cung cấp ngôn ngữ mô hình hóa; nó không tự xác định phạm vi khảo sát hay bảo đảm rằng quy trình trên hình phản ánh đúng thực tế.

Sau bài học, bạn có thể:

- Viết bản mô tả ngắn về mục đích, người đọc, phạm vi và cách sử dụng một mô hình.
- Chọn mức chi tiết đủ để trả lời câu hỏi nghiệp vụ, rồi tách phần cần đào sâu thành mô hình con hoặc tài liệu liên kết.
- Phân biệt hiện trạng đã quan sát, quy tắc đã xác nhận và phương án đang đề xuất.
- Xác định dữ liệu cần có để mô hình hỗ trợ đo thời gian chờ và tỷ lệ phân sai cấp duyệt.

## 1. Bắt đầu bằng câu hỏi, sau đó mới chọn ký hiệu

Yêu cầu “vẽ quy trình duyệt phiếu” còn quá rộng. Nó chưa cho biết cần giải quyết việc gì: giải thích quy trình cho người mới, xác định nơi chờ lâu, kiểm tra điều kiện phân cấp hay thiết kế một hệ thống tự động phân luồng. Nếu chưa làm rõ, các bên có thể cùng đồng ý với một hình nhưng hiểu khác nhau về giá trị và mức đầy đủ của nó.

Một mục đích tốt nêu được ba yếu tố:

> Mô hình giúp **ai** trả lời **câu hỏi nào**, để thực hiện **quyết định hoặc hành động gì**.

Ví dụ trong tình huống học tập:

> Mô hình giúp BA và đại diện người xử lý xác nhận thứ tự kiểm tra phiếu, điểm trả bổ sung và điều kiện chọn cấp duyệt, để thống nhất phạm vi thay đổi chức năng phân luồng.

Mục đích này rõ hơn câu “mô tả quy trình”. Nó cho biết mô hình phải thể hiện điều kiện nào, cần ai xác nhận và vì sao phải có các nhánh đó. Nó chưa yêu cầu thể hiện thiết kế màn hình, cấu trúc bảng dữ liệu hay mọi cuộc gọi API.

| Câu hỏi cần trả lời | Thông tin cần thể hiện | Sản phẩm hỗ trợ quyết định |
|---|---|---|
| Những nhóm nào tham gia và công việc chuyển giữa họ ở đâu? | Các chặng chính, trách nhiệm và điểm bàn giao | Mô hình tổng quan để thống nhất phạm vi phối hợp |
| Phiếu đi theo nhánh nào với từng điều kiện? | Công việc, thứ tự kiểm tra, điều kiện rẽ nhánh, các kết quả trong phạm vi | Mô hình nghiệp vụ để xác nhận luồng xử lý |
| Vì sao phiếu chờ lâu trước khi được xử lý? | Điểm bắt đầu chờ, điểm bắt đầu làm, nguồn dấu thời gian, trạng thái còn chờ | Mô hình cùng định nghĩa chỉ số và dữ liệu quan sát |
| Phần nào sẽ được phần mềm thực hiện? | Ranh giới tự động/thủ công, đầu vào, đầu ra và lỗi có liên quan | Mô hình chi tiết cùng đặc tả bổ sung |
| Làm sao chứng minh thay đổi đáp ứng yêu cầu? | Luồng và nhánh liên kết với quy tắc, ca kiểm thử, điều kiện nghiệm thu | Mô hình làm nền cho truy vết yêu cầu và kiểm thử |

Không nhất thiết dùng một sơ đồ duy nhất cho toàn bộ các câu hỏi. Các góc nhìn có thể dùng chung một phạm vi quy trình nhưng trình bày lượng thông tin khác nhau. Điều cần giữ nhất quán là tên hoạt động, ranh giới, quy tắc và ý nghĩa các kết quả.

## 2. Xác định người đọc bằng nhiệm vụ của họ

Chỉ ghi “đối tượng đọc: nghiệp vụ và kỹ thuật” chưa đủ. Trong mỗi nhóm có những nhu cầu khác nhau. Người quản lý muốn biết trách nhiệm và tác động; người trực tiếp làm muốn kiểm tra liệu luồng có phản ánh công việc thật; người phát triển muốn biết hành vi hệ thống cần có; người kiểm thử muốn biết nhánh nào tạo ra kết quả nào.

| Nhóm người đọc | Họ thường cần xác nhận điều gì? | Mức chi tiết phù hợp khi bắt đầu |
|---|---|---|
| Người quản lý hoặc người quyết định phạm vi | Điểm bắt đầu/kết thúc, vai trò, nơi bàn giao, vấn đề và phạm vi thay đổi | Tổng quan, kèm các nhánh có ảnh hưởng đến quyết định |
| Người thực hiện nghiệp vụ | Thứ tự công việc, thông tin sử dụng, ngoại lệ thực sự xảy ra, trách nhiệm xử lý | Chi tiết nghiệp vụ trong phạm vi họ có thể xác nhận |
| BA và người phụ trách quy tắc | Điều kiện, nhánh loại trừ, tình huống chưa rõ, quan hệ với yêu cầu | Chi tiết nghiệp vụ và liên kết tới danh mục quy tắc |
| Nhóm phát triển | Tác vụ hệ thống, hợp đồng dữ liệu, điểm tích hợp và lỗi cần xử lý | Chi tiết của phần có yêu cầu thay đổi, kèm đặc tả ngoài sơ đồ |
| Nhóm kiểm thử hoặc nghiệm thu | Đường đi tương ứng với dữ liệu đầu vào, kết quả mong đợi, bằng chứng đạt | Nhánh nghiệp vụ và liên kết ca kiểm thử có thể kiểm chứng |

Đây là cách phân tích nhu cầu đọc, không phải quy định rằng chức danh nào chỉ được xem loại sơ đồ nào. Một người có thể đọc nhiều góc nhìn; một buổi làm việc cũng có thể cần cả tổng quan lẫn phần chi tiết của một đoạn.

Có thể hỏi từng nhóm bằng những câu cụ thể:

- Sau khi xem mô hình, anh/chị cần xác nhận hay quyết định điều gì?
- Có chi tiết nào nếu không hiện trên hình thì dễ hiểu sai cách xử lý?
- Tên hoạt động nào đang có nhiều cách hiểu?
- Anh/chị có đủ thông tin để xác nhận phần nào, và phần nào cần người khác xác nhận?
- Nội dung nào nên đưa sang phụ lục để hình chính dễ đọc hơn?

Việc một người đọc hiểu sơ đồ không đồng nghĩa họ có thẩm quyền xác nhận mọi quy tắc trên sơ đồ. BA cần ghi rõ phạm vi xác nhận của từng người. Nếu chưa biết ai có quyền quyết định, đó là vấn đề cần làm rõ trong quản trị yêu cầu, không phải lý do để tự gán quyền cho một vai trò trong mô hình.

## 3. Chốt phạm vi trước khi quyết định độ sâu

Mức chi tiết chỉ có ý nghĩa khi biết đang mô hình hóa đoạn nào của công việc. Hai sơ đồ có thể khác nhau vì phạm vi khác nhau, không phải vì một sơ đồ “thiếu bước”.

Một bản mô tả phạm vi nên có:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đối tượng được theo dõi | Một lượt xử lý phiếu, một phiếu xuyên suốt nhiều lần bổ sung hay một giao dịch khác? |
| Điểm bắt đầu | Sự kiện nào khiến một trường hợp được đưa vào phạm vi? |
| Điểm kết thúc | Kết quả nào đánh dấu phần việc này đã kết thúc? |
| Công việc nằm trong phạm vi | Những hoạt động nào BA đang khảo sát hoặc đặc tả? |
| Công việc nằm ngoài phạm vi | Những đoạn nào chỉ cần liên kết tới quy trình khác? |
| Tổ chức và hệ thống liên quan | Những bên nào có trao đổi hoặc trách nhiệm được xác nhận? |
| Góc nhìn và thời điểm | Đây là hiện trạng quan sát tại thời điểm nào hay phương án tương lai nào? |

Ví dụ giả lập: mô hình “Kiểm tra và phân luồng phiếu” bắt đầu khi tiếp nhận một lượt gửi phiếu và kết thúc khi lượt đó được phân công đến cấp duyệt phù hợp, được trả để bổ sung hoặc dừng do số tiền không đạt điều kiện. Quyết định duyệt cuối cùng, thực hiện thanh toán và hạch toán nằm ngoài phạm vi ví dụ này.

Cách tổ chức thành “một lượt gửi” là lựa chọn phạm vi của bài tập. Nếu người gửi bổ sung rồi gửi lại cùng mã phiếu, có thể có nhiều lượt xử lý thuộc một phiếu. Cần phân biệt mã phiếu với mã lượt nếu cách đo hoặc mô hình cần tách chúng. Không tự coi mỗi lần gửi lại là một phiếu mới, cũng không cộng mọi lượt thành một lần xử lý mà không định nghĩa.

Một phạm vi khác có thể kéo dài từ tiếp nhận đến khi người có thẩm quyền bắt đầu xử lý. Khi ấy mô hình phục vụ trực tiếp câu hỏi về chờ sau phân công. Nếu vẫn kết thúc ở lúc phân công, dữ liệu lúc người duyệt bắt đầu làm phải được lấy từ đoạn tiếp theo hoặc từ nhật ký liên kết; hình hiện tại không tự cung cấp dấu thời gian đó.

## 4. Phân biệt hiện trạng, quy tắc và phương án tương lai

Trước khi chọn mức chi tiết, cần ghi rõ mô hình đang thể hiện điều gì:

- **As-Is:** công việc đã được quan sát và xác nhận trong phạm vi nêu rõ.
- **Quy tắc làm căn cứ:** điều kiện được dùng để đánh giá cách xử lý đúng hay sai.
- **To-Be:** cách xử lý dự kiến sau thay đổi, còn cần phê duyệt hoặc xác nhận theo phạm vi dự án.

Ví dụ, quy tắc nói phiếu hợp lệ, đủ chứng từ từ 20 triệu đồng phải đến giám đốc. Nếu một hồ sơ thực tế 25 triệu đồng lại được đưa cho trưởng bộ phận, mô hình hiện trạng cần phản ánh cách đi sai đó khi nó thuộc mục tiêu khảo sát, kèm bằng chứng và ghi nhận vi phạm. Không được sửa hình As-Is thành đúng quy tắc rồi kết luận hiện trạng không có sai cấp.

Ngược lại, một sơ đồ được xây dựng từ quy tắc để thảo luận cách phân luồng tương lai phải mang nhãn dự thảo hoặc To-Be phù hợp. Nó không phải bằng chứng rằng hệ thống hiện tại đã làm như vậy.

Mức chi tiết không sửa được sự nhập nhằng này. Một sơ đồ rất chi tiết nhưng không rõ “đã xảy ra” hay “mong muốn xảy ra” vẫn dễ dẫn tới quyết định sai.

## 5. Chọn ba mức chi tiết làm việc

Các mức dưới đây là quy ước thực hành để trao đổi trong nhóm; chúng không phải ba loại sơ đồ bắt buộc được đặt tên chính thức bởi BPMN. Nhóm cần thống nhất cách dùng và điều kiện chuyển từ mức này sang mức khác.

### 5.1. Mức tổng quan: nhìn được hành trình và ranh giới

Mức này thể hiện một số chặng có ý nghĩa nghiệp vụ, các bên tham gia chính và điểm bàn giao quan trọng. Một chặng có thể là một subprocess để người đọc mở phần chi tiết khi cần.

Với ví dụ phân luồng phiếu, các chặng tổng quan có thể là:

1. Tiếp nhận lượt gửi phiếu.
2. Kiểm tra điều kiện tiếp nhận và hồ sơ.
3. Xác định cấp có thẩm quyền.
4. Chuyển phiếu hoặc trả thông tin theo kết quả kiểm tra.

Tổng quan phải đủ trung thực để người đọc không hiểu rằng mọi phiếu đều được chọn cấp duyệt. Nếu nhánh trả bổ sung ảnh hưởng trực tiếp tới quyết định đang bàn, nên cho thấy kết quả đó trên hình hoặc ghi rõ trong mô tả subprocess. Không dùng sự đơn giản hóa để che điều kiện quan trọng.

Mức này phù hợp để chốt phạm vi, giới thiệu bối cảnh và xác định đoạn cần khảo sát sâu. Nó thường chưa đủ để phát triển chức năng phân luồng hoặc viết đầy đủ ca nghiệm thu.

### 5.2. Mức nghiệp vụ: nhìn được điều kiện, trách nhiệm và kết quả

Mức này trả lời “đi theo đường nào, ai chịu trách nhiệm, vì sao và tạo ra kết quả gì”. Cần làm rõ:

- Hoạt động có ý nghĩa nghiệp vụ và thứ tự giữa chúng.
- Điều kiện rẽ nhánh cùng tên nhánh dễ hiểu.
- Trách nhiệm của vai trò đã được xác nhận.
- Điểm bàn giao và thông tin cần có để tiếp tục.
- Những ngoại lệ liên quan tới mục đích mô hình.
- Điều còn chưa rõ và nguồn cần xác nhận.

Đây là mức phù hợp để thảo luận thứ tự kiểm tra số tiền, kiểm tra chứng từ và chọn cấp duyệt trong bài tập. Người đọc phải nhìn thấy rằng nhánh thiếu chứng từ đi ra trước bước chọn cấp, thay vì hiểu rằng hệ thống chọn sẵn cấp rồi mới trả bổ sung.

### 5.3. Mức phục vụ triển khai: làm rõ phần cần thực thi

Khi mục đích là thiết kế hoặc tự động hóa, có thể phải làm rõ loại tác vụ, dữ liệu vào/ra, trao đổi giữa các participant, tình huống lỗi và hành vi khi chờ. Tuy nhiên, chỉ thêm chi tiết tại đoạn thực sự thuộc phạm vi yêu cầu.

Một sơ đồ có nhiều ký hiệu không tự trở thành mô hình thực thi được. Muốn thực thi còn cần môi trường phù hợp, cấu hình, dữ liệu, biểu thức và các đặc tả có liên quan. Tên API hay trường cơ sở dữ liệu chỉ nên đưa vào tài liệu kỹ thuật khi chúng giúp quyết định hoặc triển khai phần đang làm.

Với bài tập này, chưa có thiết kế hệ thống, cơ chế gửi thông báo hoặc hợp đồng API được xác nhận. Do đó không tự thêm tác vụ “gọi API phê duyệt”, bộ định thời nhắc việc hay chính sách thử lại như thể đó là yêu cầu có thật.

## 6. Quy tắc chọn và giữ mức trừu tượng nhất quán

Một hoạt động nên được tách sâu hơn khi người đọc cần phân biệt các công việc bên trong để xác nhận trách nhiệm, điều kiện, dữ liệu hoặc thời gian. Nếu việc tách không hỗ trợ câu hỏi nào, có thể giữ ở mức gộp.

Ví dụ “Kiểm tra phiếu” có thể phù hợp ở hình tổng quan, nhưng quá gộp khi cần xác nhận rằng số tiền được kiểm tra trước chứng từ. Ở hình nghiệp vụ, cần tách ít nhất hai quyết định đó và thể hiện đường đi rõ ràng.

Ngược lại, “Mở màn hình”, “Bấm ô nhập số tiền”, “Chuyển con trỏ” thường thuộc hướng dẫn thao tác hoặc thiết kế giao diện. Chỉ đưa thành hoạt động quy trình khi hành động ấy có ý nghĩa nghiệp vụ riêng đối với mục đích đang phân tích. Một lần nhấp chuột không tự động tương đương một tác vụ BPMN.

Một số nguyên tắc thực hành:

- Đặt tên tác vụ bằng động từ và đối tượng, chẳng hạn “Kiểm tra số tiền”, “Kiểm tra chứng từ”, “Phân công người duyệt”.
- Gộp các bước có cùng mục đích khi người đọc không cần phân biệt chúng để ra quyết định.
- Tách khi có thay đổi trách nhiệm, điều kiện quyết định hoặc kết quả nghiệp vụ cần quan sát.
- Nếu dùng subprocess, giữ đầu vào, đầu ra và ý nghĩa kết thúc nhất quán với sơ đồ cha.
- Ghi vấn đề chưa rõ thành câu hỏi hoặc giả định, không biến thành một bước chắc chắn trên hình.

Không có số lượng tác vụ tối ưu áp dụng cho mọi mô hình. Khi hình khó đọc, hãy xem có đang trộn nhiều phạm vi, nhiều người đọc hoặc nhiều mức chi tiết không. Thu nhỏ chữ để nhét thêm công việc thường không giải quyết được nguyên nhân.

## 7. Dùng BPMN đủ để người đọc hiểu đúng

Đối với phạm vi của bài này, BA cần chú ý ý nghĩa của một số phần tử cơ bản:

| Phần tử | Vai trò trong mô hình | Lưu ý khi chọn chi tiết |
|---|---|---|
| Start event | Cho biết điều gì khởi phát quy trình được mô hình hóa | Nêu rõ sự kiện bắt đầu trong phạm vi, không dùng chỉ để trang trí |
| Task | Một đơn vị công việc ở mức đang xét | Không trộn tác vụ lớn toàn quy trình với thao tác rất nhỏ mà không có lý do |
| Exclusive gateway | Chọn một đường đi dựa trên điều kiện ở điểm rẽ nhánh | Điều kiện phải rõ và phù hợp thứ tự kiểm tra; gateway không tự làm công việc kiểm tra |
| End event | Đánh dấu kết thúc một đường đi trong phạm vi | Tên kết quả cần giúp phân biệt đã phân công, trả bổ sung hoặc kết quả khác |
| Subprocess | Gói một phần công việc có thể mô tả chi tiết bên trong | Giữ quan hệ giữa hình tổng quan và mô hình con có thể truy vết |
| Lane | Phân chia hoạt động trong một process theo cách tổ chức đã chọn | Thường dùng theo vai trò, nhưng cần thống nhất ý nghĩa; không mặc định lane là trạng thái |
| Pool | Biểu diễn một participant trong collaboration | Không tạo pool cho mỗi phòng ban chỉ vì muốn chia nhóm trên hình |

Sequence flow mô tả thứ tự điều khiển trong một process. Khi mô hình hóa trao đổi giữa các participant ở các pool khác nhau, dùng message flow theo ý nghĩa BPMN; không kéo sequence flow xuyên pool để mô tả việc gửi yêu cầu. Việc chọn pool/lane cần dựa vào ranh giới tham gia thực sự, không chỉ dựa vào sơ đồ tổ chức.

Bản thảo cũng có thể bắt đầu bằng danh sách bước và điều kiện trước khi đưa vào công cụ vẽ. Danh sách ấy là vật liệu thiết kế, chưa thay thế cho một mô hình BPMN đầy đủ. BA cần thống nhất người đọc có cần hiểu ký hiệu ngay trong buổi làm việc hay cần phần giải thích ngắn trước đó.

## 8. Ví dụ: viết bản mô tả mô hình trước khi vẽ

Toàn bộ tình huống dưới đây là dữ liệu học tập giả lập. Các quy tắc được cung cấp cho bài tập là:

1. Kiểm tra số tiền trước; số tiền phải là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Đề bài không cung cấp danh mục chứng từ, thời hạn xử lý, quyền duyệt thay, điều kiện phê duyệt cuối cùng hoặc chỉ tiêu đạt. Những nội dung đó phải để mở khi chưa có dữ liệu xác nhận.

### 8.1. Bản mô tả ngắn cho mô hình nghiệp vụ

| Thuộc tính | Nội dung lựa chọn cho bài tập |
|---|---|
| Tên mô hình | Kiểm tra và phân luồng một lượt gửi phiếu |
| Mục đích | Xác nhận thứ tự kiểm tra và điều kiện chọn cấp để làm cơ sở đặc tả phân luồng |
| Người đọc chính | BA và người đại diện có khả năng xác nhận công việc kiểm tra, phân luồng |
| Người đọc bổ sung | Nhóm phát triển và kiểm thử khi chuyển sang đặc tả thay đổi |
| Góc nhìn | Luồng dự thảo xây dựng từ quy tắc bài tập; chưa phải As-Is đã khảo sát |
| Bắt đầu | Tiếp nhận một lượt gửi phiếu |
| Kết thúc | Lượt được phân công đúng cấp, trả bổ sung hoặc dừng vì số tiền không hợp lệ |
| Mức chi tiết | Nghiệp vụ: tách kiểm tra tiền, kiểm tra chứng từ và quyết định cấp duyệt |
| Ngoài phạm vi | Quyết định duyệt cuối cùng, thanh toán, hạch toán và thiết kế tích hợp |
| Phần cần làm rõ | Cách xử lý số tiền sai, danh mục chứng từ, người thực hiện từng tác vụ và nguồn nhật ký |

Ở nhánh số tiền không hợp lệ, bài tập chỉ xác nhận không được đi tiếp tới chọn cấp. Để có điểm kết thúc minh họa, giả định riêng của bản thảo là ghi nhận lỗi và kết thúc lượt hiện tại để người gửi sửa. Đây là giả định thiết kế cần xác nhận, không phải quy định nghiệp vụ được suy ra từ đề bài.

### 8.2. Nội dung cần hiện ở hình nghiệp vụ

Có thể lập danh sách nút trước khi vẽ như sau:

| Mã | Hoạt động hoặc điểm quyết định | Đường đi cần thể hiện |
|---|---|---|
| B0 | Tiếp nhận lượt gửi phiếu | Sang B1 |
| B1 | Kiểm tra số tiền | Sang G1 |
| G1 | Số tiền là số nguyên dương? | Không: nhánh xử lý lỗi theo giả định; có: sang B2 |
| B2 | Kiểm tra chứng từ | Sang G2 |
| G2 | Đủ chứng từ? | Không: trả bổ sung và kết thúc lượt; có: sang G3 |
| G3 | Số tiền dưới 20.000.000 đồng? | Có: B3; không: B4 |
| B3 | Phân công trưởng bộ phận | Kết thúc lượt phân luồng |
| B4 | Phân công giám đốc | Kết thúc lượt phân luồng |

G3 chỉ được đi tới sau khi G1 và G2 đã đạt. Vì vậy nhánh “không dưới 20.000.000 đồng” ở G3 tương ứng với từ 20.000.000 đồng trong miền dữ liệu đã hợp lệ; nó không phải nơi để xử lý số âm, số thập phân hoặc giá trị không xác định.

Chưa có bằng chứng về người kiểm tra hoặc hệ thống tự phân công, nên danh sách trên chưa tự gán các tác vụ vào lane của một bộ phận hay ứng dụng cụ thể. Có thể dùng bản thảo để hỏi trách nhiệm, sau đó hoàn thiện mô hình khi được xác nhận.

### 8.3. Những chi tiết nên nằm ngoài hình chính

Danh mục chứng từ có thể là tài liệu tham chiếu. Quy tắc ngưỡng có thể được đặt trong bảng quy tắc hoặc mô hình quyết định DMN khi mục tiêu và độ phức tạp phù hợp. Khi liên kết ra ngoài, cần bảo đảm người đọc biết đang dùng phiên bản nào và hình không làm sai thứ tự kiểm tra.

Đặc tả dữ liệu cần nêu đơn vị đồng, kiểu giá trị được chấp nhận và cách xử lý đầu vào không đọc được. Bài tập dùng trực tiếp giá trị số nguyên, nên chưa có quy ước chuyển chuỗi “20 triệu”, dấu phân cách hoặc đơn vị khác. Không tự thêm cách chuyển đổi rồi coi đó là yêu cầu đã xác nhận.

## 9. Chọn dữ liệu đo cùng lúc với chọn mô hình

Nếu mục đích chỉ là giải thích các nhánh, mô hình nghiệp vụ ở trên có thể đủ cho buổi thảo luận đầu tiên. Nếu mục đích có đánh giá hiệu quả, phải xác định thêm dữ liệu quan sát. Vẽ một ô “Chờ duyệt” không tạo ra dữ liệu về thời gian chờ.

### 9.1. Thời gian chờ

Một định nghĩa làm việc cho ví dụ này là:

> Thời gian chờ sau phân công = thời điểm người được phân công bắt đầu xử lý − thời điểm phiếu được phân công cho người đó.

Đây là định nghĩa chỉ số của bài tập, chưa phải SLA của một tổ chức. Cần xác nhận cách dùng khi áp dụng thực tế.

Để tính được, cần có mã phiếu, mã lượt hoặc lần phân công khi cần, thời điểm phân công, thời điểm bắt đầu xử lý, người/cấp thực tế được phân công và nguồn ghi nhận sự kiện. Nếu có phân công lại, phải xác định đang đo lần đầu, từng lần hay thời gian tới khi đúng cấp bắt đầu; các cách đó cho ra các chỉ số khác nhau.

Phiếu chưa bắt đầu tại thời điểm chốt dữ liệu có tuổi chờ đang mở. Không điền thời gian chờ bằng 0 và không lấy thời điểm chốt làm thời điểm bắt đầu thực tế. Nên báo riêng các lượt đã bắt đầu và các lượt còn chờ.

Không cần thêm timer event chỉ để biểu diễn mọi khoảng chờ. Timer trong BPMN có ý nghĩa hành vi theo thời gian; khi chưa có quy tắc hết hạn, nhắc việc hay kích hoạt theo thời gian, không tự tạo hành vi đó để phục vụ báo cáo.

### 9.2. Tỷ lệ sai cấp

Với cách quan sát lần phân công đầu tiên, có thể định nghĩa:

> Tỷ lệ sai cấp = số lượt hợp lệ, đủ chứng từ được phân công lần đầu sai cấp / tổng số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

Cần nêu rõ kỳ dữ liệu, đơn vị đếm và tình trạng đủ dữ liệu. Phiếu thiếu chứng từ chưa được chọn cấp không thuộc mẫu số của định nghĩa này. Một phiếu chưa có thông tin phân công cũng không được tự coi là phân đúng. Nếu mục tiêu khác, chẳng hạn đếm mọi lần phân công sai, cần định nghĩa mẫu số khác và dùng tên chỉ số tương ứng.

Chỉ số này yêu cầu đối chiếu cấp thực tế với cấp đúng theo quy tắc tại thời điểm áp dụng. Nhãn tác vụ “Phân công đúng cấp” trên mô hình To-Be không chứng minh tỷ lệ sai cấp thực tế bằng 0.

## 10. Bài thực hành: chọn mô hình cho một cuộc họp

### Đề bài

Một nhóm giả lập muốn rà soát chức năng phân luồng. Người quản lý có 15 phút để thống nhất phạm vi thay đổi; sau đó BA làm việc với người xử lý để xác nhận chi tiết nghiệp vụ. Nhóm kỹ thuật sẽ tham gia ở buổi tiếp theo.

Các quy tắc tiền, chứng từ và ngưỡng duyệt giữ nguyên như phần 8. Bảng dưới là dữ liệu giả lập về sáu lượt gửi khác nhau. Mọi số tiền có đơn vị đồng; các thời điểm trong cùng ngày, cùng múi giờ. Dữ liệu phân công đầu tiên của các lượt trong bảng được giả định đầy đủ. Dấu “—” nghĩa là sự kiện không có hoặc chưa xảy ra theo mô tả, không phải giá trị thời gian bằng 0.

| Lượt | Số tiền | Chứng từ tại lần kiểm tra | Kết quả thực tế quan sát | Phân công đầu tiên | Bắt đầu tại người được phân công |
|---|---:|---|---|---|---|
| L01 | 19.000.000 | Đủ | Phân công trưởng bộ phận | 10:00 | 10:08 |
| L02 | 20.000.000 | Đủ | Phân công giám đốc | 10:05 | 10:17 |
| L03 | 0 | Chưa kiểm tra | Dừng do số tiền không hợp lệ; chưa chọn cấp | — | — |
| L04 | 25.000.000 | Thiếu | Trả bổ sung trước khi chọn cấp | — | — |
| L05 | 25.000.000 | Đủ | Thực tế phân công sai cho trưởng bộ phận; sau đó có chuyển lại | 10:20 | 10:35 |
| L06 | 18.000.000 | Đủ | Phân công trưởng bộ phận; xác nhận còn chưa bắt đầu tại 11:00 | 10:40 | — |

Không có thời điểm bắt đầu ở cấp đúng sau chuyển lại của L05. Không được suy ra thời điểm đó từ 10:35, vì 10:35 là lúc người được phân công đầu tiên bắt đầu xử lý.

Hãy thực hiện:

1. Viết mục đích và người đọc chính của mô hình dùng trong cuộc họp 15 phút.
2. Chọn mức chi tiết cho cuộc họp đó và mức chi tiết cho buổi xác nhận nghiệp vụ tiếp theo.
3. Nêu phạm vi mô hình, ít nhất ba chi tiết phải hiện và hai chi tiết có thể đưa sang tài liệu liên kết.
4. Chỉ ra những nhánh bắt buộc phải giữ để người đọc không hiểu sai quy tắc.
5. Nêu dữ liệu nào cần liên kết nếu mô hình kết thúc ở phân công nhưng nhóm muốn đo chờ tới lúc bắt đầu.
6. Theo định nghĩa đo lần phân công đầu tiên ở phần 9, tính tỷ lệ sai cấp, thời gian chờ của lượt đã bắt đầu và tuổi chờ mở của L06.
7. Nêu điều mô hình As-Is phải thể hiện về L05 và điều chưa thể kết luận từ dữ liệu.

### Gợi ý tự đối chiếu

**Mục đích và mức chi tiết.** Với người quản lý, một câu trả lời phù hợp là dùng mô hình tổng quan để thống nhất thay đổi tập trung vào kiểm tra và phân luồng, cùng các kết quả chính. Buổi làm việc với người xử lý cần mô hình nghiệp vụ, thể hiện riêng kiểm tra tiền, kiểm tra chứng từ và chọn cấp. Không cần đưa thiết kế API vào cuộc họp khi chưa có yêu cầu hoặc dữ liệu kỹ thuật.

**Phạm vi và điều kiện.** Hình phải giúp người đọc hiểu số tiền được kiểm tra đầu tiên; thiếu chứng từ được trả bổ sung trước khi chọn cấp; 20.000.000 đồng thuộc giám đốc. Có thể liên kết ra danh mục chứng từ và đặc tả dữ liệu khi các tài liệu ấy đã có chủ sở hữu, phiên bản và nội dung được xác nhận. Hiện bài tập chưa cung cấp danh mục chứng từ nên không được tự viết một danh mục như chính sách thật.

**Dữ liệu đo.** Nếu phạm vi hình kết thúc ở lúc phân công, cần nối mã lượt và lần phân công với nhật ký người nhận bắt đầu xử lý ở phần việc tiếp theo. Thời điểm tiếp nhận hoặc trả bổ sung không thể tự thay thế thời điểm phân công trong công thức đã chọn.

**Tỷ lệ sai cấp.** L01, L02, L05 và L06 hợp lệ, đủ chứng từ và có lần phân công đầu tiên. L05 sai cấp; ba lượt còn lại đúng cấp. Vì vậy tỷ lệ là 1/4 = 25%. L03 và L04 không thuộc mẫu số này. Việc L05 được chuyển lại sau đó không xóa sự kiện phân công đầu tiên sai.

**Thời gian chờ.** L01 chờ 8 phút, L02 chờ 12 phút, L05 chờ 15 phút tại lần phân công đầu tiên. Trung bình của ba lượt đã bắt đầu là (8 + 12 + 15)/3 = 35/3, xấp xỉ 11,67 phút. Chỉ số này bao gồm một lần phân công sai và không có nghĩa là thời gian chờ đến khi đúng cấp bắt đầu. L06 còn chờ tại 11:00, với tuổi chờ mở 20 phút kể từ 10:40; báo riêng, không đưa 0 hoặc 20 vào trung bình thời gian chờ đã hoàn tất.

**As-Is và giới hạn kết luận.** Nếu mục tiêu là khảo sát thực tế, phải giữ việc L05 đã đi sai cấp, kèm nguồn quan sát. Có thể xây một mô hình To-Be đáp ứng đúng quy tắc, nhưng không dùng hình đó thay cho bằng chứng hiện trạng. Dữ liệu chưa đủ để tính chờ tới khi đúng cấp bắt đầu ở L05, chưa chứng minh nguyên nhân sai và chưa cho biết mức 25% có đại diện cho toàn bộ hoạt động hay không.

## 11. Các dấu hiệu cần điều chỉnh bản mô tả mô hình

| Dấu hiệu trong trao đổi | Vấn đề có thể đang xảy ra | Cách điều chỉnh |
|---|---|---|
| Người đọc hỏi “hình này để quyết định gì?” | Mục đích chưa gắn với hành động cụ thể | Viết lại câu mục đích và đầu ra cần xác nhận |
| Người quản lý không tìm được điểm bắt đầu/kết thúc | Hình đang quá sâu hoặc phạm vi chưa rõ | Bổ sung góc nhìn tổng quan và ranh giới |
| Người xử lý nói “chỗ này còn nhánh trả về” | Đã gộp mất điều kiện quan trọng hoặc thiếu bằng chứng | Ghi nhánh, làm rõ điều kiện rồi cập nhật đúng mức |
| Nhóm kỹ thuật coi mọi ô là một chức năng tự động | Chưa phân biệt trách nhiệm và mức đặc tả | Xác nhận tác vụ thủ công/tự động và liên kết yêu cầu |
| Chỉ số được nêu nhưng không biết lấy mốc thời gian nào | Mục đích đo chưa đi cùng định nghĩa dữ liệu | Xác định sự kiện, định danh và nguồn nhật ký |
| Mọi người đồng ý hình nhưng hiểu khác về “đúng” | Đang trộn As-Is với quy tắc hoặc To-Be | Ghi rõ góc nhìn, nguồn và phạm vi xác nhận |

Sau khi thống nhất mục đích, người đọc và mức chi tiết, BA mới có cơ sở chọn phần tử BPMN, tổ chức cuộc walkthrough và quản lý các phiên bản tiếp theo. Trước mỗi lần mở rộng sơ đồ, hãy kiểm tra chi tiết mới giúp ai trả lời câu hỏi nào và bằng chứng nào cho phép đưa nó vào mô hình.