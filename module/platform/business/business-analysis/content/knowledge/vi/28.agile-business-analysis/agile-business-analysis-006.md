# Tránh chia story theo tầng giao diện, xử lý và cơ sở dữ liệu

## 1. Vấn đề không nằm ở các tầng kỹ thuật mà ở đơn vị giá trị

Một nhóm chia nhu cầu duyệt chi phí thành ba story: “làm màn hình gửi phiếu”, “viết xử lý duyệt” và “tạo bảng dữ liệu”. Sau một đợt, màn hình đã hoàn thành nhưng chưa gửi được phiếu. Sau đợt tiếp theo, bộ xử lý trả đúng kết quả trên dữ liệu giả lập nhưng chưa lưu lịch sử hoặc kiểm tra quyền. Người dùng vẫn chưa đi trọn một công việc nào.

Giao diện, xử lý và dữ liệu đều cần được xây đúng. Điểm cần tránh là dùng từng tầng như một câu chuyện người dùng hoàn chỉnh, rồi báo chúng đã mang lại kết quả chỉ vì phần kỹ thuật tương ứng xong. Những task theo tầng có thể nằm dưới một story được kiểm chứng đầu-cuối hoặc được quản lý như công việc hỗ trợ có lý do rõ.

Trong bài, **chia theo kết quả đầu-cuối** nghĩa là chọn một hành vi hoặc kết quả có ý nghĩa trong phạm vi xác định, rồi thực hiện đủ các thành phần cần thiết để chứng minh kết quả đó. Thuật ngữ “lát cắt dọc” thường dùng cho cách chia này. Nó không có nghĩa mọi story phải chạm mọi hệ thống, hoặc mọi story đều được phát hành độc lập ngay sau khi hoàn thành.

BA giúp nhóm giữ mục tiêu, quy tắc, dữ liệu và bằng chứng khi chia nhỏ. Đội thực hiện xác định giải pháp kỹ thuật và công việc cần có. Người có thẩm quyền quyết định phạm vi cùng điều kiện sử dụng. Không dùng một nhãn story để thay cả ba việc đó.

Sau bài học, người học có thể:

- Nhận ra story theo tầng và tác động tới phản hồi, tích hợp và nghiệm thu.
- Viết một phạm vi có kết quả người dùng cùng điều kiện kiểm chứng.
- Đặt các task giao diện, xử lý, dữ liệu và kiểm tra bên dưới phạm vi đó.
- Thu hẹp câu chuyện lớn bằng đối tượng, kênh hoặc mức tiện ích mà vẫn giữ kiểm soát bắt buộc.
- Phân biệt story, công việc nền, bản mẫu và hoạt động kiểm chứng giới hạn.
- Không nhầm hoàn thành một tầng, một bản thử hoặc một phần quy tắc với sẵn sàng dùng luồng thật.

**Phạm vi:** ví dụ chính là luồng duyệt phiếu chi phí. Một ví dụ hoàn tiền được ghi riêng ở mục 13 để kiểm tra nguyên tắc trong bối cảnh khác. Mọi tên story, diễn biến, vai trò bổ sung và nhật ký trong bài là giả định học tập, không phải dữ liệu hay kết quả triển khai thật. Hai ca không được cộng chung; bài không dùng ca CRM, ba nhà cung cấp hoặc API giao hàng.

## 2. Phân biệt story, task, công việc nền và phép thử

| Loại công việc | Câu hỏi trả lời | Ví dụ | Bằng chứng hoàn thành phù hợp |
|---|---|---|---|
| Story theo kết quả | Ai cần làm được việc gì và vì sao? | Người gửi biết phiếu của mình được trả lại hay đã tới đúng cấp, trong phạm vi đã chốt | Một tình huống đi qua hành vi và dữ liệu cần thiết, kết quả quan sát được |
| Task thực hiện | Phải xây hoặc thay gì để story đạt? | Thêm trường, viết điều kiện, lưu sự kiện, làm giao diện | Hiện vật kỹ thuật và kiểm tra liên quan, gắn story |
| Công việc nền hoặc hỗ trợ | Năng lực dùng chung nào cần có để các kết quả sau khả thi? | Chuẩn bị môi trường, xác nhận danh mục hoặc thiết lập quyền | Đầu ra, người sử dụng, tiêu chí nhận và story phụ thuộc |
| Bản mẫu trải nghiệm | Cần học gì về cách tương tác? | Màn hình cho người dùng thử cách nhận thông tin thiếu chứng từ | Phản hồi, nhiệm vụ thử và giới hạn, chưa chứng minh xử lý thật |
| Hoạt động kiểm chứng giới hạn | Điều chưa chắc nào cần được làm rõ? | Thử nguồn có ghi được sự kiện bắt đầu đúng nghĩa không | Kết luận có phạm vi, hiện vật và quyết định tiếp theo |

Một task vẫn có thể rất khó và quan trọng. Nó chỉ không được báo như toàn bộ kết quả cho người dùng nếu còn các phần khác cần thiết. Ngược lại, không cần ép mọi việc kỹ thuật thành câu “Là người dùng, tôi muốn có một bảng dữ liệu”. Cách đặt câu đó không tự tạo giá trị người dùng hoặc làm công việc rõ hơn.

Một story nhỏ có thể chỉ dùng logic và dữ liệu đã có, không cần thêm bảng. Một story thay đổi cách phản hồi có thể không cần một giao diện mới. “Đầu-cuối” được xác định theo kết quả đang kiểm chứng, không phải một danh sách tầng bắt buộc chạm vào cho đủ hình thức.

Cần ghi rõ phạm vi bằng chứng: bản mẫu, môi trường thử, luồng tích hợp, vận hành hạn chế hay phạm vi mở rộng. Từ “xong” không nên che những mức khác nhau đó.

## 3. Chia theo tầng tạo ra những rủi ro nào?

### Phản hồi về nghiệp vụ đến muộn

Nếu người dùng chỉ thấy một màn hình chưa có hành vi, họ có thể góp ý bố cục nhưng chưa biết thứ tự kiểm tra đúng không. Các câu hỏi về chứng từ, ngưỡng, quyền hoặc lịch sử chỉ xuất hiện khi ghép nhiều phần, sau khi đã đầu tư đáng kể.

### Nhiều việc xong riêng nhưng chưa có kết quả dùng được

Một nhóm hoàn thành giao diện, nhóm khác hoàn thành dịch vụ, nhóm dữ liệu xong cấu trúc lưu. Các phần vẫn có thể hiểu khác về mã phiếu, trạng thái, sự kiện hoặc quyền. Tổng số task hoàn thành không bảo đảm tích hợp đạt.

### Chờ và làm lại ở điểm bàn giao

Bên làm giao diện có thể dự đoán cấu trúc dữ liệu rồi phải sửa sau; bên xử lý có thể bỏ một ngoại lệ vì nghĩ bên khác kiểm tra. Khi trách nhiệm chỉ theo tầng, không ai nhìn toàn bộ hành vi một phiếu.

