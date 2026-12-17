# Nhận diện người dùng, khách hàng, đơn vị vận hành và bên ra quyết định

Một danh sách người dự họp chưa phải danh sách các bên liên quan. Người trực tiếp nhập phiếu có thể không được mời; người mua phần mềm có thể không sử dụng hằng ngày; nhóm vận hành có thể chỉ được gọi khi triển khai đã xong. Những thiếu sót này làm yêu cầu dựa vào một phần thực tế và khiến trách nhiệm bị bỏ trống khi có ngoại lệ.

Bài học mở đầu chương **Các bên liên quan** của module **BUSINESS_ANALYSIS**. Mục tiêu là tìm đúng vai trò để khảo sát nhu cầu, mô hình hóa BPMN, làm rõ quy tắc DMN và phân tích Fit–Gap. Danh sách cũng phục vụ đặc tả, nghiệm thu, đối soát SQL, lựa chọn nhà cung cấp, phối hợp giữa các hệ thống và đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt người dùng, khách hàng, người trả tiền, người thụ hưởng, vận hành và người ra quyết định.
- Nhận diện các bên bằng hành trình, đối tượng nghiệp vụ, dữ liệu và điểm bàn giao.
- Ghi vai trò, đóng góp, phạm vi ảnh hưởng và nguồn xác minh vào danh sách ban đầu.
- Phát hiện nhóm bị bỏ sót dù chưa có tên trong sơ đồ dự án.
- Nêu rõ những thẩm quyền chưa được xác nhận thay vì tự suy từ chức danh.

## 2. Phân biệt các vai trò trước khi ghi tên người

Một cá nhân có thể giữ nhiều vai trò; một vai trò có thể do nhiều người thực hiện. BA cần biết người đó tham gia với trách nhiệm nào để đặt câu hỏi và hiểu đúng phạm vi câu trả lời.

| Vai trò | Câu hỏi nhận diện | Ví dụ và giới hạn |
|---|---|---|
| Người dùng trực tiếp | Ai thao tác với sản phẩm, hệ thống hoặc quy trình? | Người lập phiếu, người kiểm tra và người duyệt đều có thể là người dùng nhưng cần chức năng khác nhau. |
| Khách hàng | Ai nhận hoặc lựa chọn sản phẩm, dịch vụ trong quan hệ đang phân tích? | Khách của cửa hàng, đơn vị sử dụng dịch vụ nội bộ; cần nói rõ bối cảnh. |
| Người mua hoặc trả tiền | Ai lựa chọn thương mại, ký mua hoặc tài trợ? | Công ty mua CRM, trong khi nhân viên bán hàng là người dùng. Quyền mua cần xác minh riêng. |
| Người thụ hưởng hoặc chịu tác động | Ai được lợi hoặc bị ảnh hưởng dù không trực tiếp thao tác? | Nhóm đối soát nhận dữ liệu tốt hơn; đơn vị khác phải thực hiện thêm bước kiểm tra. |
| Đơn vị vận hành | Ai giữ dịch vụ hoạt động, theo dõi và xử lý bất thường? | Vận hành nghiệp vụ, hỗ trợ, dữ liệu, chủ hệ thống hoặc đối tác theo phân công. |
| Người có kiến thức nghiệp vụ | Ai giải thích được công việc và ngoại lệ? | Người làm lâu năm, người kiểm soát hồ sơ, chủ quy trình. Kiến thức chưa tự tạo quyền ban hành quy tắc. |
| Bên ra quyết định | Ai được chọn hoặc chấp thuận nội dung cụ thể? | Chủ quy trình xác nhận quy tắc, người được giao ưu tiên phạm vi, người có quyền nghiệm thu. |

Trong một dịch vụ nội bộ, từ “khách hàng” có thể được tổ chức dùng theo nghĩa riêng. BA nên ghi rõ vai trò thực tế, chẳng hạn “đơn vị yêu cầu dịch vụ” và “người trực tiếp gửi phiếu”, tránh tranh luận thuật ngữ mà bỏ quên nhu cầu.

