# Quản lý quan hệ phụ thuộc, xung đột và yêu cầu dùng chung

## 1. Một yêu cầu đúng riêng lẻ chưa chắc tạo thành một tập nhất quán

Một nhóm mô tả yêu cầu chọn cấp duyệt theo số tiền. Nhóm khác mô tả trả lại phiếu thiếu chứng từ. Nếu thiết kế chọn cấp ngay khi nhập số tiền rồi mới kiểm tra chứng từ, mỗi nhóm có thể nghĩ phần việc của mình đã có, nhưng luồng tổng thể vẫn sai thứ tự.

Ở một ví dụ khác, cùng quy tắc duyệt được chép vào tài liệu web và tài liệu nhập tệp. Một nơi ghi “từ 20 triệu”, nơi kia ghi “trên 20 triệu”. Khi chạy hai kênh, phiếu đúng 20 triệu có thể được xử lý khác nhau. Vấn đề không chỉ nằm trong một dòng yêu cầu; nó nằm ở quan hệ và cách quản lý nhiều bản nội dung.

BA cần nhìn tập yêu cầu như một hệ thống liên quan. Phụ thuộc cho biết điều kiện nào cần có để một yêu cầu được thực hiện đúng. Xung đột cho biết các điều kiện không thể cùng thỏa trong cùng phạm vi. Yêu cầu dùng chung giúp nhiều nơi dựa trên một nội dung có thẩm quyền mà không làm mất sự khác nhau về cách thực hiện và mức bằng chứng.

Sau bài học, người học có thể:

- Phân biệt phụ thuộc, xung đột, tinh chỉnh, dùng chung và công việc dùng chung nguồn lực.
- Viết quan hệ có chiều, phạm vi, phiên bản, lý do và điều kiện kiểm chứng.
- Phát hiện một vòng chờ hoặc mâu thuẫn trước khi thực hiện sâu.
- Xử lý xung đột theo nguồn quy tắc và thẩm quyền, thay vì tự lấy trung bình hoặc chọn ý kiến mới nhất.
- Tổ chức yêu cầu chung cùng phần riêng, quản lý hiệu lực và bằng chứng của từng nơi sử dụng.
- Đánh giá tác động và kiểm tra lại khi một nội dung dùng chung thay đổi.

**Phạm vi ví dụ:** quy trình duyệt phiếu chi phí. Bài giả định thêm một kênh nhập tệp để minh họa dùng chung với kênh web; đây là phạm vi mở rộng học tập, không phải chức năng đã có hoặc đã được cho phép triển khai thật. Các vai trò, mã, quan hệ, quyết định mô phỏng và nhật ký bổ sung đều là giả định. Các ca hoàn tiền, hai CRM, ba nhà cung cấp và API giao hàng không được ghép vào tập yêu cầu này.

## 2. Phân biệt các quan hệ trước khi vẽ mũi tên

| Quan hệ hoặc tình huống | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Phụ thuộc | Thiếu điều kiện nào thì không thể đáp ứng yêu cầu đúng theo phạm vi? | Chọn cấp chỉ được phép khi số tiền hợp lệ và đủ chứng từ |
| Hỗ trợ | Nội dung này giúp nội dung kia nhưng chưa chắc là điều kiện bắt buộc? | Thông báo có thể hỗ trợ nhận việc, trong khi vẫn có màn hình tra cứu được chấp nhận |
| Tinh chỉnh | Nội dung nào làm rõ chi tiết của một nội dung rộng hơn? | Các ca dưới, đúng và trên 20 triệu làm rõ bảng ngưỡng |
| Xung đột | Hai điều kiện có thể cùng đúng cho cùng đối tượng, thời điểm và phạm vi không? | Một bên yêu cầu chưa chọn cấp khi thiếu chứng từ, bên khác yêu cầu chọn cấp trước bước đó |
| Dùng chung | Nhiều nơi có cùng một nội dung nghiệp vụ cần được quản lý nhất quán? | Web và nhập tệp cùng áp dụng quy tắc số nguyên dương |
| Trùng bản ghi | Có nhiều bản ghi nói cùng một nội dung mà không có lý do tách? | Một quy tắc bị sao chép sang hai tài liệu và sửa độc lập |
| Tranh chấp nguồn lực | Các việc có thể làm đúng nhưng không đủ người hoặc khả năng làm đồng thời? | Một chuyên gia xây cả hai kênh |

Không gọi mọi quan hệ là phụ thuộc. Nếu một thông báo chỉ là một cách hỗ trợ được chọn, có thể thay bằng cách khác; không tự biến nó thành điều kiện bắt buộc của nghiệp vụ. Nếu hai hạng mục chỉ dùng chung người, quan hệ đó thuộc kế hoạch thực hiện, không chứng minh chính sách của hạng mục này bắt buộc xảy ra trước hạng mục kia.

Không gọi hai yêu cầu khác phạm vi là xung đột chỉ vì chúng dùng từ khác nhau. Nhân viên chỉ xem phần việc được giao và người quản lý xem phạm vi rộng hơn có thể cùng đúng khi vai trò/quyền đã được xác nhận. Cần so đối tượng, vai trò, điều kiện, kênh và thời điểm trước kết luận.

Cũng không coi mọi khác biệt là tinh chỉnh. Nếu quy tắc chung nói “không chọn cấp trước chứng từ”, một nội dung riêng cho phép “chọn trước rồi xóa” đang trái quy tắc chứ không chỉ bổ sung chi tiết.

## 3. Điều kiện nghiệp vụ chung của ca duyệt

Giữ đúng các dữ kiện:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm hoặc có phần thập phân không hợp lệ; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Giao, bắt đầu xử lý và hoàn tất là các sự kiện khác nhau.

Bài dùng các mã yêu cầu chung giả lập:

| Mã | Nội dung chung cần giữ | Phạm vi minh họa |
|---|---|---|
| C01 v1 | Kiểm tra số tiền nguyên dương trước khi đi tiếp tới phân cấp | Mọi phiếu thuộc các kênh đang được đưa vào phạm vi duyệt |
| C02 v1 | Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại trước chọn/tạo cấp | Cùng phiếu ở lần tiếp nhận được đánh giá |
| C03 v1 | Phiếu đủ điều kiện được chọn đúng cấp dưới/từ 20 triệu | Cần danh mục cấp và người nhận được xác nhận |
| C04 v1 | Giữ dữ liệu và định nghĩa chờ, sai cấp nhất quán | Các nguồn và báo cáo thuộc phạm vi cần đo |

Mã v1 chỉ là quy ước của bài, không phải số hiệu chính sách thật. Trong công việc thực, chủ quy tắc và người có quyền xác nhận phải được chỉ định. Người quản lý công cụ hoặc viết bản ghi không tự có quyền thay nội dung nghiệp vụ.

Tại kênh web, có thể hiển thị phản hồi ngay trên phiếu. Với nhập tệp giả lập, nhóm phải làm rõ cách phản hồi và xử lý từng dòng hoặc cả tệp; bài chưa chốt chính sách toàn bộ tệp thành công/thất bại. Dù cách phản hồi được chọn khác nhau, phiếu chưa đủ điều kiện vẫn không được đi vào chọn cấp. Không tự quyết chính sách tệp chỉ để lấp một ô ma trận.

## 4. Mô tả phụ thuộc bằng điều kiện, không chỉ bằng tên hạng mục

Một quan hệ phụ thuộc hữu ích gồm:

- Yêu cầu nguồn đang cần điều kiện.
- Yêu cầu, dữ liệu, năng lực hoặc quyết định cung cấp điều kiện đó.
- Kiểu phụ thuộc và thời điểm áp dụng: lúc xử lý phiếu, lúc xây, trước nghiệm thu hay trước dùng.
- Điều kiện đủ và bằng chứng để bên nhận biết đã có.
- Phạm vi, phiên bản, lý do và vai trò chịu trách nhiệm.
- Tác động khi không đạt hoặc thay đổi.

Ví dụ:

> DEP-01: C03 chỉ được chọn cấp cho một phiếu sau khi C01 xác nhận số tiền hợp lệ và C02 xác nhận đủ chứng từ. Nếu số tiền sai thì dừng trước chọn cấp; nếu thiếu chứng từ thì trả lại trước chọn/tạo cấp. Bằng chứng cần đọc đầu vào, kết quả và trình tự sự kiện của cùng phiếu/lần xử lý.

DEP-01 là phụ thuộc nghiệp vụ kiểu **cần đồng thời các điều kiện**, không có nghĩa C03 có thể chọn một trong C01 hoặc C02 để tiếp tục. Ghi rõ điều kiện “và” hoặc “hoặc” nếu có; đừng để người thực hiện suy từ các mũi tên.

Một bản ghi khác:

> DEP-02: Yêu cầu báo cáo chờ phụ thuộc nguồn ghi được giao lần đầu, bắt đầu xử lý thực tế, trạng thái chưa bắt đầu và trường hợp đã bắt đầu nhưng thiếu mốc. Có dữ liệu hoàn tất không thay được điều kiện này. Dữ liệu mẫu có thể dùng thử phép tính, nhưng trước công bố số vận hành phải đối chiếu nguồn thật trong phạm vi được xác nhận.

DEP-02 nêu điều kiện cho kết quả, không khóa một cách cài đặt cụ thể. Đội có thể khảo sát cách ghi phù hợp, nhưng phải giữ nghĩa sự kiện. Thêm một cột tên “bắt đầu” chưa chứng minh sự kiện đúng đã được ghi.

Một phụ thuộc bên ngoài như danh mục người nhận cần nêu bản dữ liệu, mã, trạng thái, quyền và người quản lý. “Chờ nhóm danh mục” quá mơ hồ; không biết cần giao gì hoặc xử lý thế nào nếu tới muộn.

## 5. Phân biệt thứ tự nghiệp vụ, phát triển và điều kiện phát hành

| Loại | Ví dụ | Điều không được suy ra |
|---|---|---|
| Thứ tự nghiệp vụ | C01 → C02 → C03 với từng phiếu | Mọi task phát triển phải làm lần lượt theo đúng chuỗi đó |
| Phụ thuộc phát triển | Có quy tắc đủ rõ để xây bộ kiểm tra và bảng ngưỡng | Bản quy tắc được mô tả nghĩa là sản phẩm đã chạy đúng |
| Phụ thuộc dữ liệu/điểm ghép | Nguồn và báo cáo cùng dùng một hợp đồng sự kiện | Hai phần đúng riêng sẽ tự đúng khi ghép |
| Điều kiện phát hành | Các kiểm soát, quyền, dữ liệu và vận hành trong phạm vi được chấp nhận | Tới ngày dự kiến là tự được phép sử dụng |
| Phụ thuộc nguồn lực | Một chuyên gia không thể làm hai phần cùng lúc | Nội dung của hai yêu cầu đang mâu thuẫn nghiệp vụ |

Bảng ngưỡng có thể được chuẩn bị trong lúc kiểm tra số tiền đang được xây. Khi xử lý thật, không được chọn cấp trước điều kiện. Một giao diện nhập tệp có thể được thử bằng dữ liệu giả lập trước khi nguồn thật sẵn, nhưng không được ghi đã kiểm chứng toàn kênh.

Nếu C01–C03 cùng là điều kiện bắt buộc của luồng thật, không phát hành một nhánh chỉ có ngưỡng rồi làm số nguyên/chứng từ ở đợt sau cho cùng tập phiếu. Có thể thu hẹp phạm vi hoặc tiếp tục bản thử giới hạn theo quyết định được phép, nhưng phải giữ những điều kiện áp dụng cho phạm vi đó.

Ưu tiên cao không làm phụ thuộc biến mất. Có thể ưu tiên giải quyết điều kiện nền hoặc một câu hỏi đang chặn việc, thay vì chỉ kéo hạng mục cuối lên đầu bảng. Khi nguồn lực đổi, cập nhật kế hoạch thực hiện, không tự đổi nội dung quy tắc để cho vừa lịch.

## 6. Phát hiện vòng chờ và làm rõ mức hoàn thành

Một vòng chờ có thể được mô tả như sau:

> Phần báo cáo đòi nguồn sự kiện hoàn chỉnh mới bắt đầu. Bên nguồn lại đợi báo cáo hoàn chỉnh mới biết cần ghi gì.

Cần hỏi “hoàn chỉnh” nghĩa gì cho mỗi bên. Có thể phân rã thành:

1. Thống nhất một bản định nghĩa dữ liệu ban đầu đủ rõ: mã phiếu, loại sự kiện, mốc, nguồn và trạng thái.
2. Tạo dữ liệu mẫu để bên báo cáo xây phép tính và cách hiển thị.
3. Bên nguồn thực hiện ghi sự kiện theo cùng bản định nghĩa.
4. Ghép và đối chiếu đủ trạng thái, sửa chênh lệch, xác nhận phiên bản dùng thật.

Đây là cách thay một vòng chờ mơ hồ bằng các hiện vật có mức sẵn sàng khác nhau. Không cần chờ mọi thiết kế cuối để học, nhưng cũng không gọi dữ liệu mẫu là nguồn vận hành đã đạt.

Một vòng khác là người dùng cần bản thử để làm rõ cách sửa/bổ sung, trong khi đội muốn yêu cầu được khóa toàn bộ mới làm bản thử. Có thể thống nhất quy tắc cứng trước, thử giới hạn phần tương tác còn chưa rõ, rồi cập nhật yêu cầu. Bản thử không được phép tự thay quy tắc số tiền/chứng từ đã cho.

Nếu phụ thuộc thật sự không thể phân rã, cần xem các lựa chọn về phạm vi, cách thực hiện, nguồn lực hoặc quyết định. Không xóa một mũi tên khỏi sơ đồ chỉ để đồ thị hết vòng; cần có cơ chế thực tế giúp đầu vào xuất hiện.

## 7. Xác định xung đột trên cùng một tình huống

Có thể kiểm tra xung đột bằng câu hỏi: **có tồn tại cùng một đầu vào, vai trò, thời điểm và phạm vi mà hai yêu cầu buộc kết quả trái nhau không?** Nếu có, viết ra tình huống đó trước khi chọn bên.

Ví dụ giả lập:

| Nội dung thứ nhất | Nội dung thứ hai | Tình huống làm lộ vấn đề | Cách hiểu |
|---|---|---|---|
| C02: thiếu chứng từ chưa chọn cấp | Một đề nghị muốn tính và lưu cấp ngay khi nhận số tiền | Phiếu 20 triệu thiếu chứng từ | Xung đột thật nếu đề nghị lưu một cấp đã được chọn; không được coi là tinh chỉnh hợp lệ |
| C03: từ 20 triệu giám đốc | Bản sao kênh tệp ghi trên 20 triệu giám đốc, còn lại trưởng bộ phận | Đúng 20 triệu, đủ chứng từ | Mâu thuẫn ở giá trị ngưỡng, cần sửa bản sai theo nguồn có thẩm quyền |
| C01: số tiền phải nguyên dương | Một yêu cầu giao diện làm tròn phần thập phân để tiếp tục | 12.000.000,5 đồng | Cách đề nghị trái kiểm soát, không được bù bằng tiện lợi nhập |
| Nhân viên xem phần được giao | Người quản lý xem phạm vi rộng hơn đã được xác nhận | Hai tài khoản khác vai trò | Không tự là xung đột nếu quyền/phạm vi thật sự khác và đã được xác nhận |
| Một bên muốn gửi mọi thông báo, bên khác muốn ít gián đoạn | Nhu cầu của các vai trò khác nhau | Cùng cơ chế gửi tất cả cho mọi người | Có thể cần phân đoạn hoặc thiết kế khác; chưa đủ để chọn một tần suất chung |

Các đề nghị trái quy tắc ở bảng không thay dữ kiện bài. Chúng được đặt ra để người học phân loại và xử lý. Với nguồn quy tắc đã rõ, không lấy trung bình hai cách nói hoặc biểu quyết để cho phép hành vi sai.

Một khác biệt lời văn có thể chỉ là hai cách nói cùng nghĩa, nhưng cũng có thể thay kết quả ở biên. Dùng ví dụ cụ thể giúp phân biệt. “Từ” và “trên” 20 triệu không tương đương; không gọi sửa lỗi này là trình bày thuần túy nếu ảnh hưởng phân cấp.

Không tự gọi “xung đột” rồi để đó như một ghi chú chấp nhận được. Cần người xử lý, tác động, thẩm quyền, quyết định và bằng chứng đã kiểm tra lại phần liên quan.

## 8. Xử lý xung đột bằng căn cứ và quyết định có thẩm quyền

Một quy trình có thể gồm:

1. **Ghi hai nội dung:** đúng mã, phiên bản, nguồn và phạm vi, không kể lại theo trí nhớ.
2. **Nêu tình huống chung:** đầu vào, vai trò, thời điểm và kết quả mà mỗi bên đòi hỏi.
3. **Xác định loại khác biệt:** mâu thuẫn thật, phạm vi khác, lời văn mơ hồ, bản sao lỗi thời hay giải pháp được đề nghị.
4. **Xem căn cứ:** nhu cầu, quy tắc đã xác nhận, quyết định và thẩm quyền.
5. **Phân tích tác động:** những bên dùng, dữ liệu, luồng, thiết kế, ca thử và phần đang vận hành.
6. **Đưa lựa chọn tới đúng người:** giữ một nội dung, làm rõ phạm vi, đổi giải pháp hoặc đề nghị thay quy tắc theo quyền nếu được phép.
7. **Ghi quyết định:** nội dung được giữ/sửa, lý do, người xác nhận, phạm vi, hiệu lực và phần chuyển tiếp.
8. **Cập nhật và kiểm chứng:** sửa những hiện vật cần thiết, chạy lại ca làm lộ xung đột và phần liên quan.

Trong ca này, C01–C03 có nội dung đã được cung cấp. Đề nghị làm tròn hoặc chọn cấp trước chứng từ không được nhận như một đánh đổi. Có thể hiểu nhu cầu giảm thao tác rồi tìm cách khác, nhưng không sửa quy tắc chỉ để thuận cách cài đặt.

Với hai mong muốn thông báo khác nhau, chưa có một quy tắc tần suất bắt buộc trong đề. Có thể nghiên cứu theo vai trò, thử lựa chọn nhận hoặc tổng hợp, rồi quyết định. Không tự đặt một tần suất, một SLA hoặc quyền đọc thông báo cho mọi người khi chưa có dữ kiện.

Nếu chưa xác định được người có quyền, ghi điều đó là câu hỏi chặn quyết định tương ứng. BA điều phối và chuẩn bị bằng chứng, không tự trở thành chủ chính sách. Người quản trị công cụ có thể sửa bản ghi nhưng không tự được phép thay ngưỡng duyệt.

### Nhật ký xung đột mẫu

| Trường | Nội dung minh họa cho ngưỡng kênh tệp |
|---|---|
| Mã | CON-01 |
| Hai nguồn | C03 v1 và bản mô tả riêng của kênh tệp ghi “trên 20 triệu” |
| Phạm vi chung | Phiếu hợp lệ, đủ chứng từ, đúng 20.000.000 đồng |
| Kết quả mâu thuẫn | Giám đốc theo C03, trưởng bộ phận theo bản sao |
| Căn cứ | Quy tắc của tình huống là từ 20 triệu thuộc giám đốc |
| Hướng xử lý đề xuất | Sửa hoặc thay bản sao bằng tham chiếu đúng; xem cấu hình và ca của kênh tệp |
| Người xác nhận | Vai trò chủ quy trình/quy tắc theo phân công cần được chỉ định |
| Bằng chứng khép lại | Nội dung và phiên bản đã cập nhật, kênh tệp vượt ca đúng ngưỡng và các ca bị ảnh hưởng |

Đây là mẫu để người học điền quyết định, chưa phải một biên bản đã có người thật chấp thuận. Không đổi trạng thái xung đột sang “đã giải quyết” chỉ vì có hướng xử lý. Có thể ghi riêng đã có quyết định nội dung, đang cập nhật, đang kiểm tra và đã đủ bằng chứng khép lại.

Nếu một bản sao sai không còn được dùng trong sản phẩm nhưng vẫn xuất hiện ở tài liệu hướng dẫn, nó vẫn có thể làm người dùng hoặc người bảo trì hiểu sai. Cần xử lý cả hiện vật ảnh hưởng, không chỉ cấu hình đang chạy.

## 9. Yêu cầu dùng chung cần một nguồn rõ và nhiều liên kết áp dụng

Yêu cầu dùng chung là nội dung nghiệp vụ được nhiều nơi sử dụng trong cùng điều kiện được xác nhận. Nó có thể được lưu ở một nơi có thẩm quyền rồi được các nơi áp dụng tham chiếu đúng phiên bản.

Ví dụ cấu trúc:

- C01–C03: quy tắc chung về số tiền, chứng từ, ngưỡng.
- W01: kênh web áp dụng C01–C03 cho dữ liệu gửi qua biểu mẫu thuộc phạm vi.
- F01: kênh nhập tệp giả lập cũng phải áp dụng C01–C03 cho phiếu thuộc phạm vi đã được xác nhận.
- C04: định nghĩa dữ liệu và số đo chung.
- W02/F02: ánh xạ sự kiện và dữ liệu của từng kênh tới C04, khi cách ghi của kênh đã được làm rõ.

Cùng dùng quy tắc không bắt buộc cùng giao diện phản hồi. Web có thể hiển thị ở phiếu, còn nhập tệp cần một cách phản hồi được thiết kế phù hợp. Tuy nhiên, khác cách hiển thị không cho phép kênh tệp làm tròn hoặc chọn cấp sớm.

Yêu cầu dùng chung cũng khác thành phần phần mềm dùng chung. Hai kênh có thể dùng một bộ kiểm tra chung hoặc hai phần thực hiện riêng nhưng cùng phải đáp ứng quy tắc. Đây là lựa chọn thiết kế cần đội đánh giá. Dùng chung một thư viện không tự chứng minh mọi kênh truyền đúng dữ liệu hoặc không bỏ qua bước kiểm tra.