### Nghiệm thu bị chia sai đơn vị

“Có bảng” không chứng minh lịch sử giữ được cấp giao đầu. “API trả 200” không chứng minh người đúng quyền đã ghi quyết định. “Có nút gửi” không chứng minh số tiền không nguyên bị từ chối trước phân cấp.

### Tiến độ dễ bị hiểu quá mức

Một báo cáo nói “hai trong ba story xong” có thể khiến người quyết định hiểu đã có hai phần ba giá trị. Nếu cả ba chỉ là các tầng của một hành vi chưa dùng được, tỷ lệ đó không nói được kết quả nghiệp vụ.

Những rủi ro này không làm chuyên môn kỹ thuật hoặc kiến trúc trở nên kém cần thiết. Cần tổ chức công việc và điểm kiểm chứng để có người cùng chịu trách nhiệm kết quả, đồng thời giữ công việc kỹ thuật đủ rõ và chất lượng.

## 4. Quy tắc nghiệp vụ của ca duyệt không được mất khi chia nhỏ

Dữ kiện cần giữ:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Bắt đầu xử lý cũng khác hoàn tất. Để đi trọn một quyết định duyệt, bài bổ sung yêu cầu giả lập là người ghi quyết định phải có đúng quyền được tổ chức xác nhận, người gửi có cách xem trạng thái tối thiểu và lịch sử được lưu theo phạm vi.

Một story chỉ nói “số tiền từ 20 triệu giao giám đốc, còn lại giao trưởng bộ phận” chưa bao phủ điều kiện trước chọn cấp. “Làm chứng từ ở đợt sau” không chấp nhận được nếu luồng thật hiện tại đã nhận các phiếu đó và chọn cấp.

Có thể chuẩn bị bảng ngưỡng trong lúc xây kiểm tra đầu vào. Nhưng lúc chạy, thứ tự vẫn phải là số tiền → chứng từ → cấp. Thứ tự xây kỹ thuật khác thứ tự nghiệp vụ và khác điều kiện phát hành.

Bản thử có dữ liệu giả lập có thể chỉ giúp kiểm chứng một phần. Cần ghi rõ giới hạn, không đưa phần chưa có kiểm soát vào dùng thật rồi gọi là một story nhỏ đã hoàn thành giá trị đầu-cuối.

## 5. Ví dụ cách chia cần sửa

Một danh sách ban đầu giả lập:

| Mã | Tên story ban đầu | Điều nó chứng minh khi xong riêng |
|---|---|---|
| L1 | Làm giao diện gửi phiếu | Có thể nhìn hoặc thao tác một biểu mẫu, chưa chắc dữ liệu được xử lý và lưu đúng |
| L2 | Viết xử lý phân cấp | Có thể chạy logic trong phạm vi đã thử, chưa chắc dùng đúng dữ liệu, quyền và thứ tự thực |
| L3 | Tạo bảng phiếu và lịch sử | Có cấu trúc lưu, chưa chứng minh sự kiện đúng đã được ghi và tra được |
| L4 | Làm báo cáo | Có thể hiển thị dữ liệu, chưa biết nó là mốc thật hay dữ liệu giả lập |

Các mục có thể là task hoặc công việc nền, không cần xóa. Cần đặt chúng trong một bối cảnh kết quả và bổ sung phần còn thiếu.

Một câu hỏi giúp phát hiện là: “Sau khi chỉ mục này hoàn thành, người dùng hoặc người chấp nhận có thể kiểm chứng kết quả nghiệp vụ gì mà không cần giả vờ những phần còn lại đã có?”. Nếu câu trả lời chỉ là “màn hình đẹp”, “cấu trúc tồn tại” hoặc “dịch vụ chạy trên một mẫu riêng”, hãy ghi đúng phạm vi hoặc tìm một cách chia khác.

Không yêu cầu mọi phần độc lập khỏi mọi thứ. Story thường dùng năng lực nền đã có. Điều cần thấy là phụ thuộc nào đã có, phụ thuộc nào còn đang xây và trước khi chấp nhận kết quả phải ghép những gì.

## 6. Xác định một luồng tối thiểu đi trọn trong phạm vi hẹp

Thay vì chọn một tầng, nhóm có thể xác định **V1: xử lý phiếu qua kênh web cho một đơn vị thử trong phạm vi được phép**.

Mục tiêu giả lập:

> Người gửi lập phiếu, được phản hồi đúng nếu dữ liệu cần sửa hoặc thiếu chứng từ; phiếu đủ điều kiện tới đúng cấp, người có quyền có thể bắt đầu và ghi quyết định; người gửi xem được trạng thái tối thiểu và người phụ trách đối chiếu được lịch sử cần thiết.

Phạm vi hẹp của V1:

- Một đơn vị được xác nhận, một kênh nhập web và danh mục người nhận đã được chuẩn bị.
- Có cả trưởng bộ phận và giám đốc cho những mức tiền thuộc phạm vi, không chỉ nhánh dễ hơn.
- Cách xem trạng thái tối thiểu, chưa cần thông báo chủ động hoặc bộ lọc nâng cao.
- Sửa/bổ sung rồi gửi lại theo dữ liệu hiện tại; cơ chế liên kết lần gửi cần được làm rõ và kiểm tra.
- Quyền, dữ liệu sự kiện, hướng dẫn và đầu mối hỗ trợ đủ cho phạm vi đã chốt.

Đây là một **ứng viên để phân tích và ước lượng**, không phải khẳng định chắc chắn nhỏ đủ làm trong một đợt. Nếu quá lớn, nhóm phải tìm ranh giới có kết quả độc lập, làm rõ phần nền sẵn có hoặc tiếp tục hoạt động học giới hạn. Không có căn cứ để gán số ngày hoặc điểm công sức cụ thể.

Một phần của luồng có thể được dùng trong công việc thực chỉ khi nó có kết quả tự thân được tổ chức chấp nhận và không làm người dùng hiểu rằng đã có đầy đủ quyết định duyệt. Ví dụ, một công cụ chỉ kiểm tra và phản hồi dữ liệu đầu vào có thể có phạm vi riêng; nó chưa phải luồng duyệt hoàn chỉnh, không được tự giao cấp thiếu kiểm soát. Ranh giới và bàn giao sang cách làm còn lại phải rõ.

Thu hẹp đơn vị, số kênh hoặc mức tiện ích thường giúp giảm phạm vi mà không bỏ quy tắc. Nhưng mỗi cách thu hẹp phải có cách xử lý phần ngoài phạm vi. Không để phiếu không được hỗ trợ âm thầm đi qua một nhánh sai.

## 7. Những task kỹ thuật nằm dưới V1

Có thể giữ các task theo chuyên môn bên dưới một mục kết quả:

| Nhóm task | Công việc minh họa | Liên kết tới kết quả |
|---|---|---|
| Giao diện | Nhập số tiền, tình trạng chứng từ, phản hồi, xem việc và trạng thái cơ bản | Người dùng biết việc cần làm, không bị dẫn sang phân cấp khi chưa đủ điều kiện |
| Xử lý | Kiểm tra nguyên dương, thứ tự chứng từ, ngưỡng, gửi lại, quyền và chuyển trạng thái | Hành vi nghiệp vụ đúng trên dữ liệu hiện tại |
| Dữ liệu | Mã phiếu, cấp giao đầu, lịch sử sửa, giao, bắt đầu, quyết định và trạng thái thiếu dữ liệu | Lưu và đối chiếu được diễn biến, không chỉ kết quả hiện tại |
| Kiểm tra | Ví dụ biên, ngoại lệ, vai trò và luồng tích hợp | Chứng minh kết quả trong phạm vi thay vì từng tầng riêng |
| Vận hành | Danh mục, người quản trị, hướng dẫn, hỗ trợ và phạm vi dùng | Phần được tạo có người nhận và duy trì |

Đội có thể phân công hoặc thực hiện task song song khi đầu vào đủ rõ. Cần thống nhất hợp đồng dữ liệu và hành vi, rồi kiểm tra điểm ghép. Một task xong không tự đổi cả V1 sang đạt.

Công việc thiết kế lưu trữ hoặc cải tiến kiến trúc cần thiết vẫn phải được làm đủ chất lượng. Không bỏ chỉ vì người dùng không nhìn trực tiếp. Cần chỉ ra nó hỗ trợ kết quả nào, hiện vật ra sao và điều kiện trước khi dùng.

Nếu nhiều story cùng dùng một năng lực nền, có thể quản lý phần nền thành công việc riêng, với tiêu chí và phụ thuộc rõ. Đừng đặt tên một hạng mục kỹ thuật thành story người dùng rồi cộng nó như một giá trị độc lập nữa nếu kết quả đã được tính trong V1.

## 8. Các cách thu nhỏ theo hành vi và giới hạn cần giữ

| Cách chia hoặc thu hẹp | Ví dụ có thể khảo sát | Điều kiện để không làm sai phạm vi |
|---|---|---|
| Theo nhóm dùng hoặc đơn vị | Một đơn vị thử trước nhiều đơn vị | Có đủ người đúng cấp, quyền và cách xử lý ngoài phạm vi |
| Theo kênh nhập | Web trước nhập tệp hoặc tích hợp | Chốt kênh thật trong phạm vi; chặn hoặc chuyển rõ kênh chưa hỗ trợ |
| Theo mức tiện ích | Tra trạng thái cơ bản trước thông báo chủ động | Người dùng vẫn biết kết quả cần thiết theo cách đã được chấp nhận |
| Theo nhiệm vụ riêng có kết quả | Tra lịch sử một phiếu đã xử lý trước bộ báo cáo tổng hợp | Nguồn và quyền đã có; không tạo một màn hình đọc dữ liệu sai hoặc giả làm thật |
| Theo độ phong phú báo cáo | Đối chiếu một tập phiếu cơ bản trước phân tích nâng cao | Định nghĩa chờ và sai cấp đúng ngay, không thay bằng phép tính dễ hơn |
| Theo bước học | Kiểm chứng sự kiện hoặc bản mẫu trước luồng dùng thật | Ghi rõ đầu ra học, giới hạn và điều kiện trước sử dụng |

Chia theo “luồng thuận lợi trước, ngoại lệ sau” cần đặc biệt thận trọng. Một luồng thuận lợi có thể là cách học và xây ban đầu, nhưng không được phát hành cho cùng tập phiếu thật khi số tiền sai hoặc thiếu chứng từ vẫn có thể đi vào phân cấp.

Chia theo ngưỡng “trưởng bộ phận trước, giám đốc sau” chỉ có thể là một phạm vi vận hành nếu thực sự giới hạn loại phiếu được nhận, có cách xử lý ngoài phạm vi được xác nhận và không giao sai cho phiếu từ 20 triệu. Bài V1 đã giả định nhận cả hai phía nên phải có cả hai cấp. Không chỉ đổi nhãn để hợp thức hóa một nhánh chưa làm.

Một lát cắt báo cáo có thể có giá trị đầu-cuối dù không sửa luồng ghi phiếu, nếu nó dùng nguồn đủ đúng và giúp một vai trò hoàn thành nhiệm vụ. Nhưng khi nguồn chưa ghi bắt đầu, việc xây giao diện trung bình chờ chưa tạo một khả năng đo chờ thật.

Không có một cách chia đúng cho mọi trường hợp. Cần kiểm tra kết quả độc lập, tính khả thi, bằng chứng và ranh giới với công việc chưa làm.

## 9. Một chuỗi story theo kết quả sau khi có nền đủ dùng

Giả sử V1 được ước lượng khả thi và các điều kiện nền được làm rõ. Có thể nhìn các kết quả tiếp theo như các ứng viên, không phải danh sách chắc chắn sẽ làm:

| Mã ứng viên | Kết quả cho người dùng | Thành phần cần xem xét | Điều không được tự giả định |
|---|---|---|---|
| V1 | Gửi, sửa/bổ sung, nhận xử lý đúng thẩm quyền và biết trạng thái tối thiểu trong phạm vi hẹp | Giao diện cơ bản, kiểm soát, quyền, danh mục, sự kiện và lịch sử | Không nói đủ nhỏ, đã thử hoặc đã được phép dùng khi chưa có bằng chứng |
| V2 | Người phụ trách tìm đúng phiếu đủ điều kiện đang chờ theo đơn vị và tuổi chờ trong quyền | Nguồn sự kiện đã có, phép tính, bộ lọc, màn hình, quyền và kiểm tra | Không lấy hoàn tất thay bắt đầu, không bỏ phiếu lâu để danh sách gọn |
| V3 | Người gửi nhận cập nhật trạng thái chủ động phù hợp vai trò và tần suất được xác nhận | Nguồn trạng thái, người nhận, cơ chế gửi, nội dung, quyền và thử trải nghiệm | Chưa biết thông báo thật sự giải quyết điểm nghẽn; không tự bỏ cách tra cứu cơ bản |
| V4 | Một đơn vị khác đi trọn luồng cùng kiểm soát | Danh mục, vai trò, dữ liệu, ngoại lệ, hỗ trợ và bộ nghiệm thu của đơn vị mới | Đã đạt ở đơn vị đầu không tự chứng minh phần mở rộng đúng |

V2–V4 không được gọi là kết quả chỉ vì tầng giao diện của chúng hoàn thành. Ví dụ V2 cần người được phép tìm ra đúng các phiếu nguồn, xác định đúng tuổi chờ và hiểu dữ liệu thiếu. Một màn hình có một danh sách giả lập mới giúp kiểm tra trải nghiệm trong phạm vi bản mẫu.