### 2.1. Những cặp vai trò dễ bị gộp

**Người dùng và người mua:** người dùng biết thao tác cần thực hiện; người mua biết các điều kiện lựa chọn và cam kết thương mại. Cần cả hai góc nhìn khi đánh giá phương án CRM.

**Chuyên gia và người quyết định:** chuyên gia có thể cung cấp câu trả lời chính xác về cách đang làm, nhưng chưa chắc được quyền thay chính sách. BA cần biết ý kiến là thông tin, khuyến nghị hay quyết định có hiệu lực.

**Người duyệt giao dịch và người duyệt yêu cầu:** giám đốc duyệt phiếu theo ngưỡng số tiền chưa đủ để suy ra họ là người duy nhất phê duyệt tài liệu dự án. Phải xác minh thẩm quyền của từng loại quyết định.

**Người sử dụng và vận hành:** người duyệt dùng hàng chờ; vận hành theo dõi lỗi, dữ liệu và khôi phục. Một màn hình sử dụng được chưa bảo đảm quy trình có người xử lý khi dữ liệu thiếu.

## 3. Bắt đầu từ phạm vi đang phân tích

Không thể tìm đầy đủ các bên nếu chưa biết thay đổi liên quan đến việc gì. Cần có mô tả sơ bộ về:

- Vấn đề hoặc kết quả mong muốn.
- Sản phẩm, dịch vụ, đơn vị hoặc nhóm người trong phạm vi.
- Điểm bắt đầu và kết thúc của công việc được xem xét.
- Hệ thống, dữ liệu, đối tác hoặc kênh có liên quan.
- Những phần còn chưa rõ có thể làm phạm vi mở rộng.

Ví dụ: “Khảo sát khâu tiếp nhận phiếu chi đến khi trả lại hoặc chọn cấp duyệt, kèm dữ liệu đo chờ và sai cấp.” Mô tả này chỉ ra nhóm tiếp nhận, kiểm tra, người duyệt, chủ quy trình, kỹ thuật và dữ liệu cần được xem xét. Chưa có căn cứ để mặc định toàn bộ quy trình thanh toán cũng thay đổi.

Danh sách ban đầu là một giả thuyết làm việc cần cập nhật khi khảo sát. Không cần chờ biết đủ mọi chi tiết mới bắt đầu nhận diện người, nhưng phải giữ hiển thị các vai trò chưa xác minh.

## 4. Tìm các bên theo năm đường đi

### 4.1. Đi theo hành trình của người nhận dịch vụ

Hỏi từ lúc nhu cầu xuất hiện đến khi người nhận biết kết quả:

```text
Ai nhận biết nhu cầu?
       ↓
Ai tìm hiểu và gửi yêu cầu?
       ↓
Ai nhận, kiểm tra và xử lý?
       ↓
Ai quyết định và thông báo kết quả?
       ↓
Ai cần hỗ trợ, khiếu nại hoặc xử lý ngoại lệ?
```

Mỗi bước có thể khác nhau theo kênh hoặc nhóm người. Nếu người gửi phải nhờ đồng nghiệp nhập hộ, cần hiểu cả người có nhu cầu lẫn người thao tác. Nếu yêu cầu đi qua hỗ trợ, nhóm hỗ trợ là nguồn thông tin về những điều người dùng không tự giải quyết được.

### 4.2. Đi theo một đối tượng nghiệp vụ

Chọn phiếu chi, đơn hàng, yêu cầu hoàn hoặc vận đơn và lần theo:

- Ai tạo, cập nhật, xem hoặc xác nhận?
- Ai nhận đầu vào và tạo đầu ra tiếp theo?
- Ai nhận lợi ích và ai chịu công việc khi sai?
- Ai đối soát, sửa và xác nhận sau sửa?

Cách này giúp phát hiện người không trực tiếp làm việc trên giao diện chính, chẳng hạn người đối soát hoàn tiền hoặc nhân viên khôi phục sự kiện giao hàng.