### Những thuộc tính của một nội dung dùng chung

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Nội dung và nguồn | Điều gì được giữ chung, ai có quyền xác nhận? |
| Phạm vi | Những đối tượng, vai trò, kênh và thời điểm nào áp dụng? |
| Phiên bản | Bản nào được chấp thuận, bản nào đang được đề nghị? |
| Nơi sử dụng | Kênh, quy trình, hệ thống, báo cáo hoặc đơn vị nào dựa vào nội dung? |
| Phần riêng được phép | Tham số, cách trình bày hoặc quy trình hỗ trợ nào có thể khác? |
| Hiệu lực | Bản mới áp dụng khi nào, ở đâu, xử lý phần đang đi thế nào? |
| Bằng chứng | Mỗi nơi đã kiểm tra gì, trên bản sản phẩm/môi trường nào, giới hạn ra sao? |
| Thay đổi | Ai cần được xem tác động, xác nhận và cập nhật khi nội dung đổi? |

Không chỉ tạo một tài liệu tên “chung” rồi để các bên sao chép về sửa tự do. Nếu cần bản xuất để làm việc, ghi mã, phiên bản và nguồn; có cách nhận biết bản không còn phù hợp. Tránh đường dẫn luôn trỏ “mới nhất” khi cần chứng minh một lần kiểm tra đã dùng chính nội dung nào.

## 10. Quản lý phần chung và phần riêng mà không cho phép ghi đè ngầm

Một nội dung có thể có các điểm cho phép khác nhau. Ví dụ cách trình bày thông tin trả lại trên web và trong kết quả nhập tệp có thể khác, nếu người dùng vẫn biết việc cần làm và kiểm soát giữ nguyên.

Nhưng không phải mọi khác biệt đều là biến thể hợp lệ. Bài không cho phép một đơn vị có ngưỡng riêng, hay một kênh bỏ chứng từ. Nếu xuất hiện đề nghị như vậy, đó là yêu cầu thay đổi cần căn cứ và thẩm quyền; nó không tự là một cấu hình được phép.

Một ma trận áp dụng giả lập:

| Nội dung | Web | Nhập tệp giả lập | Khác biệt cần làm rõ |
|---|---|---|---|
| C01: nguyên dương, không làm tròn | Áp dụng | Áp dụng cho phiếu trong phạm vi kênh mới | Cách biểu diễn số và phản hồi lỗi của tệp cần được xác nhận |
| C02: chứng từ trước chọn cấp | Áp dụng | Áp dụng | Cách cung cấp/liên kết chứng từ và trả kết quả tệp chưa được quy định đầy đủ |
| C03: dưới/từ 20 triệu | Áp dụng | Áp dụng | Cùng ngưỡng; không có dữ kiện cho ngưỡng riêng |
| C04: nghĩa sự kiện và số đo | Áp dụng | Áp dụng cho dữ liệu đưa vào số đo chung | Phải ánh xạ đúng giao đầu/bắt đầu, không dùng thời điểm nạp tệp tùy ý thay mốc nghiệp vụ |
| Giao diện trả kết quả | Theo luồng web được xác nhận | Chưa chốt cách phản hồi tệp | Đây là phần thiết kế riêng, chưa đủ để kết luận toàn kênh đã đáp ứng |

Nếu chưa có chính sách nhập từng dòng hay toàn bộ tệp, ghi câu hỏi mở. Có thể tiếp tục làm bộ quy tắc trên dữ liệu mẫu hoặc thiết kế phần độc lập nếu được phép, nhưng không coi toàn bộ luồng tệp sẵn sàng.

Tham số hóa có ích khi đã xác nhận điểm nào được thay. Không tạo một tham số cho phép bỏ kiểm tra bắt buộc rồi gọi đó là linh hoạt nghiệp vụ. Cấu hình có giá trị chỉ khi nó thực hiện một phạm vi được chấp thuận và được kiểm chứng.

Một yêu cầu chung có thể cần thêm yêu cầu con để diễn đạt kênh riêng. Quan hệ nên là “áp dụng/tinh chỉnh trong phạm vi” cùng điều kiện. Nếu yêu cầu con trái nội dung chung, phải hiện là xung đột hoặc một thay đổi được quyết định, không được giấu trong một câu “ngoại lệ mặc định”.

## 11. Sổ quan hệ mẫu cho cả tập yêu cầu

Bảng dưới tổ chức quan hệ, không phải lịch triển khai hoặc kết quả thử đã đạt:

| Mã | Từ | Quan hệ | Tới/điều kiện | Phạm vi và điểm kiểm tra |
|---|---|---|---|---|
| REL-01 | C03 | Phụ thuộc đồng thời | C01 hợp lệ và C02 đủ chứng từ | Cùng phiếu/lần xử lý; chưa đủ thì chưa chọn cấp |
| REL-02 | Báo cáo chờ thuộc C04 | Phụ thuộc dữ liệu | Giao đầu, bắt đầu thực tế, trạng thái chưa bắt đầu/thiếu mốc | Nguồn và báo cáo cần đối chiếu theo mã, mốc chốt |
| REL-03 | Báo cáo sai cấp thuộc C04 | Phụ thuộc dữ liệu | Điều kiện hợp lệ, cấp giao đầu và lịch sử sửa | Sửa cấp không xóa lỗi; đầu vào chưa đủ báo riêng |
| REL-04 | W01 | Áp dụng nội dung chung | C01, C02, C03 v1 | Kênh web; cần bằng chứng riêng trên đường web |
| REL-05 | F01 | Áp dụng nội dung chung | C01, C02, C03 v1 | Kênh tệp mở rộng; còn câu hỏi về nhận và phản hồi tệp |
| REL-06 | W02/F02 | Ánh xạ nguồn | C04 v1 | Mỗi kênh cần giải thích ý nghĩa sự kiện, không tự nhận cùng tên là cùng nghĩa |
| REL-07 | Bản tệp “trên 20 triệu” | Xung đột | C03 v1 ở chính 20 triệu | Ghi CON-01, sửa nội dung/cách thực hiện theo quyết định |
| REL-08 | Đề nghị tạo cấp khi thiếu chứng từ | Xung đột | C02 v1 | Không nhận như một đánh đổi tiện ích trong dữ kiện bài |

Có thể vẽ một sơ đồ gọn. Chiều mũi tên ở hình mang nghĩa nhãn trên cạnh, không phải mọi cạnh đều là “làm trước”:

```mermaid
flowchart LR
    W["W01: Kênh web"] -->|"áp dụng"| C1["C01: Số nguyên dương"]
    W -->|"áp dụng"| C2["C02: Đủ chứng từ trước cấp"]
    W -->|"áp dụng"| C3["C03: Đúng ngưỡng"]
    F["F01: Kênh tệp"] -->|"áp dụng"| C1
    F -->|"áp dụng"| C2
    F -->|"áp dụng"| C3
    C3 -->|"cần điều kiện đạt"| C1
    C3 -->|"cần điều kiện đạt"| C2
    M["C04: Số đo"] -->|"cần nguồn đúng nghĩa"| D["Giao đầu, bắt đầu và lịch sử"]
```

REL-04/05 là quan hệ dùng chung, REL-01 là điều kiện nghiệp vụ, REL-02/03 là phụ thuộc dữ liệu. Nếu vẽ tất cả bằng mũi tên không nhãn rồi lấy một thứ tự duy nhất để xây, nhóm sẽ trộn những câu hỏi khác nhau.