V1 có dữ liệu cơ bản để đối chiếu, V2 thêm công việc tìm và xử lý hàng chờ thuận tiện hơn. Hai phần không được hiểu là V1 phát hành rồi mới bắt đầu ghi lịch sử ở V2. Nếu lịch sử chưa có, thông tin quá khứ có thể không khôi phục được; phải phân tích điều kiện nguồn trước.

Cũng có thể không làm V3 nếu quan sát cho thấy vấn đề chính là quyền hoặc năng lực xử lý, không phải thiếu cập nhật. Story theo kết quả giúp nhóm đổi giả thuyết khi bằng chứng mới xuất hiện, thay vì buộc làm mọi tầng của một tiện ích đã được đặt lịch từ đầu.

Kế hoạch thực hiện vẫn cần ước lượng, phụ thuộc và nguồn lực. Một tên story theo kết quả không tự làm các task nhỏ hơn hoặc loại thời gian chờ. Nếu chỉ có một chuyên gia xử lý dữ liệu, phải xét lịch dùng người đó thay vì giả định mọi task song song.

## 10. Thiết kế tiêu chí nghiệm thu xuyên qua các tầng

Một tiêu chí nên mô tả điều kiện, hành động, kết quả quan sát và dữ liệu giúp đối chiếu. Có thể dùng bảng hoặc dạng “Cho trước – Khi – Thì”; cú pháp không thay thế độ rõ.

Bộ ca tối thiểu cho quy tắc trong V1:

| Mã | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| A01 | 0 | Thiếu | Dừng vì số tiền không hợp lệ, không chọn cấp |
| A02 | -100.000 | Đủ | Dừng vì số tiền không hợp lệ, không chọn cấp |
| A03 | 12.000.000,5 | Đủ | Từ chối số không nguyên, không làm tròn, không chọn cấp |
| A04 | 12.000.000 | Thiếu | Trả lại bổ sung trước khi chọn hoặc tạo cấp |
| A05 | 20.000.000 | Thiếu | Trả lại bổ sung trước khi chọn hoặc tạo cấp |
| A06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| A07 | 20.000.000 | Đủ | Chọn giám đốc |
| A08 | 20.000.001 | Đủ | Chọn giám đốc |

Không dừng nghiệm thu ở việc màn hình thông báo đúng. A04–A05 cần dấu vết chứng minh không từng tạo cấp rồi xóa. A06–A08 cần kết quả gắn với đúng phiếu, dữ liệu hiện tại và danh mục được xác nhận.

Một ca viết chi tiết hơn:

```text
Cho trước: phiếu có số tiền 20.000.000 đồng, là số nguyên dương,
và đang thiếu chứng từ theo điều kiện đã xác nhận.
Khi: người gửi gửi phiếu qua kênh web thuộc phạm vi.
Thì: người gửi nhận trạng thái yêu cầu bổ sung trước phân cấp;
không có sự kiện chọn hoặc tạo cấp duyệt cho lần gửi đó.
Bằng chứng: đầu vào, kết quả trả lại, mã phiếu/lần gửi,
cấu hình đã dùng và dấu vết sự kiện phù hợp để đối chiếu thứ tự.
```

Đây là tiêu chí hành vi, không quy định cấu trúc bảng hoặc tên endpoint. Đội kỹ thuật quyết định cách thực hiện, nhưng cách thực hiện phải giúp chứng minh yêu cầu. Nếu chưa có dấu vết đủ, ghi chưa chứng minh thay vì coi sự im lặng của màn hình là bằng chứng chắc chắn.

Các ca khác cần có theo yêu cầu giả lập của V1:

- Người đúng quyền nhận việc, bắt đầu và ghi quyết định trong phạm vi được giao.
- Người không có quyền không thể ghi quyết định; quyền xem và quyền duyệt không tự là một.
- Người gửi xem được trạng thái tối thiểu của đúng phiếu, không đọc dữ liệu ngoài phạm vi.
- Gửi lại sau bổ sung được kiểm tra theo dữ liệu hiện tại; nếu đổi từ 12 lên 21 triệu và đủ chứng từ, chọn giám đốc.
- Dữ liệu giữ được cấp giao đầu và lịch sử sửa khi có thay đổi được phép.
- Sự kiện bắt đầu đại diện xử lý thực tế theo định nghĩa đã được xác nhận, không tự lấy mốc hoàn tất.

Các ca này chưa là một kế hoạch kiểm tra toàn diện của mọi sản phẩm. Khi có tải, kênh tích hợp, dữ liệu nhạy cảm hoặc ngoại lệ khác trong phạm vi thật, cần bổ sung yêu cầu và phép kiểm tra phù hợp. Một bảng tám ca không tự chứng minh toàn bộ hệ thống sẵn sàng.

## 11. Kiểm tra từng phần và kiểm tra đầu-cuối cùng cần thiết

Kiểm tra hành vi đầu-cuối không có nghĩa bỏ các phép kiểm tra nhỏ của từng thành phần. Những kiểm tra đó có thể phát hiện lỗi sớm và giúp xác định nguyên nhân. Điều cần tránh là lấy tổng kết quả từng tầng thay cho bằng chứng ở điểm ghép.

| Mức kiểm tra | Điều có thể giúp phát hiện | Điều chưa được suy ra |
|---|---|---|
| Thành phần kiểm tra số tiền | Nhận đúng số nguyên dương theo dữ liệu và định dạng trong phạm vi | Giao diện và các kênh khác đều truyền đúng đầu vào |
| Luồng xử lý | Thứ tự số tiền, chứng từ và cấp trên bộ tình huống | Nguồn quyền hoặc danh mục thật đã đúng |
| Lưu và đọc lịch sử | Các dữ kiện được ghi và tra lại theo thiết kế | Sự kiện được tạo đúng nghĩa bởi công việc thực |
| Tích hợp | Dữ liệu và hành vi qua điểm nối trong phạm vi | Mọi điều kiện sử dụng hoặc tải khác đều đã được chứng minh |
| Đầu-cuối theo vai trò | Người dùng thực hiện được kết quả với đúng quy tắc, quyền và dữ liệu | Đã hiện thực hóa lợi ích vận hành dài hạn hoặc sẵn sàng mọi phạm vi mở rộng |

Một phép thử dùng bản thay thế ở điểm nối có thể cần cho phát triển. Ghi rõ bên nào được thay, dữ liệu giả lập và giới hạn. Nếu danh mục thật chưa có, chưa thể dùng kết quả thử với danh mục giả để kết luận người nhận thật đã đúng.

Tương tự, kiểm tra nút “bắt đầu” ghi một mốc chưa đủ nếu người dùng có thể bấm lúc chỉ xem phiếu, hoặc công việc thật bắt đầu ở một nơi khác. Cần định nghĩa sự kiện và trách nhiệm, rồi kiểm chứng nó đại diện đúng cho phạm vi đo.