### 4.3. Đi theo quy tắc và quyết định

Với mỗi quy tắc quan trọng, hỏi ai cung cấp, ai kiểm tra và ai đủ quyền xác nhận. Nếu quy tắc gây tranh luận, ai có quyền phân xử hoặc thay đổi?

Cần tìm người quyết định theo nội dung: nghiệp vụ, kỹ thuật, phạm vi, ưu tiên, dữ liệu, nghiệm thu. Không dùng một ô chung “ban quản lý” nếu người thực hiện cần biết phải hỏi ai.

### 4.4. Đi theo dữ liệu và hệ thống

Hỏi ai sở hữu nghĩa dữ liệu, ai tạo, ai nhận, ai giữ hệ thống hoạt động và ai xử lý sai lệch. Tên hệ thống chưa phải tên một bên có thể trả lời hoặc quyết định. Cần đầu mối người hoặc nhóm chịu trách nhiệm cụ thể.

Với API giao hàng có sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc, cần đầu mối bên phát, bên nhận, chủ nghiệp vụ trạng thái và người đối soát. Đối chiếu theo mã vận đơn và mã sự kiện giúp nối đúng đối tượng với dữ liệu; nguồn kỳ vọng và điều kiện chờ cần được xác nhận để kết luận thiếu.

### 4.5. Đi theo thay đổi và cách sử dụng sau triển khai

Ai sẽ làm khác hiện nay? Ai phải học thêm, nhập thêm dữ liệu, thay kiểm soát hoặc tiếp nhận công việc mới? Ai đo kết quả và ai quyết định cải tiến tiếp?

Một thay đổi làm giảm việc cho bộ phận này có thể chuyển việc sang bộ phận khác. Những người chịu tác động đó cần được nhận diện dù họ chưa có yêu cầu nào trong danh sách ban đầu.

## 5. Dùng nhiều nguồn để kiểm tra danh sách

| Nguồn | Đóng góp | Điều cần kiểm tra thêm |
|---|---|---|
| Người giao việc hoặc người tài trợ | Mục tiêu, đầu mối và giới hạn ban đầu. | Có nhóm sử dụng hoặc vận hành nào chưa được đại diện không? |
| Sơ đồ tổ chức và phân công | Đơn vị, tuyến quản lý và chức trách chính thức. | Công việc thực tế, người kiêm nhiệm và quyền theo từng quyết định. |
| Quy trình và hướng dẫn | Vai trò dự kiến, điểm bàn giao, kiểm soát. | Phiên bản, phạm vi và mức tuân theo thực tế. |
| Quan sát giao dịch | Người thực hiện và ngoại lệ thật. | Mẫu có đại diện các nhóm liên quan không? |
| Nhật ký, báo cáo, yêu cầu hỗ trợ | Bên tạo dữ liệu, nhận lỗi hoặc xử lý lại. | Dữ liệu có nghĩa và đủ để suy ra trách nhiệm không? |
| Phỏng vấn người đã xác định | Đầu mối mới và quan hệ phối hợp. | Vai trò mới đã được xác minh hay mới là lời giới thiệu? |

Một câu hỏi kết thúc phỏng vấn hữu ích là: “Còn ai cần được hỏi để hiểu đầu vào, đầu ra hoặc trường hợp công việc không đi đúng luồng?” Câu trả lời tạo đầu mối tiếp theo, chưa tự chứng minh người được giới thiệu có quyền quyết định.

BA nên ghi nguồn nhận diện và nội dung cần xác minh. Nếu hai người chỉ đến hai chủ sở hữu khác nhau, đó là câu hỏi cần làm rõ, không phải lý do chọn một tên cho nhanh.

## 6. Tạo danh sách ban đầu có thể dùng để khảo sát

Danh sách nên ghi vai trò trước, sau đó gắn tên người hoặc đầu mối đã xác minh. Các trường tối thiểu:

| Trường | Mục đích |
|---|---|
| Mã và vai trò | Tham chiếu ổn định dù người đảm nhiệm thay đổi. |
| Đơn vị hoặc tổ chức | Biết bối cảnh, ranh giới nội bộ và bên ngoài. |
| Quan hệ với thay đổi | Dùng, mua, vận hành, cung cấp thông tin, chịu ảnh hưởng hay quyết định? |
| Phạm vi đóng góp | Nội dung cụ thể cần khảo sát hoặc xác nhận. |
| Quyền quyết định | Quyền đã xác minh và phần chưa rõ. |
| Đầu vào/đầu ra | Điểm phối hợp với các bên khác. |
| Nguồn và tình trạng xác minh | Biết vì sao đưa vào và mức chắc chắn. |
| Bước tham gia tiếp theo | Phỏng vấn, quan sát, rà soát, dùng thử hoặc quyết định. |

Thông tin cần phục vụ công việc. Một danh sách đầy đủ không đòi hỏi thu mọi thông tin cá nhân; vai trò, đầu mối liên hệ công việc và phạm vi đóng góp thường hữu ích hơn mô tả riêng tư không liên quan.

### 6.1. Nhận diện nhóm và chọn người đại diện là hai bước

“Người lập phiếu” là một nhóm cần tham gia. Chọn một người đại diện phải xem họ có phản ánh đủ những khác biệt liên quan không: đơn vị, loại công việc, kênh, tần suất, mức quen dùng hoặc cách xử lý ngoại lệ.

Không cần mời mọi người vào mọi phiên. Có thể chọn mẫu có lý do và ghi giới hạn. Một người nhiều kinh nghiệm có thể giải thích tốt ngoại lệ, trong khi người mới dùng giúp phát hiện hướng dẫn khó hiểu. Người quản lý không luôn thay thế được cả hai góc nhìn.

### 6.2. Đừng loại nhóm ít ảnh hưởng khỏi danh sách

Khả năng tác động đến quyết định là một yếu tố tổ chức tham gia, chưa phải lý do duy nhất để đưa một nhóm vào hoặc loại ra. Người dùng ít quyền vẫn có thể chịu nhiều thay đổi và cung cấp thông tin thiết yếu về tính sử dụng được.

Nhận diện ai cần có là bước đầu. Phân tích mức ảnh hưởng, nhu cầu thông tin và cách gắn kết sâu hơn có thể thực hiện ở các bước sau; không nên để một đánh giá quyền lực sơ bộ làm mất nhóm chịu tác động.

## 7. Tình huống: tìm các bên trong cải tiến phiếu chi

### 7.1. Dữ kiện bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Dữ kiện này giúp nhận diện vai trò, chưa cung cấp tên người, chủ sở hữu chính sách hoặc tiêu chí chứng từ chi tiết. BA phải khảo sát những phần đó thay vì tự gán quyền cho người đang có mặt.

### 7.2. Danh sách khởi đầu minh họa

| Vai trò cần xem xét | Câu hỏi họ có thể đóng góp | Điểm cần xác minh |
|---|---|---|
| Người lập phiếu | Nhập tiền, gửi chứng từ, nhận thông báo và bổ sung ra sao? | Nhóm nào, kênh nào, ai có thể đại diện? |
| Người kiểm tra chứng từ | Tiêu chí đủ và cách ghi nhận kiểm tra là gì? | Có quyền xác nhận kết quả hay chỉ hỗ trợ kiểm tra? |
| Trưởng bộ phận | Hàng chờ dưới 20 triệu và công việc duyệt cần thông tin gì? | Ai đại diện, quyền và cách xử lý khi vắng mặt? |
| Giám đốc hoặc đại diện đủ quyền | Hàng chờ từ 20 triệu và điểm quyết định liên quan? | Phạm vi đại diện; không tự suy quyền ủy quyền. |
| Chủ quy trình hoặc chủ chính sách | Ai xác nhận thứ tự kiểm tra, ngưỡng và cách xử lý bất đồng? | Căn cứ phân công và quyền thay đổi. |
| Người phụ trách hệ thống | Kiểm tra đầu vào, định tuyến và trạng thái được thực hiện thế nào? | Phần tự động, phần thủ công và trách nhiệm kỹ thuật. |
| Dữ liệu và đối soát | Có thể liên kết phiếu, lượt và cấp thực tế không? | Nguồn, nghĩa dữ liệu và độ đầy đủ. |
| Vận hành và hỗ trợ | Khi phiếu mất trạng thái hoặc bị gửi lại, ai xử lý? | Cơ chế nhận vấn đề, sửa và xác nhận sau sửa. |
| Kiểm thử và người nghiệm thu | Bằng chứng nào xác nhận quy tắc đã được đáp ứng? | Phân biệt người tạo bằng chứng với người được quyền chấp nhận. |
| Người sở hữu kết quả thay đổi | Ai xác nhận mục tiêu và quyết định sau đánh giá? | Phạm vi chỉ số, mức mục tiêu và quyền ưu tiên cải tiến. |