Một bản quan hệ có thể thêm người quản lý, mốc, trạng thái xác nhận và hiện vật. Khi nguồn hoặc đích đổi phiên bản, đánh dấu phần liên quan cần xem lại. Không tự xóa mọi quan hệ cũ vì chúng vẫn có thể cần để giải thích bản đã dùng.

## 12. Thay đổi nội dung dùng chung: xác nhận không bằng đã áp dụng mọi nơi

Ví dụ giả lập: C04 cần một bản làm rõ về sự kiện bắt đầu xử lý. Mục tiêu là phân biệt lúc người dùng chỉ xem phiếu với lúc thực sự bắt đầu công việc, theo định nghĩa được chủ quy trình và chủ dữ liệu xác nhận. Bài chưa chỉ định một thao tác cụ thể, nên không tự chọn “mở trang” hoặc “bấm nút” làm câu trả lời.

Một luồng cập nhật:

1. Ghi yêu cầu thay đổi và lý do, xác định đây là làm rõ nội dung, thay thiết kế hay sửa một lỗi của cách thực hiện.
2. Từ C04 tìm W02/F02, các nguồn sự kiện, báo cáo, mô hình quy trình, hướng dẫn và ca kiểm tra dùng chung.
3. Phân tích ý nghĩa dữ liệu cũ/mới, phạm vi người dùng và khả năng so sánh trước/sau.
4. Tạo bản ứng viên mới khi cần theo quy ước quản lý; giữ bản đã được xác nhận cũ.
5. Người có thẩm quyền xác nhận nội dung, phạm vi, hiệu lực và chuyển tiếp.
6. Mỗi nơi áp dụng có công việc, bản sản phẩm, kế hoạch kiểm tra và điều kiện đưa vào dùng tương ứng.
7. Cập nhật bảng áp dụng theo bằng chứng; không nhận mọi nơi đã chuyển chỉ từ quyết định nội dung.

Có thể một bản mới được chấp thuận cho tương lai trong khi web còn dùng bản cũ và tệp chưa được cho phép vận hành. Cần ghi đúng những trạng thái đó theo phạm vi. Một cột “mới nhất” không đủ cho người kiểm tra biết chính phiếu đang xem thuộc điều kiện nào.

Nếu định nghĩa dữ liệu mới khác nghĩa cũ, không ghép số trung bình rồi báo cải thiện mà không giải thích chuyển tiếp. Có thể cần đánh dấu kỳ, đo lại đường cơ sở hoặc tách báo cáo theo nguồn phù hợp. Đây là quyết định dữ liệu cần xác nhận, không chỉ đổi tên cột.

Với C01–C03, bài không có quyết định thay quy tắc. Sửa bản sao “trên 20” thành “từ 20” là đưa bản sai về đúng căn cứ, không tự tạo một chính sách ngưỡng mới. Nếu cách thực hiện hiện tại sai, tạo/liên kết việc sửa và kiểm tra lại, không sửa nội dung chung cho khớp phần mềm.

Nếu có nhu cầu thật sự đổi quy tắc trong công việc thực, cần người có quyền, hiệu lực và xử lý hồ sơ đang đi. Mọi nơi dùng phải được xem tác động. Không tự gán một con số mới hoặc xóa lịch sử giao đầu để quá khứ trông đúng theo bản mới.

## 13. Kiểm chứng từng nơi áp dụng và điểm nối dùng chung

Dùng cùng bộ điều kiện để so hành vi web và tệp trong phạm vi tương ứng. Đây là **bộ thử đề xuất**, không phải kết quả đã chạy:

| Ca | Số tiền, đồng | Chứng từ | Kết quả nghiệp vụ cần giữ ở cả hai kênh |
|---|---:|---|---|
| T01 | 0 | Thiếu | Từ chối vì số tiền không hợp lệ; chưa chọn cấp |
| T02 | -100.000 | Đủ | Từ chối số tiền không hợp lệ; chưa chọn cấp |
| T03 | 12.000.000,5 | Đủ | Từ chối số không nguyên; không làm tròn; chưa chọn cấp |
| T04 | 12.000.000 | Thiếu | Trả lại để bổ sung trước chọn/tạo cấp |
| T05 | 20.000.000 | Thiếu | Trả lại để bổ sung trước chọn/tạo cấp |
| T06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| T07 | 20.000.000 | Đủ | Chọn giám đốc |
| T08 | 20.000.001 | Đủ | Chọn giám đốc |

Kết quả phản hồi tệp cần được làm rõ: dữ liệu lỗi được báo ở đâu, mã dòng/phiếu nào được dùng, dữ liệu nào được nhận và chưa được nhận. Bảng không tự quyết toàn bộ tệp phải bị từ chối hay cho phép tiếp nhận từng phần. Dù chọn cơ chế nào theo quyết định hợp lệ, T01–T05 vẫn không được chọn cấp trái điều kiện.

Mỗi nơi cần bằng chứng: bản sản phẩm/cấu hình, dữ liệu đầu, mã phiếu hoặc định danh lần tiếp nhận, trạng thái, cấp nếu có và dấu vết thứ tự. T04–T05 không chỉ chụp cấp cuối trống; cần biết chưa từng tạo cấp trước trả lại.

Có thể kiểm tra bộ quy tắc dùng chung một lần ở mức thành phần, rồi kiểm tra từng kênh và điểm ghép theo tác động. Kết quả mức thành phần không thay bằng chứng kênh truyền dữ liệu đúng, không làm tròn trước hoặc không bỏ qua bước kiểm tra. Cùng dùng mã nguồn không có nghĩa mọi điều kiện đầu vào và quyền đã tương đương.

Một bảng kết quả nên có nhiều bản ghi, thay vì một ô xanh duy nhất của C03:

| Nội dung chung | Nơi áp dụng | Bản/môi trường | Ca và kết quả | Giới hạn |
|---|---|---|---|---|
| C01–C03 v1 | Web | Điền bản và môi trường thực đã kiểm tra | Điền từng ca đã chạy và hiện vật | Không tự bao phủ tệp |
| C01–C03 v1 | Tệp | Điền sau khi có luồng/kỳ vọng đủ rõ | Chưa chạy thì giữ chưa chứng minh | Không nhận kế thừa từ web |
| C04 v1 | Nguồn và báo cáo từng kênh | Điền phạm vi, kỳ, mốc và sự kiện | Ca bắt đầu/chưa bắt đầu/thiếu mốc/sửa cấp | Không suy từ tên trường hoặc dữ liệu mẫu ra nguồn thật |

Không gán toàn bộ nội dung “đạt” chỉ vì có ca được viết hoặc vì một kênh đã chạy đúng. Không chấp nhận một ca bắt buộc thất bại vì tỷ lệ tổng ca đạt cao. Một nơi chưa đủ bằng chứng thì cần việc kiểm chứng hoặc điều kiện trước sử dụng; chưa kết luận chắc chắn không thể đáp ứng.

Nếu cả hai kênh cùng phải dùng một danh mục được cập nhật, cần kiểm tra điểm lấy danh mục, phiên bản, quyền và thời điểm áp dụng. Sửa luồng web mà không xem tệp có thể làm xung đột quay lại sau lần cập nhật tiếp theo.

## 14. Theo dõi quan hệ trong vòng đời yêu cầu