Một bản trình diễn nên theo tình huống có ý nghĩa: người gửi nhận phản hồi, người đúng quyền xử lý, trạng thái và dữ liệu được đối chiếu. Nếu phải sửa trực tiếp dữ liệu để kết quả cuối đúng, ghi thao tác đó và chạy lại phần liên quan. Dữ liệu đã sửa bằng tay không chứng minh luồng tự động đạt.

Khi tìm thấy lỗi, giữ phiên bản, dữ liệu, kết quả và liên kết ca thử. Sau sửa, cập nhật theo phép kiểm tra lại, không đóng chỉ từ thông báo “đã hoàn thành task backend”.

## 12. “Báo cáo đã xong” nhưng số đo có đúng không?

Một hạng mục đọc và phân tích dữ liệu vẫn có thể là một story theo kết quả. Người phụ trách cần trả lời được câu hỏi nghiệp vụ, không chỉ nhìn một biểu đồ.

### Định nghĩa cần giữ

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao hàng duyệt lần đầu.**

Sửa cấp không đặt lại mốc giao đầu. Nếu đo từng chặng, nêu chỉ số khác. Không dùng mốc hoàn tất thay bắt đầu. Phiếu chưa bắt đầu báo số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu và không được gán 0.

Phần lập phiếu hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng khi đánh giá toàn trình. Chờ của hồ sơ không tự là thời gian người làm việc để nhân đơn giá lao động.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện giao sai ở lần đầu / số phiếu đủ điều kiện đã giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu không hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số trên. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không báo 0%.

### Dữ liệu giả lập độc lập

Nhật ký **MEASURE** sau chỉ dùng luyện phép đối chiếu, **không phải kết quả V1–V4 hoặc một lần phát hành thật**. Cohort có sáu mã phiếu duy nhất gửi trong [08:00, 09:00), chốt 10:00 cùng ngày, dùng phút lịch. Mọi thời điểm bảng cùng ngày. Dấu “—” được giải thích bởi trạng thái, không phải giá trị 0.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái |
|---|---:|---|---|---|---|---|
| P01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc lúc 09:15 rồi bắt đầu |
| P03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| P04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| P05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| P06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Đối chiếu đúng:

- P01–P04 là bốn phiếu đủ điều kiện đã giao lần đầu. P02 sai cấp lần đầu, tỷ lệ **1/4 = 25%**.
- P01 chờ 10 phút; P02 chờ 25 phút từ 09:05, không tính lại từ 09:15. Trung bình của **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- P03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút**.
- P04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc. Không coi là chưa bắt đầu hoặc gán 0.
- P05 là một lỗi giao đầu vào chưa đủ điều kiện, báo riêng. P06 chưa hợp lệ và chưa giao.

Nếu V2 chỉ có một màn hình “17,5 phút” mà không cho biết nhóm tính, dữ liệu thiếu và phiếu còn chờ, người dùng chưa có đủ thông tin cho kết quả cần đạt. Nếu nguồn chỉ lưu cấp hiện tại, việc viết biểu đồ không khôi phục được lỗi đầu tiên của P02.

Cần ghi dữ liệu cần thiết từ phần nền và kiểm tra phép đối chiếu. Chỉ tạo bảng không chứng minh nguồn ghi đúng; chỉ viết phép tính không tạo một sự kiện nguồn vốn chưa có. Nếu dùng SQL trong dự án thật, phải có lược đồ, khóa và dữ liệu thực để chạy; bài này không tuyên bố đã thực hiện truy vấn.

Mẫu sáu phiếu không đủ để kết luận giảm chờ, giá trị đầu tư hoặc hiệu quả của một story. Trung bình cũng chưa mô tả mọi phiếu đủ điều kiện. Cần thiết kế so sánh và điều kiện vận hành khi đánh giá giá trị sau thay đổi.

## 13. Ví dụ độc lập: hoàn tiền qua nhiều tầng vẫn phải là một kết quả

Đây là ca riêng, không cộng với số phiếu hoặc lịch sử duyệt. Dữ kiện: đơn hàng **900.000 đồng**, có hai yêu cầu hoàn riêng **300.000** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng. Bản gửi lại là cùng yêu cầu thứ hai, không phải một yêu cầu hoàn mới.

Cách chia theo tầng có thể là:

- Màn hình gửi yêu cầu hoàn.
- Dịch vụ tính tổng tiền hoàn.
- Bảng lịch sử hoàn.

Những công việc đó cần thiết nhưng xong riêng chưa chứng minh người dùng không bị hoàn trùng. Một kết quả đầu-cuối phù hợp để khảo sát là: một yêu cầu hợp lệ được ghi nhận và thực hiện theo trạng thái thực tế, bản gửi lại được nhận diện là cùng yêu cầu, tổng và lịch sử không tăng thêm chỉ vì nhận lặp.

Để tính kết quả mẫu, thêm giả định rõ: cả hai yêu cầu riêng đều đủ điều kiện và thực hiện thành công đúng một lần. Khi đó tổng hoàn đúng là **500.000 đồng**, phần giá trị đơn hàng còn lại là **400.000 đồng**. Bản gửi lại của yêu cầu 200.000 không làm tổng thành 700.000.

Một tiêu chí hành vi không chỉ là “hiện thông báo đã nhận”. Phải liên kết mã đơn hàng, mã yêu cầu, trạng thái thực hiện và lịch sử để biết có một hay hai lần tác động tiền cho cùng yêu cầu. Cơ chế xử lý khi đang chờ, thất bại hoặc chưa xác định kết quả cần được làm rõ trong phạm vi thật; đề không cung cấp để tự bịa rằng mọi yêu cầu nhận được đều đã hoàn thành.

Có thể thử thành phần nhận diện lặp riêng. Trước chấp nhận kết quả hoàn tiền thật, cần kiểm tra điểm nối và tác động thực tế trong phạm vi được phép. Màn hình chặn hai lần bấm chưa tự chứng minh một bản gửi lại qua kênh khác không tạo tác động thêm.

Cũng không xóa một trong hai yêu cầu riêng vì cả hai thuộc một đơn hàng. 300.000 và 200.000 là hai yêu cầu khác nhau; chỉ bản gửi lặp của yêu cầu thứ hai là cùng yêu cầu. Chia story nhỏ không được làm mất quy tắc nhận diện hoặc bảo toàn tiền.

Ca cho thấy không nên để “chống trùng sẽ làm ở story cơ sở dữ liệu đợt sau” khi phần đầu đã thực hiện hoàn tiền thật. Các task có thể chia, nhưng kiểm soát bắt buộc phải nằm trong điều kiện trước dùng. Không dùng tổng điểm hoặc mức ưu tiên khác để chấp nhận hoàn trùng.

## 14. Khi công việc nền chưa thể gắn với kết quả trong cùng đợt

Có những phần việc như chuẩn bị môi trường, nghiên cứu khả năng tích hợp, thay cấu trúc dữ liệu dùng chung hoặc làm sạch danh mục không thể luôn được đóng trọn trong một story người dùng nhỏ. Cần quản lý minh bạch thay vì giấu chúng hoặc đổi tên thành một người dùng hư cấu.