Một người có thể kiêm nhiều dòng. Cần ghi sự kiêm nhiệm thay vì xóa trách nhiệm để bảng trông đơn giản. Bảng là danh sách cần xác minh, chưa phải sơ đồ phân quyền đã có hiệu lực.

### 7.3. Hai câu hỏi đo làm xuất hiện thêm bên liên quan

Có thể đề xuất:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Định nghĩa này đòi hỏi chủ nghiệp vụ xác nhận nghĩa đo, kỹ thuật xác nhận sự kiện, dữ liệu kiểm tra cách tính và vận hành giải thích tình huống đang mở. Cần thống nhất giờ liên tục hay giờ làm việc, gửi lại, phần còn chờ và dữ liệu thiếu. Phiếu chưa đủ điều kiện vẫn bị định tuyến được ghi riêng như vi phạm tiếp nhận.

Nếu ban đầu chỉ mời người gửi và hai cấp duyệt, nhóm có thể chưa biết cần thu dữ liệu nào hoặc ai chịu trách nhiệm đo sau thay đổi.

## 8. Tìm nhóm bị bỏ sót bằng tình huống ngoại lệ

Luồng thuận chỉ cho thấy ai tham gia khi mọi thứ sẵn sàng. Hãy hỏi thêm:

- Số tiền bằng 0, âm hoặc có phần lẻ thì ai phản hồi và ai sửa?
- Chứng từ thiếu thì ai thông báo, ai bổ sung và ai kiểm tra lại?
- Phiếu được gửi nhầm cấp thì ai chuyển lại và dữ liệu lưu thế nào?
- Người duyệt không có mặt thì ai có trách nhiệm quyết định cách xử lý theo cơ chế được phép?
- Báo cáo thiếu bản ghi thì ai cung cấp nguồn đối chiếu và xác nhận kết quả sửa?

Câu hỏi ủy quyền nhằm tìm hiểu chính sách có hay không trong phạm vi. Nó không cho phép BA tự thêm người thay thế hoặc sửa cấp duyệt.

Có thể dùng đối tượng khác để kiểm tra danh sách. Với hoàn tiền, cần người xử lý và đối soát để phân biệt bản gửi lại với giao dịch mới. Với API giao hàng, cần chủ hệ thống ở hai bên và vận hành khôi phục. Những vai trò này có thể không xuất hiện trong màn hình sử dụng chính.

## 9. Bài thực hành: từ danh sách mời họp đến danh sách vai trò

### 9.1. Đề bài

Bạn phân tích cải tiến phiếu chi theo quy tắc mục 7. Thông tin giả lập ban đầu:

- Người tài trợ mời BA, một trưởng bộ phận và đại diện kỹ thuật tham gia buổi đầu.
- Mai thường lập phiếu trên ứng dụng và hỏi trạng thái qua hỗ trợ khi cần.
- Hùng nhận chứng từ bổ sung và cập nhật kết quả kiểm tra; chưa rõ ai được quyền xác nhận danh mục đủ chứng từ.
- Một nhóm dữ liệu tạo báo cáo hàng tháng từ nhật ký; chưa được mời vào nhóm làm việc.
- Khi phiếu không hiển thị đúng trạng thái, hỗ trợ chuyển vấn đề cho nhóm vận hành hệ thống.
- Quy tắc còn có cấp giám đốc từ 20 triệu đồng, nhưng chưa có đầu mối đại diện được xác minh.
- Chưa xác định người có quyền nghiệm thu và người sở hữu mục tiêu đo chờ/sai cấp.

Bốn phiếu để dùng trong trao đổi:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| B01 | 0 | Đủ |
| B02 | 25.000.000 | Thiếu |
| B03 | 19.999.999 | Đủ |
| B04 | 20.000.000 | Đủ |

Thực hiện trước khi xem tự đối chiếu:

1. Nhận diện tối thiểu tám vai trò cần xem xét, không giới hạn ở người đã được mời.
2. Với mỗi vai trò, ghi một câu hỏi cụ thể và tình trạng đã/chưa xác minh.
3. Phân biệt điều có thể hỏi Mai, Hùng, kỹ thuật và người có quyền xác nhận chính sách.
4. Chọn người đại diện hoặc nguồn để khảo sát bốn phiếu, xác định kết quả mong đợi.
5. Nêu ba quyền quyết định chưa thể suy ra từ dữ kiện và việc tiếp theo để xác minh.

### 9.2. Tự đối chiếu

Danh sách cần xem xét người gửi, người kiểm tra chứng từ, hai cấp duyệt, chủ quy trình/chính sách, kỹ thuật, dữ liệu, hỗ trợ, vận hành, người nghiệm thu và người sở hữu kết quả. Các vai trò có thể kiêm nhiệm, nhưng dữ kiện chưa cho phép tự gán tất cả cho người tài trợ hoặc trưởng bộ phận đã được mời.

| Vai trò | Câu hỏi phù hợp | Tình trạng ban đầu |
|---|---|---|
| Người gửi | Khi bị trả lại, biết cần bổ sung gì và gắn với phiếu ra sao? | Có Mai là đầu mối; cần kiểm tra khả năng đại diện các nhóm. |
| Người kiểm tra | Cách xem, cập nhật và kiểm tra lại chứng từ? | Có Hùng; quyền xác nhận danh mục chưa rõ. |
| Trưởng bộ phận | Xử lý hàng chờ dưới mốc và trường hợp sai cấp thế nào? | Có người tham gia; cần xác nhận phạm vi đại diện. |
| Giám đốc/đại diện | Thông tin, trách nhiệm tại hàng chờ từ mốc? | Chưa xác minh đầu mối đủ quyền. |
| Chủ quy trình/chính sách | Ai xác nhận quy tắc và phân xử cách hiểu? | Chưa xác minh. |
| Kỹ thuật | Các bước kiểm tra và sự kiện được thực hiện, ghi nhận ở đâu? | Có đầu mối ban đầu; cần làm rõ phạm vi hệ thống. |
| Dữ liệu | Nhật ký có đủ trường để tính chờ và sai cấp không? | Biết có nhóm; cần chỉ định người tham gia. |
| Hỗ trợ và vận hành | Ai nhận, chuyển, khôi phục và xác nhận vấn đề trạng thái? | Đã biết có luồng; cần xác minh đầu mối và trách nhiệm. |
| Người nghiệm thu | Ai chấp nhận kết quả, theo phạm vi và bằng chứng nào? | Chưa xác minh. |
| Chủ kết quả | Ai xác nhận định nghĩa, mục tiêu và hành động sau đo? | Chưa xác minh. |

Mai mô tả trải nghiệm và thao tác gửi; Hùng giải thích công việc kiểm tra thực tế; kỹ thuật giải thích cơ chế và khả năng ghi sự kiện. Người có quyền chính sách xác nhận những nội dung vượt phạm vi phát biểu thực tế của các vai trò đó. Có kiến thức hoặc có mặt trong buổi đầu chưa tự tạo thẩm quyền.