Một mối quan hệ cần được xem lại khi nội dung, phạm vi, nguồn hoặc nơi sử dụng đổi. Không cần rà mọi thứ với cùng mức sau mỗi sửa chữ, nhưng phải có cách nhận ra thay đổi có ý nghĩa và ai chịu xử lý.

| Thời điểm | Câu hỏi cần xem |
|---|---|
| Tiếp nhận yêu cầu mới | Có nội dung chung đã có, có trùng hoặc trái quy tắc nào không? |
| Làm rõ nội dung | Phụ thuộc cần có là gì, phần nào là giả định, có vòng chờ không? |
| Chọn phạm vi thực hiện | Điều kiện nền, nguồn lực, dữ liệu, quyết định và người nhận đã sẵn tới đâu? |
| Thiết kế và xây | Cách thực hiện có làm thay nghĩa hoặc bỏ bước bắt buộc ở điểm nối không? |
| Kiểm chứng | Ca có đúng phiên bản, phạm vi; mỗi nơi áp dụng có bằng chứng tương ứng chưa? |
| Phát hành hoặc mở rộng | Các điều kiện không đánh đổi đã đạt, phần dùng chung đã đúng phiên bản và hiệu lực chưa? |
| Vận hành và thay đổi | Danh mục, quyền, quy tắc, nguồn dữ liệu hoặc trách nhiệm duy trì có đổi không? |
| Ngừng hoặc thay thế | Những nơi nào vẫn dựa vào nội dung cũ; dữ liệu và công việc chuyển tiếp cần giữ gì? |

Các vai trò cần được xác nhận theo tổ chức:

| Vai trò | Trách nhiệm minh họa |
|---|---|
| Chủ quy trình/chủ quy tắc | Nội dung chung, phạm vi nghiệp vụ, xung đột chính sách và hiệu lực |
| BA/người quản lý yêu cầu | Loại quan hệ, tính nhất quán, truy vết và điều phối phân tích tác động |
| Bên sử dụng yêu cầu | Khai báo nơi áp dụng, phần riêng, điều kiện và tác động khi đổi |
| Đội thực hiện/thiết kế | Cơ chế thực hiện, điểm nối, giới hạn kỹ thuật và công việc cần thay |
| Người kiểm tra | Bộ ca chung/riêng, kết quả, hiện vật và phần chưa chứng minh |
| Chủ dữ liệu/vận hành | Nguồn sự kiện, danh mục, quyền và khả năng duy trì |
| Người có quyền ưu tiên/phát hành | Chọn phạm vi và quyết định bước tiếp với các điều kiện được xác nhận |

Không nhất thiết mỗi vai trò là một người riêng. Nhưng người có quyền sửa trường trong công cụ không tự được phép đóng một xung đột nghiệp vụ hoặc bỏ một điều kiện kiểm tra. Cần quyết định và bằng chứng phù hợp với loại quan hệ.

Một bản ghi trạng thái nên phân biệt: đã nhận vấn đề, đã có quyết định nội dung, đã thực hiện thay đổi, đã kiểm tra đạt trong phạm vi và đã áp dụng nơi nào. Một chữ “đóng” không nên làm các mức đó biến mất.

Nếu phụ thuộc bị trễ, ghi phần công việc độc lập có thể tiếp tục, cách dùng dữ liệu mẫu nếu được phép và phần vẫn chặn nghiệm thu/dùng thật. Nếu xung đột chưa giải quyết, không để hai đội tự chọn hai kết quả trái nhau trong cùng phạm vi rồi coi đó là linh hoạt.

Một báo cáo tổng hợp có thể lọc các yêu cầu dùng chung có nơi chưa kiểm chứng, các xung đột chưa có chủ quyết định, các phụ thuộc chặn bước tiếp hoặc phiên bản cũ còn áp dụng. Nó cần dẫn được tới nguồn, không chỉ đếm số mũi tên hay tỷ lệ dòng đã có liên kết.

## 15. Phụ thuộc dữ liệu của phép đo: một ví dụ đối chiếu

### 15.1. Định nghĩa cần giữ chung

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Sửa cấp không đặt lại mốc giao đầu. Nếu đo từng chặng, đặt tên và công thức riêng. Không dùng thời điểm hoàn tất thay bắt đầu. Phiếu chưa bắt đầu báo số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán hai trường hợp bằng 0.

Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng nếu đánh giá toàn trình. Chờ của phiếu không tự là thời gian người làm việc để nhân đơn giá lao động.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu không hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số trên. Mẫu số 0 thì tỷ lệ chưa xác định, không báo 0%.

Các định nghĩa thuộc C04; từng kênh và nguồn cần ánh xạ dữ liệu để giữ đúng nghĩa. Nếu một nơi dùng giao đầu còn nơi kia dùng giao gần nhất, hai chỉ số không cùng nội dung dù có cùng tên “thời gian chờ”.

### 15.2. Nhật ký MEASURE độc lập

Bảng sau chỉ là dữ liệu giả lập để luyện đối chiếu, **không phải kết quả chạy web hoặc tệp ở mục 13**. Sáu mã phiếu duy nhất được gửi trong [08:00, 09:00), chốt quan sát lúc 10:00 cùng ngày, dùng phút lịch. Mọi mốc bảng cùng ngày; dấu “—” có ý nghĩa theo trạng thái.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái tại mốc chốt |
|---|---:|---|---|---|---|---|
| D01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| D02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc lúc 09:15 rồi bắt đầu |
| D03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| D04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| D05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| D06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Kết quả kỳ vọng:

- D01–D04 là bốn phiếu đủ điều kiện đã giao. D02 sai cấp lần đầu, nên **1/4 = 25%**.
- D01 chờ 10 phút, D02 chờ 25 phút từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- D03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút** tại 10:00.
- D04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc, không coi chưa bắt đầu và không gán 0.
- D05 là một lỗi giao phiếu thiếu chứng từ báo riêng; D06 chưa hợp lệ và chưa được giao.

Nếu nguồn của một kênh chỉ lưu cấp hiện tại và giao gần nhất, nó có thể báo D02 đã đúng giám đốc, hoặc chỉ chờ 15 phút từ 09:15. Đó là mất nghĩa chỉ số, không phải cải thiện hiệu quả. Cần giữ lịch sử và ánh xạ nguồn đúng trước khi nhận C04 được đáp ứng trong phạm vi đó.

Một phép tính đúng trên MEASURE chỉ chứng minh kỳ vọng mẫu có thể đối chiếu, chưa là bằng chứng nguồn thật ghi đúng sự kiện. Mẫu này không cho phép kết luận giảm chờ, lợi ích tiền hoặc hiệu quả của một kênh. Nếu dùng SQL trong dự án thật, phải có lược đồ, khóa và dữ liệu nguồn thực tế; bài không cung cấp để tuyên bố đã chạy truy vấn.

### 15.3. Phản hồi tới sổ quan hệ

Từ D04 thiếu mốc, có thể tạo câu hỏi: nguồn chưa ghi, cách người dùng bắt đầu chưa rõ hay dữ liệu xuất bị thiếu? Chưa biết nguyên nhân thì không tự kết luận cơ sở dữ liệu bị lỗi. Quan hệ REL-02 chỉ ra các bên cần làm rõ và bằng chứng mong đợi.

Từ D05, cần xem đường kiểm tra của chính phiếu/lần xử lý và kênh tương ứng. Đây là lỗi đầu vào, không chỉ một cấp sai trong tập đủ điều kiện. Nếu gom tất cả thành “lỗi phân cấp”, có thể chọn cách sửa sai và làm mẫu số không nhất quán.