Một hạng mục nền nên nêu:

1. Vì sao cần có và các kết quả nào phụ thuộc.
2. Hiện vật hoặc năng lực bàn giao cụ thể.
3. Điều kiện đủ để bên sử dụng nhận được.
4. Rủi ro hoặc giới hạn chưa được giải quyết.
5. Người cung cấp, tiếp nhận và mốc cần xác nhận.
6. Cách kiểm chứng và quyết định tiếp nếu chưa đạt.

Ví dụ giả lập: “Xác minh nguồn có thể ghi sự kiện bắt đầu đúng nghĩa và cung cấp bộ dữ liệu mẫu cho S/V liên quan”. Đầu ra là kết luận cùng dữ liệu và giới hạn, không phải một API trả giá trị mặc định để phép tính chạy được.

Nếu cần bản mẫu để học cách người dùng phản hồi thông báo thiếu chứng từ, có thể tạo giao diện giả lập. Tiêu chí hoàn thành là nhiệm vụ, phản hồi và quyết định thiết kế được ghi; không báo đã có luồng duyệt dùng thật.

Không có tỷ lệ công việc nền chung buộc mọi đội áp dụng. Cần thấy phần nào tạo năng lực, phần nào tạo kết quả có thể nghiệm thu, bao nhiêu điều chưa biết được giải quyết và điều kiện đưa vào dùng còn gì. Một đợt chỉ có nền có thể là lựa chọn có căn cứ, nhưng phải báo đúng trạng thái thay vì gọi như đã giao kết quả đầu-cuối cho người dùng.

Khi phần nền sẵn sàng, nên tích hợp sớm với một tình huống đại diện để kiểm tra giả định về điểm nối. Nếu đợi mọi tầng lớn hoàn thành mới ghép, rủi ro hiểu sai và làm lại vẫn còn dù từng công việc nền có tên rõ.

## 15. Cách điều phối việc chia lại backlog

Một buổi làm việc có thể thực hiện theo trình tự:

1. Chốt người dùng, công việc cần hoàn thành và ranh giới đầu-cuối.
2. Đi qua một tình huống chính cùng các điều kiện bắt buộc, không chỉ màn hình thuận lợi.
3. Đặt những mục theo tầng hiện tại dưới kết quả mà chúng phục vụ.
4. Tìm phần phạm vi có thể thu hẹp: đối tượng, đơn vị, kênh, mức tiện ích hoặc nhiệm vụ độc lập.
5. Thử đi qua các ngoại lệ và ca biên với phần vừa cắt.
6. Ghi các task, công việc nền, phụ thuộc, câu hỏi mở và phần còn phải kiểm chứng.
7. Đội thực hiện đánh giá công sức, nguồn lực và cách ghép; người có thẩm quyền xác nhận phạm vi cùng điều kiện.
8. Khi trình diễn, dùng tình huống để báo kết quả, Gap và bằng chứng, thay vì chỉ lần lượt giới thiệu các tầng.

Có thể hỏi nhanh:

- Ai sẽ biết công việc của mình đã tốt hơn sau phần này?
- Kết quả có thể được kiểm tra từ đầu vào tới đầu ra nào?
- Phần nào là dữ liệu thật, phần nào được thay thế để học?
- Nếu chỉ phát hành phần này, có làm người dùng hiểu sai khả năng hoặc có đường đi không đúng kiểm soát không?
- Một điều kiện bắt buộc đã bị chuyển sang “đợt sau” chỉ để story trông nhỏ chưa?
- Nếu thiếu một chuyên môn, đội sẽ xử lý phụ thuộc thế nào thay vì gọi task là xong?

BA giữ cách hiểu nghiệp vụ, tác động và truy vết; đội thực hiện có trách nhiệm cùng thiết kế cách xây khả thi. Không cần BA tự quyết mọi task kỹ thuật hoặc đội kỹ thuật tự đổi quy tắc để chia việc dễ hơn. Nếu có bất đồng về phạm vi hoặc thẩm quyền, ghi câu hỏi và người cần ra quyết định.

## 16. Những dấu hiệu cần xem lại cách chia

| Dấu hiệu | Vấn đề có thể có | Cách xử lý |
|---|---|---|
| Nhiều story hoàn thành nhưng chưa thể đi một tình huống | Đang đếm các tầng hoặc phần chưa ghép | Chốt một kết quả và điểm tích hợp, báo đúng mức hoàn thành |
| Mỗi story chỉ được trình bằng một bảng, API hoặc màn hình | Có thể chưa gắn với công việc người dùng | Thêm điều kiện, vai trò, hành vi và bằng chứng; giữ phần kỹ thuật làm task nếu phù hợp |
| Ngoại lệ luôn được lùi dù cần cho dữ liệu thật | Đường cắt nhỏ bằng cách bỏ kiểm soát | Giữ điều kiện trước dùng, thu hẹp phạm vi hợp lệ hoặc tiếp tục bản thử |
| Kết quả cần thao tác sửa dữ liệu trực tiếp để trình diễn | Luồng chưa chứng minh đạt | Ghi thao tác, giữ Gap và chạy lại từ điều kiện đúng |
| Cùng một quy tắc có nhiều bản hiểu khác nhau theo tầng | Bàn giao thiếu định nghĩa chung | Dùng bảng quyết định, ví dụ, nguồn dữ liệu và một bản quy tắc được quản lý |
| Công việc nền không có người nhận hoặc tiêu chí | Có thể làm nhiều mà chưa hỗ trợ được phần sau | Gắn đầu ra, phụ thuộc, điều kiện nhận và cách kiểm chứng |
| Bản mẫu được báo như đã dùng thật | Mức bằng chứng bị phóng đại | Ghi môi trường, dữ liệu, phần thay thế và giới hạn |
| Số giờ chờ được báo là giờ lao động tiết kiệm | Sai nghĩa số đo, không chỉ sai cách chia | Xác định sự kiện và thời gian thao tác trước lượng hóa |
| Một story theo kết quả quá lớn nhưng không ai dám chia | Ranh giới chưa được khảo sát đủ | Tìm nhóm dùng, kênh, mức tiện ích hoặc công việc độc lập, rồi kiểm tra lại điều kiện |

Không đánh giá chất lượng chỉ bằng việc tên story có chữ người dùng hay không. Một câu văn đúng mẫu vẫn có thể che phần theo tầng. Một công việc kỹ thuật được gọi đúng tên, có lý do và tiêu chí rõ có thể là cách quản lý tốt hơn một story giả.

Khi cách chia thay đổi, cần cập nhật yêu cầu, nghiệm thu, ước lượng, phụ thuộc và phạm vi phát hành liên quan. Không chỉ đổi tiêu đề ba mục rồi giữ cách bàn giao khiến kết quả vẫn đến cuối cùng mới được kiểm chứng.

## 17. Bài tập thực hành