| Phiếu | Kết quả mong đợi | Vai trò hữu ích khi khảo sát |
|---|---|---|
| B01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. | Người gửi và kỹ thuật về phản hồi, kiểm tra và sửa đầu vào. |
| B02 | Trả lại bổ sung; chưa chọn cấp duyệt. | Người gửi, kiểm tra chứng từ, chủ quy trình và kỹ thuật. |
| B03 | Chuyển trưởng bộ phận. | Người gửi, trưởng bộ phận, kỹ thuật và kiểm thử. |
| B04 | Chuyển giám đốc. | Đại diện đủ quyền của cấp giám đốc, chủ quy trình, kỹ thuật và kiểm thử. |

Ba quyền chưa rõ có thể là quyền xác nhận danh mục chứng từ, quyền nghiệm thu và quyền xác nhận mục tiêu chỉ số. Việc tiếp theo là xác minh cơ chế phân công với đầu mối có trách nhiệm, ghi người hoặc vai trò cụ thể cùng phạm vi quyền, rồi mời tham gia đúng nội dung. Cũng cần xác minh quyền thay đổi ngưỡng nếu có đề nghị, thay vì suy từ cấp duyệt giao dịch.

Bảng phiếu cung cấp đầu vào để trao đổi, chưa có cấp thực tế hoặc dấu thời gian nên chưa tính được sai cấp hay chờ hiện trạng.

## 10. Kiểm tra danh sách trong các tình huống khác

**Hoàn tiền:** đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Cần người yêu cầu, người xác nhận hoàn hợp lệ, chủ quy tắc, nhóm xử lý hệ thống và đối soát. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Không suy người nhận thông điệp cũng là người có quyền chấp thuận mọi lần hoàn.

**CRM:** Fit–Gap so sánh hai phương án cần người dùng ở các công việc liên quan, chủ quy trình, chủ dữ liệu và kỹ thuật/tích hợp. Người mua hoặc người ưu tiên đầu tư đóng góp góc nhìn quyết định khác với người dùng hằng ngày.

**Nhà cung cấp:** ba hồ sơ của bài lựa chọn độc lập với Fit–Gap. Cần người kiểm tra bằng chứng điều kiện, người có quyền xác nhận đủ điều kiện và nhóm chấm điểm. Loại bên chưa chứng minh đủ điều kiện trước chấm điểm; người có ý kiến về điểm không tự được bỏ cổng điều kiện.

**API giao hàng:** cần đầu mối phát, nhận, nghiệp vụ trạng thái, đối soát và khôi phục. Mã vận đơn và mã sự kiện giúp đối chiếu sự kiện sai thứ tự, trùng hoặc thất lạc; việc kết luận cần nguồn kỳ vọng và điều kiện chờ rõ. Đầu mối điều phối chung chưa thay thế trách nhiệm của từng hệ thống.

## 11. Khi nào danh sách cần cập nhật?

Cần xem lại khi có kênh, hệ thống, đối tác hoặc nhóm người dùng mới; khi phát hiện công việc thủ công ngoài sơ đồ; khi xuất hiện ngoại lệ chưa có chủ sở hữu; khi người đang tham gia không đủ quyền trả lời; hoặc khi thay đổi phạm vi và cách đo làm xuất hiện trách nhiệm mới.

Giữ lịch sử thay đổi vai trò quan trọng và người thay thế để các quyết định không mất nguồn khi nhân sự đổi. Những vai trò chưa xác minh cần có đầu mối và bước tiếp theo, không chỉ để trống tên vô thời hạn.

Trong hồ sơ năng lực BA, có thể lưu một danh sách vai trò ban đầu, cách phát hiện nhóm bị bỏ sót và tác động đến yêu cầu hoặc kế hoạch. Sản phẩm hữu ích cho thấy bạn đã tìm đúng người để hiểu và kiểm chứng công việc, thay vì chỉ tập hợp được nhiều tên vào một bảng.