Từ D02, có thể xác nhận ca sai cấp lần đầu và kiểm tra danh mục/quy tắc hoặc thao tác tạo giao đầu. Sửa cấp về đúng không làm mất lịch sử; một cập nhật nguồn chung có thể ảnh hưởng nhiều báo cáo nên phải dùng các quan hệ để xem phạm vi tác động.

## 16. Bài tập thực hành

Hãy làm phần đề trước khi xem tự đối chiếu ở mục 17. Mọi tình huống là giả lập, không cần truy cập hệ thống thật. Đề nghị kênh tệp là phần mở rộng cần làm rõ, không phải một luồng đã được kiểm chứng.

### Bài tập 1 — Phân loại quan hệ

Với từng tình huống, xác định phụ thuộc, xung đột, dùng chung, khác phạm vi hay giới hạn nguồn lực. Nếu thiếu dữ kiện, nêu câu hỏi cần có:

1. Chọn cấp cần số tiền hợp lệ và đủ chứng từ.
2. Web ghi từ 20 triệu, tệp ghi trên 20 triệu cho cùng loại phiếu.
3. Hai kênh cùng phải từ chối số tiền không nguyên dương.
4. Hai công việc cần cùng một chuyên gia, không thể làm đồng thời.
5. Nhân viên xem phần việc được giao, người quản lý xem phạm vi rộng hơn đã được xác nhận.
6. Báo cáo chờ cần dữ liệu bắt đầu nhưng nguồn chỉ có hoàn tất.
7. Người gửi muốn mọi thông báo, người duyệt muốn ít gián đoạn.

Không dùng một nhãn phụ thuộc cho tất cả các dòng.

### Bài tập 2 — Viết điều kiện phụ thuộc

Lập bản ghi cho REL-01 và REL-02 gồm nguồn/đích, ý nghĩa chiều, điều kiện đủ, phạm vi, phiên bản, bằng chứng, vai trò cần xác nhận và tác động khi thiếu.

Nêu tại sao REL-01 cần điều kiện “và”, và tại sao một cột tên bắt đầu chưa đủ đóng REL-02. Có thể dùng dữ liệu giả lập ở bước nào, chưa được kết luận gì ở bước đó?

### Bài tập 3 — Giải quyết xung đột ngưỡng

Dùng CON-01: C03 v1 nói từ 20 triệu chọn giám đốc, bản sao tệp nói trên 20 triệu. Hãy viết tình huống làm lộ xung đột, căn cứ, hướng xử lý, vai trò có quyền, hiện vật cần cập nhật và ca kiểm tra lại.

Có được chọn trung bình hai ngưỡng, cho mỗi đội chọn riêng hoặc chỉ sửa tên ca mà giữ cấu hình cũ không? Vì sao?

### Bài tập 4 — Dùng chung không có nghĩa mọi nơi đã đạt

Bộ thành phần kiểm tra chung đã chạy T01–T08 và đạt trên dữ liệu mẫu. Web đã ghép nguồn thật trong phạm vi thử, tệp vẫn chưa chốt cách phản hồi hoặc chạy điểm nối. Hãy đề xuất bảng trạng thái theo nơi áp dụng và những bằng chứng cần bổ sung.

Không tự điền web đã đạt mọi yêu cầu vì đề chỉ nói đã ghép; không tự nhận tệp đạt từ thành phần dùng chung. Nêu khác nhau giữa yêu cầu chung và triển khai dùng chung mã.

### Bài tập 5 — Thay phiên bản nội dung chung

Giả định C04 có bản làm rõ mới được chấp thuận cho tương lai, nhưng chưa có điều kiện hiệu lực hoặc kế hoạch chuyển của từng nơi. Không có ngày cụ thể trong đề.

Hãy nêu trạng thái phải giữ, các bên/hiện vật cần phân tích tác động và cách quản lý dữ liệu cũ/mới. Có thể kéo tất cả kênh sang “đã áp dụng mới” chỉ vì bản nội dung được chấp thuận không?

### Bài tập 6 — Đọc MEASURE

Tính lại tỷ lệ sai cấp, chờ trung bình của đúng nhóm, số/tuổi phiếu đủ điều kiện chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Nếu lấy cấp hiện tại hoặc giao gần nhất, những kết quả nào có thể sai?

Nêu phụ thuộc dữ liệu phải giải quyết trước khi công bố số vận hành, và vì sao một phép tính mẫu đúng chưa chứng minh mục tiêu được cải thiện.

### Bài tập 7 — Tháo vòng chờ

Bên nguồn đợi báo cáo hoàn chỉnh để biết sự kiện cần ghi; bên báo cáo đợi nguồn hoàn chỉnh mới bắt đầu. Đề xuất một chuỗi hiện vật nhỏ để học sớm, phần có thể song song và điểm tích hợp cần kiểm chứng.

Không xóa quan hệ hoặc gọi dữ liệu mẫu là nguồn thật chỉ để kế hoạch hết chờ.

### Bài tập 8 — Kiến nghị bước tiếp

Viết đoạn không quá 150 từ về tập yêu cầu chung: các điều kiện duyệt phải giữ, cách xử lý bản sao sai, giới hạn bằng chứng từng kênh và điều kiện trước mở rộng. Giữ rõ đây là đề xuất quản lý, không phải thông báo đã phát hành hay đã kiểm tra thành công.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

1. Phụ thuộc nghiệp vụ của chọn cấp, cần đồng thời cả hai điều kiện đạt.
2. Xung đột nội dung ở chính giá trị 20 triệu trong cùng phạm vi.
3. Dùng chung nội dung nghiệp vụ, cần quản lý phiên bản và kiểm chứng từng nơi.
4. Giới hạn nguồn lực của công việc thực hiện, không tự là phụ thuộc chính sách.
5. Có thể khác phạm vi vai trò hợp lệ, chưa tự là xung đột nếu quyền được xác nhận.
6. Phụ thuộc dữ liệu chưa đáp ứng; hoàn tất không thay bắt đầu thực tế.
7. Có sự khác biệt nhu cầu cần làm rõ theo vai trò, tần suất, tình huống và thiết kế. Chưa có căn cứ buộc một cơ chế giống nhau hoặc kết luận một bên sai.

### Bài tập 2

REL-01 ghi C03 cần C01 hợp lệ **và** C02 đủ chứng từ cho cùng phiếu/lần xử lý. Có số tiền hợp lệ nhưng thiếu chứng từ vẫn chưa được chọn cấp; có chứng từ nhưng số tiền sai cũng chưa được đi tiếp. Bằng chứng phải đọc điều kiện và trình tự, không chỉ cấp cuối.

REL-02 nêu báo cáo cần giao đầu, bắt đầu thực tế và trạng thái phân biệt. Một cột có tên chưa cho biết nguồn có ghi đúng hành vi, đủ dữ liệu hoặc xuất đúng trường. Cần chủ dữ liệu/chủ quy trình và bên tạo/bên dùng xác nhận nghĩa, cùng bộ kiểm tra.

Dữ liệu mẫu có thể giúp thiết kế, viết và thử phép tính trong phạm vi giả lập. Nó chưa chứng minh nguồn thật, quyền hoặc mọi điểm nối đã đáp ứng. Vai trò và mốc chưa có trong đề phải ghi cần xác nhận, không tự thêm tên người hoặc ngày.