Hãy hoàn thành phần đề trước khi xem tự đối chiếu ở mục 18. Các tình huống và số liệu đều giả lập. Ca hoàn tiền là độc lập với ca duyệt.

### Bài tập 1 — Nhận ra đơn vị giá trị

Phân loại và giải thích cách quản lý phù hợp cho các mục:

1. Tạo bảng lưu cấp giao đầu và lịch sử sửa.
2. Người phụ trách tra lại được cấp giao đầu của một phiếu đã xử lý trong phạm vi quyền.
3. Làm màn hình số tiền và chứng từ nhưng không có xử lý thật.
4. Kiểm chứng nguồn có thể ghi sự kiện bắt đầu xử lý đúng nghĩa.
5. Người gửi đi trọn một phiếu đúng cấp và biết kết quả trong một đơn vị đã chốt.

Mục nào có thể là story theo kết quả, task, bản mẫu hoặc hoạt động kiểm chứng? Không dùng nhãn để phủ nhận công việc kỹ thuật cần thiết.

### Bài tập 2 — Chia lại ba mục theo tầng

Bạn nhận L1 “giao diện gửi”, L2 “xử lý duyệt”, L3 “bảng dữ liệu và lịch sử”. Hãy đề xuất một kết quả đầu-cuối trong phạm vi hẹp, đặt ba mục vào các task hoặc phần phụ thuộc thích hợp và bổ sung kiểm tra/vận hành cần có.

Nêu điều kiện để được đưa vào dùng thật. Nếu phần vẫn quá lớn, đề xuất hai cách thu hẹp không bỏ số nguyên, chứng từ, ngưỡng hay quyền.

### Bài tập 3 — Một cách chia không an toàn

Nhóm muốn phát hành phần “chọn trưởng bộ phận dưới 20 triệu” trước, còn số tiền không hợp lệ, chứng từ và nhánh giám đốc làm sau. Phạm vi thật vẫn cho nhập mọi số tiền và không có cách xử lý ngoài phạm vi được xác nhận.

Chỉ ra các vấn đề, nêu sự khác nhau giữa phát triển phần ngưỡng sớm và đưa phần đó vào dùng. Đề xuất giới hạn của một bản thử nếu cần học về bảng ngưỡng trước.

### Bài tập 4 — Tiêu chí xuyên qua tầng

Viết tiêu chí cho ba đầu vào: 12.000.000,5 đồng đủ chứng từ; 20.000.000 đồng thiếu chứng từ; 20.000.000 đồng đủ chứng từ. Nêu bằng chứng cần có ở hành vi và dữ liệu.

Tại sao hai ca sau không chỉ khác thông báo trên giao diện? Có được tạo cấp rồi xóa ở ca thiếu chứng từ không?

### Bài tập 5 — Story báo cáo có giá trị

V2 cần giúp người phụ trách phát hiện phiếu chờ lâu. Nguồn hiện chỉ có cấp hiện tại, mốc giao gần nhất và hoàn tất; không có cấp giao đầu, lịch sử hay bắt đầu thực tế.

Có thể kết luận V2 đã đáp ứng nếu màn hình có đủ bộ lọc không? Nêu dữ liệu hoặc định nghĩa còn thiếu, công việc cần làm rõ và giới hạn của một bản mẫu dùng dữ liệu giả lập.

### Bài tập 6 — Đối chiếu MEASURE

Tính lại sai cấp, chờ trung bình của phiếu đủ điều kiện có đủ mốc, số và tuổi phiếu đủ điều kiện chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Chỉ ra các task hoặc yêu cầu dữ liệu nào phải có để giữ đúng kết quả đó.

Có được dùng 17,5 phút như kết quả của mọi phiếu hoặc giờ lao động tiết kiệm không? Mẫu này có chứng minh V1–V4 đã hiệu quả không?

### Bài tập 7 — Ca hoàn tiền độc lập

Dùng đơn 900.000 đồng, hai yêu cầu riêng 300.000 và 200.000, bản gửi trùng của yêu cầu thứ hai. Giả định cả hai yêu cầu riêng thành công đúng một lần.

Viết một kết quả người dùng đầu-cuối và các task bên dưới. Tính tổng hoàn và phần còn lại. Nêu điều kiện kiểm chứng để biết bản gửi lại không tạo tác động tiền mới; không chỉ dùng việc màn hình chặn hai lần bấm.

### Bài tập 8 — Báo trạng thái trung thực

Giao diện và cấu trúc lưu đã xong, xử lý còn tạo cấp trước trả lại thiếu chứng từ, bộ sự kiện chỉ là dữ liệu mẫu. Một báo cáo nói “hoàn thành hai trong ba story, đã giao gần hết giá trị”.

Hãy viết lại đoạn trạng thái không quá 150 từ, nêu phần đã có, phần không đáp ứng/chưa chứng minh, bước cần làm và điều kiện trước dùng. Không tuyên bố đã phát hành thật.

## 18. Gợi ý tự đối chiếu

### Bài tập 1

1. Thường là task dữ liệu hoặc công việc nền có đầu ra, tiêu chí và story nhận; chưa tự chứng minh tra lịch sử được.
2. Có thể là story theo kết quả nếu nguồn và quyền đã sẵn hoặc nằm trong phạm vi thực hiện, với ca tra và dữ liệu đối chiếu.
3. Có thể là task giao diện hoặc bản mẫu trải nghiệm. Chưa phải luồng gửi thật nếu chưa có xử lý, dữ liệu và quyền liên quan.
4. Là hoạt động kiểm chứng giới hạn, cần câu hỏi, hiện vật, kết luận, giới hạn và quyết định tiếp; không tự coi sự kiện đã có.
5. Là ứng viên story theo kết quả, nhưng vẫn cần làm rõ, ước lượng và kiểm tra đủ kiểm soát. Tên đầu-cuối không bảo đảm nó nhỏ đủ hoặc đã được phép dùng.

Các nhãn phục vụ quản lý và cách báo bằng chứng, không phân cấp tầm quan trọng. Một task nền có thể là điều kiện để mọi story sau đạt.

### Bài tập 2

Có thể dùng V1 với một đơn vị, một kênh web, trạng thái tối thiểu và cả hai cấp cần cho phạm vi. Giao diện, xử lý và lưu thành các task cùng kết quả; thêm danh mục/quyền, kiểm tra tích hợp, ca ngoại lệ, dữ liệu sự kiện, hướng dẫn và hỗ trợ.

Điều kiện trước dùng gồm số nguyên dương, chứng từ trước tạo cấp, ngưỡng, người có quyền ghi quyết định, dữ liệu và cách vận hành được chấp nhận. Có thể thu hẹp số đơn vị hoặc kênh nhập, lùi thông báo/bộ lọc nâng cao nếu cách cơ bản đáp ứng nhu cầu. Không tự bỏ kiểm soát để làm story nhỏ; nếu vẫn chưa khả thi, giữ bản thử để học hoặc xem một công việc riêng có kết quả được chấp nhận.