### Bài tập 3

Phiếu đủ điều kiện đúng 20.000.000 đồng phải chọn giám đốc theo C03. Bản tệp đưa vào nhánh còn lại là nội dung sai với căn cứ bài. Cần chủ quy tắc xác nhận theo quyền trong quy trình thực; cập nhật bản sao/tham chiếu, cấu hình nếu bị ảnh hưởng, mô hình và bộ ca cùng hiện vật.

Kiểm tra chính ngưỡng, hai phía và các điều kiện đầu vào/chứng từ liên quan theo tác động. Giữ mã/phiên bản, quyết định và kết quả. Không lấy trung bình, không cho hai đội dùng hai kết quả trái nhau trong cùng phạm vi, không chỉ đổi tên ca để hợp thức hóa cấu hình. Bài không có quyền hoặc dữ kiện cho ngưỡng mới.

### Bài tập 4

Có thể ghi thành phần chung đã chứng minh bộ mẫu trong môi trường đó. Web có một mức ghép nguồn thật, nhưng cần kết quả từng ca, quyền, dữ liệu và điểm nối trước khi kết luận toàn phạm vi đạt. Tệp còn câu hỏi chính sách phản hồi và chưa có kết quả tích hợp nên giữ chưa chứng minh các phần tương ứng.

Một nội dung dùng chung nói các kênh phải đạt cùng quy tắc. Dùng chung mã là cách thực hiện kỹ thuật có thể giúp nhất quán, nhưng không tự chứng minh kênh truyền đúng, không làm tròn trước hoặc không bỏ kiểm tra. Mỗi nơi cần phạm vi, bản, ca, quan sát và giới hạn; không dùng một ô xanh toàn cục để che nơi chưa đủ.

### Bài tập 5

Cần giữ bản mới đã chấp thuận về nội dung cho tương lai, bản đang áp dụng theo phạm vi hiện tại và điều kiện chuyển còn cần xác nhận. Xem W02/F02, nguồn sự kiện, báo cáo, quy trình thao tác, hướng dẫn, phép đo và bằng chứng đang dùng.

Phải chốt sự kiện đại diện đúng, hiệu lực, chuyển tiếp, dữ liệu cũ/mới và khả năng so sánh. Chấp thuận bản nội dung không chứng minh mọi kênh đã thực hiện hoặc kiểm tra. Không tự đặt ngày hiệu lực hoặc ghi đè mốc cũ. Khi chuyển xong nơi nào, cập nhật nơi đó theo quyết định và bằng chứng.

### Bài tập 6

D01–D04 là bốn phiếu đủ điều kiện đã giao; D02 sai lần đầu nên **1/4 = 25%**. D01 chờ 10 phút, D02 25 phút từ 09:05, trung bình hai phiếu đủ mốc **17,5 phút**. D03 chưa bắt đầu, tuổi **50 phút**. D04 đã bắt đầu nhưng thiếu mốc. D05 là một lỗi giao thiếu chứng từ báo riêng; D06 chưa hợp lệ và chưa giao.

Cấp hiện tại sau sửa có thể làm lỗi D02 biến mất trong báo cáo. Giao gần nhất 09:15 làm chờ D02 chỉ còn 15 phút thay vì 25, trung bình hai phiếu thành 12,5 thay vì 17,5. Hoàn tất không có trong bảng và dù có cũng không thay bắt đầu.

Cần trạng thái đủ điều kiện, mã phiếu, cấp/giao đầu, lịch sử sửa, bắt đầu thực tế, trạng thái chưa bắt đầu và thiếu dữ liệu. Phép tính mẫu chỉ cho kỳ vọng, chưa chứng minh nguồn/kênh thật hoặc so sánh trước/sau có thể xác định tác động. Không nhân chờ với đơn giá nhân sự để gọi tiết kiệm.

### Bài tập 7

Có thể chốt bản định nghĩa ban đầu đủ dùng, tạo bộ dữ liệu mẫu, để báo cáo xây phép tính trong lúc nguồn xây ghi sự kiện theo cùng định nghĩa. Điểm ghép phải so mã, mốc, nghĩa sự kiện, trạng thái và các trường hợp sửa cấp/chưa bắt đầu/thiếu mốc.

Nếu định nghĩa đổi, cập nhật cả hai và các ca liên quan. Không cần mọi thiết kế cuối mới học được, nhưng trước dùng cần dữ liệu thật và phép đối chiếu trong phạm vi. Xóa mũi tên không tạo điều kiện cần thiết; dữ liệu mẫu không thay bằng chứng nguồn vận hành.

### Bài tập 8

Một đoạn phù hợp:

> Đề nghị giữ C01–C03 làm nội dung chung: kiểm tra số nguyên dương, chứng từ trước tạo cấp và đúng ngưỡng 20 triệu. Bản tệp ghi “trên 20” cần được sửa theo nguồn có thẩm quyền và chạy lại ca đúng ngưỡng cùng phần bị ảnh hưởng. Nội dung chung không làm mọi kênh tự đạt; cần kết quả riêng, nhất là phản hồi tệp, điểm nối, quyền và nguồn sự kiện. Trước mở rộng, xác nhận phụ thuộc, hiệu lực, trách nhiệm duy trì và bằng chứng. Đây là đề xuất quản lý, chưa chứng minh các kênh đã phát hành thành công.

## 18. Kiểm tra tập yêu cầu trước khi chốt bước tiếp

| Câu hỏi | Dấu hiệu cần làm rõ |
|---|---|
| Mỗi phụ thuộc có điều kiện, chiều và phạm vi không? | Chỉ có mũi tên hoặc tên đội, không biết cần đầu ra gì |
| Có trộn logic, lịch nguồn lực và điều kiện phát hành không? | Đội tự dùng lịch xây để thay thứ tự nghiệp vụ |
| Xung đột có tình huống chung và căn cứ không? | Chỉ ghi “hai bên chưa đồng ý” mà không biết kết quả trái ở đâu |
| Có người có quyền và quyết định để xử lý không? | Người sửa công cụ tự đóng vấn đề chính sách |
| Nội dung chung có nguồn, phiên bản và nơi áp dụng không? | Nhiều bản sao không biết bản nào đúng |
| Phần riêng có thật sự được cho phép không? | Một cấu hình ngầm bỏ quy tắc chung |
| Mỗi nơi có bằng chứng đúng phạm vi không? | Một ca thành phần hoặc một kênh được dùng làm kết quả toàn bộ |
| Thay đổi có tới các bên dùng và ca liên quan không? | Nội dung cập nhật nhưng nguồn, hướng dẫn hoặc cấu hình vẫn cũ |
| Trạng thái có phân biệt quyết định, thực hiện và kiểm chứng không? | “Đóng” chỉ từ lời hứa hoặc tên công việc đã xong |
| Lịch sử còn tra được không? | Bản cũ hoặc cấp đầu bị ghi đè để khớp bản hiện tại |

Một sổ quan hệ gọn nhưng có lý do và điều kiện giúp BA hỗ trợ quyết định tốt hơn một sơ đồ dày mũi tên không rõ nghĩa. Khi phụ thuộc, xung đột và nội dung dùng chung được quản lý theo phạm vi, phiên bản và thẩm quyền, đội có thể thích ứng cách thực hiện mà vẫn giữ quy trình nhất quán, dữ liệu đúng nghĩa và bằng chứng nghiệm thu có thể kiểm tra lại.