### Bài tập 3

Phạm vi thật nhận đầu vào không được kiểm soát, thiếu chứng từ có thể được chọn cấp và phiếu từ 20 triệu chưa có đường đúng. Vì không có ranh giới và bàn giao ngoài phạm vi được xác nhận, không thể gọi đó là một phát hành an toàn theo dữ kiện.

Có thể xây và thử bảng ngưỡng sớm với dữ liệu giả lập để xác minh cách hiểu, ghi rõ chưa chứng minh luồng đầu-cuối. Trước dùng phải ghép đủ kiểm soát và quyền; không đổi thứ tự nghiệp vụ chỉ vì thứ tự task đã chọn.

### Bài tập 4

12.000.000,5 phải bị từ chối vì không nguyên, không làm tròn và không chọn cấp. 20.000.000 thiếu chứng từ phải trả lại trước chọn/tạo cấp. 20.000.000 đủ chứng từ chọn giám đốc, theo đúng danh mục và quyền của phạm vi.

Giữ đầu vào, kết quả, mã phiếu/lần gửi, cấu hình và dấu vết sự kiện. Hai ca 20 triệu khác điều kiện được phép phân cấp, không chỉ nội dung thông báo. Tạo cấp rồi xóa khi thiếu chứng từ vẫn không đáp ứng. Chọn đúng giám đốc chưa chứng minh đã có quyết định duyệt đúng quyền; cần ca thao tác riêng.

### Bài tập 5

Màn hình đủ bộ lọc chưa đáp ứng kết quả. Cấp hiện tại có thể che lỗi lần đầu; giao gần nhất có thể đặt lại chờ; hoàn tất không thay bắt đầu thực tế. Cần định nghĩa sự kiện, nguồn giữ lịch sử và trạng thái chưa bắt đầu/đã bắt đầu thiếu mốc, cùng quyền và bộ đối chiếu.

Bản mẫu với dữ liệu giả lập có thể giúp học cách tìm hàng chờ, nhưng phải ghi nguồn được thay và không công bố như số vận hành. Công việc dữ liệu cần được làm rõ, thực hiện và ghép trước kết luận V2 đạt trên nguồn thật.

### Bài tập 6

P01–P04 là bốn phiếu đủ điều kiện đã giao, P02 sai lần đầu: **1/4 = 25%**. P01 chờ 10 phút, P02 chờ 25 từ 09:05; trung bình hai phiếu tính được **17,5 phút**. P03 chưa bắt đầu, tuổi chờ 50 phút. P04 đã bắt đầu nhưng thiếu mốc. P05 là một lỗi giao thiếu chứng từ, báo riêng; P06 chưa hợp lệ và chưa giao.

Cần trạng thái đủ điều kiện, mã phiếu, cấp giao đầu, lịch sử sửa, giao đầu, bắt đầu thực tế và trạng thái dữ liệu. Không xóa lỗi sau sửa, không gán mốc thiếu bằng 0, không trộn P05 vào mẫu số.

17,5 chỉ mô tả hai phiếu tính được, không phải mọi phiếu hoặc giờ lao động. Mẫu độc lập không có thiết kế so sánh và không phải kết quả V1–V4, nên chưa chứng minh hiệu quả của chúng.

### Bài tập 7

Kết quả đầu-cuối cần cho phép hai yêu cầu riêng được xử lý theo trạng thái, giữ lịch sử và tổng đúng, đồng thời bản gửi lại của yêu cầu thứ hai không tăng tác động tiền. Task có thể gồm nhập/phản hồi, nhận diện cùng yêu cầu, xử lý trạng thái, liên kết giao dịch và lịch sử, kiểm tra cùng các điểm nối.

Với giả định thành công một lần mỗi yêu cầu, tổng hoàn là **500.000**, còn **400.000 đồng**. Không thành 700.000 vì gửi lặp, cũng không xóa yêu cầu riêng 200.000 chỉ vì cùng đơn.

Bằng chứng cần mã đơn, mã yêu cầu riêng, bản gửi lại gắn đúng yêu cầu, trạng thái và tác động thực tế được đối chiếu. Chặn nút không bao phủ mọi bản gửi lại; chưa có điều kiện cho các trạng thái thất bại/đang chờ thì phải làm rõ, không tự nhận tất cả là thành công. Ca không tạo lợi ích tài chính năm cho luồng duyệt.

### Bài tập 8

Một đoạn phù hợp:

> Đã có giao diện và cấu trúc lưu cho phạm vi thử; chưa có bằng chứng luồng đầu-cuối đạt. Phép xử lý hiện tại tạo cấp trước khi trả lại thiếu chứng từ nên không đáp ứng thứ tự nghiệp vụ. Dữ liệu sự kiện đang là mẫu, chưa chứng minh nguồn thật ghi đủ và đúng nghĩa. Cần sửa luồng, ghép các phần, kiểm tra đầu vào, ngưỡng, quyền, lịch sử và sự kiện theo tình huống. Chưa xác nhận sẵn sàng dùng thật; số task xong không đại diện tỷ lệ giá trị đã hiện thực hóa.

## 19. Mẫu kiểm tra một story trước khi chốt phạm vi

| Trường | Điều cần có |
|---|---|
| Người và kết quả | Ai làm được việc gì, từ đầu vào tới đầu ra nào, vì sao có ích |
| Phạm vi | Đơn vị, kênh, dữ liệu, vai trò và phần ngoài phạm vi được xử lý thế nào |
| Quy tắc không đánh đổi | Số tiền, chứng từ, cấp, quyền và các kiểm soát áp dụng |
| Ví dụ và tiêu chí | Luồng chính, biên, ngoại lệ, gửi lại và kết quả kỳ vọng |
| Phụ thuộc | Thành phần có sẵn, phần cần làm, danh mục, quyền, nguồn và người nhận |
| Task thực hiện | Giao diện, xử lý, dữ liệu, kiểm tra, triển khai và vận hành cần cho cùng kết quả |
| Bằng chứng | Phiên bản, môi trường, dữ liệu, hành vi quan sát và giới hạn |
| Trạng thái | Bản mẫu, phần đã xây, đã tích hợp, đạt phạm vi thử hoặc được phép dùng, ghi đúng mức |
| Điều kiện trước dùng | Gap bắt buộc phải xử lý, ai chấp nhận và phạm vi chấp nhận |
| Đo sau thay đổi | Chỉ số đúng nghĩa, dữ liệu thiếu, nhóm còn chờ và điều kiện xem lại |

Không phải mỗi trường cần một tài liệu riêng. Cần đủ để các bên hiểu cùng kết quả, biết phần chưa có và kiểm tra lại được. Khi story đi theo kết quả thay vì chỉ tên tầng, BA và đội thực hiện có cơ hội học sớm ở điểm nghiệp vụ, còn các task kỹ thuật vẫn được tổ chức rõ để tạo và duy trì kết quả đó.
