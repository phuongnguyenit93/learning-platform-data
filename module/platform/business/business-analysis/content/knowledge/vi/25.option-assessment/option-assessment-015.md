# Thực hành chọn phương án CRM từ bản chạy thử và chi phí vòng đời

## 1. Mục tiêu và kết quả thực hành

Trong bài này, bạn đóng vai BA chuẩn bị kiến nghị chọn CRM cho hai chi nhánh. Người ra quyết định cần biết phương án nào có bằng chứng đáp ứng yêu cầu bắt buộc, phải trả những khoản nào trong ba năm và cần kiểm tra gì trước khi chấp nhận dữ liệu sau di chuyển.

Một bản chạy thử đẹp chưa đủ để kết luận phù hợp. Một mức giá ban đầu thấp cũng chưa đủ để kết luận phương án tiết kiệm. Bạn cần nối yêu cầu với ca thử, bằng chứng, chênh lệch, công việc bổ sung và chi phí theo cùng kỳ xem xét.

Bài thực hành sử dụng **PRACTICE_CONTEXT: lua-chon-crm — Chọn CRM cho hai chi nhánh**. Chỉ có hai phương án A và B trong ca này. Chúng độc lập với ba hồ sơ của bài lựa chọn nhà cung cấp và với dữ liệu duyệt chi phí, hoàn tiền hoặc giao hàng. Không cộng dồn giá, quy tắc hoặc điểm của các tình huống khác.

Kết quả cần tạo gồm:

- Bản tóm tắt nhu cầu, phạm vi, tác nhân và quyền quyết định.
- Ma trận Fit-Gap tách cách đáp ứng với trạng thái bằng chứng.
- Bộ chạy thử dùng cùng dữ liệu trên A và B, với các kết quả kỳ vọng có thể kiểm tra.
- Bảng chi phí ba năm, ghi rõ khoản trả một lần và khoản hằng năm.
- Tiêu chí nghiệm thu sau di chuyển, bản kiến nghị và điều kiện đánh giá lại.

Đây là dữ liệu học tập giả lập. Các bằng chứng chạy thử được đề cung cấp là đầu vào phân tích. Những ca nghiệm thu đề xuất thêm trong bài chưa phải kết quả đã trực tiếp chạy trên CRM thật. Khi chưa có môi trường thử, hãy nộp kịch bản và ghi phần chưa chạy; không tự điền “thành công” như thể đã có hiện vật thực tế.

## 2. Đề bài — Hai chi nhánh dùng chung danh mục khách

Hãy đọc toàn bộ đề và lập lời giải trước khi xem phần tự đối chiếu từ mục 12.

Hai chi nhánh dùng chung một danh mục khách hàng. Nhân viên chỉ được xem hồ sơ của chi nhánh mình. Quản lý vùng được xem cả hai. Nhóm dữ liệu cần phát hiện trùng, cho phép người có thẩm quyền xác nhận trước khi gộp và giữ được lịch sử của cả hai nguồn.

**Phân quyền và gộp có kiểm soát đều là điều kiện bắt buộc.** Phương án chưa chứng minh đủ một trong hai điều kiện không được coi là đủ điều kiện chỉ vì giá thấp hoặc có chức năng khác thuận tiện.

### 2.1. Dữ liệu nguồn

| Mã cũ | Chi nhánh | Mã liên hệ | Mã thành viên | Số lần tương tác |
|---|---|---|---|---:|
| KH-01 | Bắc | LH-77 | TV-20 | 3 |
| KH-02 | Nam | LH-77 | TV-21 | 2 |
| KH-03 | Bắc | LH-88 | TV-20 | 4 |

Quy tắc dữ liệu:

- Mã thành viên là duy nhất cho mỗi khách.
- Nhiều người có thể dùng chung một đầu mối liên hệ.
- Mỗi lượt tương tác trong mẫu có mã riêng.

Bảng chưa liệt kê từng mã tương tác. Bạn có thể yêu cầu giữ danh sách mã khi tổ chức chạy thử, nhưng không được trình bày những mã tự đặt như dữ kiện nguồn đã có.

### 2.2. Bằng chứng và chi phí được cung cấp

| Bằng chứng chạy thử | Phương án A | Phương án B |
|---|---|---|
| Phân quyền | Đã kiểm tra đủ ba vai trò sau cấu hình | Đã kiểm tra đủ ba vai trò với chức năng có sẵn |
| Gộp hồ sơ | Xem trước, duyệt thủ công và tra lại lịch sử đã chạy thành công | Tự gộp theo mã liên hệ. Nhà cung cấp đề nghị viết thêm chức năng duyệt, chưa chạy thử |
| Chi phí ban đầu | 90 triệu đồng | 45 triệu đồng |
| Chi phí mỗi năm | 36 triệu đồng | 42 triệu đồng |
| Tùy chỉnh bổ sung | Đã bao gồm trong dự toán | 30 triệu đồng trả một lần nếu chọn phương án này |

Ba vai trò trong kiểm tra quyền xem là nhân viên Bắc, nhân viên Nam và quản lý vùng. Đề không chỉ định người nào có quyền xác nhận gộp hoặc chức danh nào ra quyết định chọn CRM. Bạn phải phân biệt các quyền này và ghi việc cần chốt vai trò, không tự suy quyền xem toàn vùng thành quyền gộp dữ liệu.

### 2.3. Yêu cầu lựa chọn

Lập ma trận Fit-Gap, phân biệt tính năng sẵn có, cấu hình, tùy chỉnh và phần chưa kiểm chứng. Chạy cùng một bộ dữ liệu trên hai phương án. Đề xuất tiêu chí nghiệm thu sau di chuyển và khuyến nghị cho **ba năm**, **bỏ qua chiết khấu**.

Không tự thêm một mức ngân sách cứng, thời hạn triển khai hoặc mục tiêu tăng doanh thu khi đề không cung cấp. Nếu muốn kiểm tra tác động của một giả định bổ sung, phải ghi đó là một kịch bản riêng, không thay dữ kiện gốc.

## 3. Các nhiệm vụ phải hoàn thành

### Nhiệm vụ 1 — Làm rõ quyết định

Viết một đoạn ngắn nêu nhu cầu cần đáp ứng, phạm vi hai chi nhánh, người sử dụng, người phát hiện trùng, người xác nhận gộp và người quyết định lựa chọn. Với vai trò chưa được chỉ định, ghi rõ cần tổ chức xác nhận.

Phân biệt quyết định khuyến nghị phương án với quyết định chấp nhận dữ liệu di chuyển. Một phương án được kiến nghị vẫn cần hoàn thành tiêu chí nghiệm thu trước khi đưa kết quả vào sử dụng.

### Nhiệm vụ 2 — Xác định quy tắc khách hàng và kết quả kỳ vọng

Dùng ý nghĩa của các mã để xác định cặp cần đưa ra xác nhận gộp và cặp không được gộp chỉ vì chung đầu mối liên hệ. Tính số hồ sơ khách và số tương tác phải giữ sau khi xử lý đúng.

Nêu những gì cần bảo toàn ở nguồn cũ. Không chỉ đếm số dòng đích; cần biết khách nào được tạo, các nguồn cũ ánh xạ đi đâu và tương tác có còn gắn đúng khách không.

### Nhiệm vụ 3 — Lập ma trận Fit-Gap

Đối chiếu A và B với hai nhóm điều kiện bắt buộc. Tách cột cách đáp ứng khỏi cột trạng thái kiểm chứng. Với phần đề không nói rõ cơ chế kỹ thuật, ghi chưa xác định thay vì đoán.

Ghi Gap hiện tại, hướng xử lý dự kiến, bằng chứng còn thiếu và tác động đến quyết định. Không đổi trạng thái thành đạt chỉ vì nhà cung cấp đề nghị viết thêm.

### Nhiệm vụ 4 — Thiết kế bộ chạy thử chung

Lập bộ thử cho cả A và B từ cùng dữ liệu nguồn, ba vai trò xem dữ liệu và quyền xác nhận gộp được chỉ định. Bộ thử phải bao phủ tìm kiếm, báo cáo xuất, phát hiện ứng viên, xác nhận trước gộp, tra lịch sử và dữ liệu đích.

Ghi riêng kết quả đã được đề cung cấp với các ca còn phải chạy. Nếu có môi trường thật trong buổi thực hành, lưu hiện vật từng ca và nêu phiên bản; nếu chưa có, đánh dấu là kế hoạch kiểm tra.

### Nhiệm vụ 5 — Tính chi phí vòng đời trong phạm vi ba năm

Lập bảng chi phí ban đầu, chi phí mỗi năm, khoản tùy chỉnh bổ sung và tổng ba năm. Giải thích cách tránh cộng lặp khoản đã gồm trong dự toán và cách không bỏ sót khoản phải trả một lần.

Nêu những điều kiện giá hoặc phạm vi cần nhà cung cấp xác nhận trước quyết định thực tế, nhưng không tự thêm khoản chưa có số vào tổng đối chiếu của đề.

### Nhiệm vụ 6 — Kiến nghị và kiểm tra sau thay đổi

Viết kiến nghị dựa trên điều kiện bắt buộc và tổng chi phí. Nêu điều kiện để đánh giá lại phương án chưa đủ bằng chứng. Đề xuất tiêu chí nghiệm thu sau di chuyển và cách theo dõi gộp sai, mất tương tác, sai quyền trong phạm vi vận hành cần chốt.

Giữ đoạn kiến nghị đủ ngắn để người ra quyết định hiểu, đồng thời dẫn được tới ma trận, phép tính và ca thử chi tiết.

## 4. Cách tổ chức công việc của BA

Có thể thực hiện bài theo bốn lượt:

1. **Đọc nhu cầu và khóa phạm vi:** xác định hai điều kiện bắt buộc, ý nghĩa các mã và kỳ chi phí.
2. **Kiểm tra bằng chứng:** đánh dấu phần đã chứng minh, phần Gap và phần còn là đề nghị tương lai.
3. **Đối chiếu dữ liệu và chi phí:** xác định kết quả đích, thiết kế phép kiểm tra và tính tổng cùng phạm vi.
4. **Đề xuất quyết định:** nêu phương án được kiến nghị, giới hạn, rủi ro và điều kiện hoàn thành tiếp theo.

Không cần tạo điểm có trọng số để thay thế hai điều kiện bắt buộc. Trong ca này, bằng chứng kiểm soát phải được xét trước. Nếu một phần bắt buộc chưa được chứng minh, giá hoặc tiện ích không được dùng để bù.

Khi phát hiện dữ kiện thiếu, cần phân biệt:

| Phần thiếu | Có thể làm gì với dữ liệu hiện tại? | Điều cần ghi |
|---|---|---|
| Chưa có tên người xác nhận gộp | Vẫn thiết kế ca và yêu cầu quyền | Cần tổ chức chỉ định người hoặc vai trò trước chạy thật |
| Chưa có cơ chế kỹ thuật chi tiết của luồng A | Vẫn dùng bằng chứng kết quả được đề cung cấp | Cơ chế cần xác nhận để bàn giao, không tự gán nhãn |
| Chưa có từng mã tương tác | Vẫn tính được tổng kỳ vọng từ bảng | Cần bộ mã để kiểm tra bảo toàn theo tập mã |
| Chưa thử chức năng mới của B | Có thể ghi Gap và kế hoạch thử | Chưa được coi đã đáp ứng |

Không biến những thông tin thiếu này thành kết quả đã quan sát. Cũng không cần dừng toàn bộ bài vì có thể tiếp tục phân tích và ghi rõ giới hạn.

## 5. Đọc đúng bản chạy thử

Một bản chạy thử có giá trị khi cho biết dữ liệu gì đã được dùng, ai thao tác, phiên bản và cấu hình nào được chạy, kết quả nào đã quan sát và bằng chứng nào được giữ.

Ba loại thông tin phải tách biệt:

| Loại | Ví dụ | Cách ghi |
|---|---|---|
| Kết quả đã được cung cấp | Đã kiểm tra đủ ba vai trò của một phương án | Bằng chứng đầu vào của ca, có giới hạn theo mô tả |
| Kết quả còn phải xác minh chi tiết | Chưa có hiện vật từng lượt tìm kiếm hoặc tệp xuất ở môi trường đích | Ca nghiệm thu cần thực hiện và lưu lại |
| Lời hứa tương lai | Đề nghị viết thêm chức năng duyệt | Tùy chỉnh dự kiến, chưa kiểm chứng |

Một mẫu màn hình có thể cho thấy bố cục. Nó chưa tự chứng minh thời điểm dữ liệu thay đổi, quyền của người thao tác hoặc việc giữ lịch sử. Một trạng thái cuối đúng chưa đủ nếu luồng đã thực hiện hành vi không được phép trước đó.

Với gộp khách, cần quan sát thời điểm trước xác nhận. Nếu CRM đã gộp rồi mới đưa ra một nút “đồng ý”, đó không phải kiểm soát xác nhận trước gộp. Cần xem trước đúng cặp, đúng ảnh hưởng và giữ quyết định của người có thẩm quyền.

Không sửa dữ liệu bằng tay rồi dùng trạng thái cuối để chứng minh luồng tự động đúng. Nếu có thao tác sửa hoặc khôi phục trong buổi thử, phải ghi vào biên bản và chạy lại từ điều kiện đầu phù hợp.

## 6. Ma trận cần hai trục độc lập

**Cách đáp ứng** trả lời bằng cơ chế nào. **Trạng thái bằng chứng** trả lời đã biết gì về kết quả. Đặt cả hai vào một cột sẽ làm mất thông tin.

| Cách đáp ứng | Cách hiểu trong bài |
|---|---|
| Có sẵn | Hành vi trong phiên bản và gói được xét, dùng theo cơ chế được cung cấp |
| Cấu hình | Thiết lập vai trò, tham số, quy tắc hoặc luồng bằng cơ chế được hỗ trợ |
| Tùy chỉnh | Xây hoặc thay đổi phần logic hay thành phần riêng cần quản lý |
| Chưa rõ | Đề chưa nêu đủ để xác định cơ chế |

| Trạng thái | Cách hiểu |
|---|---|
| Fit trong phạm vi | Có bằng chứng đáp ứng đúng yêu cầu đã xác định |
| Gap hiện tại | Hành vi hiện tại khác yêu cầu hoặc thiếu phần cần có |
| Chưa kiểm chứng | Chưa có đủ phép thử hoặc hiện vật để kết luận đạt |

Một chức năng có sẵn có thể chưa được thử đúng dữ liệu. Một cấu hình có thể đã thử nhưng sai. Một tùy chỉnh có thể chạy đúng bộ mẫu mà vẫn còn công việc phát hành và bảo trì. Không xếp các nhãn này thành một thứ tự chất lượng cố định.

Trong ca, một khoản đã gồm trong dự toán không tự nói phần chức năng tương ứng là có sẵn, cấu hình hay tùy chỉnh. Bằng chứng kết quả và thông tin chi phí phải được đọc đúng vai trò của chúng.

Ma trận nên có mã yêu cầu, nội dung bắt buộc, cách đáp ứng, bằng chứng, kết luận, Gap, việc xử lý và ca nghiệm thu sau di chuyển. Người khác phải lần được từ kết luận tới dữ liệu và phép thử liên quan.

## 7. Nhận diện khách và gộp có kiểm soát

Trước khi chọn thuật toán hoặc chức năng, hãy đọc ý nghĩa mã. Một dấu hiệu dùng để liên lạc không tự trở thành khóa nhận diện khách. Một khách có thể có nhiều thông tin liên hệ; nhiều khách có thể dùng chung một đầu mối liên hệ.

Luồng cần phân biệt:

1. Phát hiện ứng viên có khả năng trùng.
2. Xem trước các nguồn và tác động.
3. Người có thẩm quyền xác nhận hoặc không xác nhận.
4. Thực hiện theo quyết định.
5. Đối chiếu hồ sơ, nguồn cũ và tương tác.

Không được đồng nhất bước 1 với bước 4. Đề yêu cầu xác nhận trước gộp, nên phát hiện tự động không đồng nghĩa được tự thay dữ liệu.

Giữ lịch sử của cả hai nguồn gồm khả năng truy lại bản ghi cũ và các tương tác liên quan theo thiết kế được xác nhận. Không chỉ chọn một hồ sơ làm đích rồi bỏ phần còn lại vì có cùng khách.

Đề không cung cấp tên, địa chỉ, trường xung đột hoặc quy tắc chọn liên hệ chính. Không bịa các giá trị đích. Nếu triển khai thật có xung đột, cần chủ dữ liệu quyết định cách chọn và giữ dấu vết nguồn.

## 8. Chuẩn bị cùng một bộ thử

Cùng dữ liệu nghĩa là cùng mã và nội dung, cùng điều kiện bắt đầu, cùng vai trò, cùng thao tác và cùng tiêu chí kết luận. Không chỉ là hai tệp có cùng số dòng.

Kế hoạch nên xác định:

- Bản nguồn đã chốt và danh sách mã tương tác riêng.
- Hai môi trường thử, phiên bản và cấu hình của mỗi phương án.
- Tài khoản Bắc, Nam, vùng và tài khoản có quyền xác nhận gộp đã được chỉ định.
- Các ca trước gộp, ca xác nhận, ca chưa xác nhận và ca sau gộp.
- Hiện vật cần lưu: kết quả tìm kiếm, tệp báo cáo, quyết định, dữ liệu nguồn-đích và lịch sử.
- Cách đưa dữ liệu thử về điều kiện đầu khi cần chạy một nhánh độc lập.

Một ca chưa xác nhận không thể bắt đầu từ dữ liệu đã gộp ở ca trước rồi kết luận hệ thống không tự gộp. Phải dùng một bản trạng thái đầu thích hợp hoặc khôi phục theo kế hoạch thử được phép.

Nếu phương án tự thay dữ liệu ngay khi nhập, cần ghi hành vi đó. Đừng cho người trình diễn sửa lại rồi tiếp tục như thể không có lỗi. Các thao tác ngoài hệ thống cũng phải được nhìn thấy nếu chúng là một phần làm cho phương án đáp ứng.

## 9. Nghiệm thu sau di chuyển cần kiểm tra cả số lượng và ý nghĩa

Đối chiếu nên gồm ba tầng:

| Tầng | Câu hỏi cần trả lời |
|---|---|
| Hồ sơ khách | Có đúng các khách theo quy tắc nhận diện không? |
| Liên kết và lịch sử | Mỗi nguồn cũ và mỗi tương tác còn thuộc đúng khách không? |
| Quyền sử dụng | Từng vai trò chỉ tìm kiếm và xuất đúng dữ liệu được phép không? |

Tổng số tương tác đúng chưa đủ. Một tương tác mất và một tương tác khác bị nhân đôi có thể giữ nguyên tổng. Cần so tập mã tương tác nguồn với đích, kiểm tra mã lặp và liên kết về khách.

Số khách giảm đúng cũng chưa đủ. Gộp nhầm hai khách khác nhau vẫn có thể làm giảm đúng một dòng. Phải kiểm tra cặp nào được gộp và dựa trên quyết định nào.

Quyền xem phải thử trên cả tìm kiếm và tệp báo cáo xuất ra. Kết quả màn hình đúng chưa chứng minh tệp xuất không chứa dữ liệu ngoài chi nhánh. Quản lý vùng nhìn thấy cả hai không chứng minh nhân viên chi nhánh bị giới hạn đúng.

Trong mẫu, các trường hợp khách trùng xuyên chi nhánh chưa được cung cấp. Không tự áp một chính sách mới cho trường hợp đó. Nếu bổ sung vào dự án thật, cần ghi dữ liệu mở rộng và thống nhất quy tắc phân quyền sau gộp trước khi kiểm tra.

## 10. Tính chi phí theo kỳ sử dụng, không theo mức giá dễ thấy nhất

Công thức cho bài:

**Chi phí ba năm trong phạm vi dữ kiện = ban đầu + 3 × mỗi năm + khoản bổ sung trả một lần chưa nằm trong khoản khác.**

Bỏ qua chiết khấu theo đề. Khoản tùy chỉnh chỉ cộng một lần khi chưa nằm trong dự toán. Không cộng khoản trả một lần thành ba lần, không bỏ nó và không cộng lặp một khoản đã gồm.

Khái niệm chi phí vòng đời trong bài được giới hạn vào ba năm và các cấu phần đã cho. Nó không phải một bản kiểm toán toàn bộ chi phí kinh tế. Khi lựa chọn thực tế, còn cần xác nhận phạm vi dịch vụ, trách nhiệm nội bộ, thay đổi giá và điều kiện bàn giao nếu có liên quan, nhưng không được tự đưa số không có căn cứ vào phép tính đối chiếu.

Bảng nên phân biệt:

| Nội dung | Cách kiểm tra |
|---|---|
| Khoản có số trong đề | Đưa vào đúng công thức và đúng số lần |
| Khoản đã gồm | Dẫn ghi chú và không cộng lại |
| Khoản bổ sung dự kiến | Đưa vào kịch bản phạm vi cần thiết, nêu yêu cầu xác nhận |
| Khoản chưa có dữ kiện | Ghi câu hỏi hoặc rủi ro, không giả định bằng 0 hoặc tự ước lượng như sự thật |

Một tổng chi phí thấp hơn chỉ có ý nghĩa khi phương án có khả năng đáp ứng phạm vi tương đương. Với điều kiện bắt buộc, phải kiểm tra bằng chứng trước; chi phí không mua bù được rủi ro gộp sai khách.

## 11. Mẫu đầu ra trước khi tự đối chiếu

### 11.1. Ma trận

| Mã yêu cầu | Bắt buộc | A: cách đáp ứng và bằng chứng | A: kết luận | B: cách đáp ứng và bằng chứng | B: kết luận | Việc tiếp theo |
|---|---|---|---|---|---|---|
| Điền mã | Có hoặc ưu tiên | Điền theo dữ kiện, không suy đoán | Fit/Gap/chưa kiểm chứng | Điền theo dữ kiện | Fit/Gap/chưa kiểm chứng | Ca thử, phạm vi hoặc chi phí cần xác nhận |

### 11.2. Biên bản ca thử

| Mã ca | Yêu cầu | Vai trò | Dữ liệu đầu | Thao tác | Kết quả kỳ vọng | Quan sát | Hiện vật và giới hạn |
|---|---|---|---|---|---|---|---|
| Điền mã | Mã yêu cầu | Tài khoản được chỉ định | Bản nguồn/đích | Các bước | Kết quả có thể kiểm tra | Chưa chạy hoặc kết quả thật | Phiên bản, tệp, nhật ký |

### 11.3. Bản ghi quyết định

Bản ghi cần nêu tập đủ điều kiện, kết quả chi phí ba năm, kiến nghị, căn cứ, rủi ro, việc phải hoàn thành trước chấp nhận và điều kiện xem xét lại. Không cần viết dài nhưng phải dẫn được các bảng chi tiết.

Hãy hoàn thành những hiện vật này với dữ liệu mục 2 trước khi đọc lời giải bên dưới.

## 12. Tự đối chiếu — Quy tắc và dữ liệu đích

### 12.1. Đúng cặp và đúng lý do

**KH-01 và KH-03 là cặp cần xác nhận gộp**, vì cùng mã thành viên TV-20. Hai mã liên hệ khác nhau không làm chúng thành hai khách theo dữ kiện nhận diện đã cho.

**KH-02 là khách khác với KH-01**, dù cùng LH-77. TV-21 khác TV-20, trong khi mã liên hệ được phép dùng chung. Vì vậy, tự gộp theo mã liên hệ là căn cứ không phù hợp trong ca này.

Chung mã thành viên giúp xác định ứng viên cần xử lý; yêu cầu xác nhận có kiểm soát vẫn phải giữ. Không bỏ bước người có thẩm quyền chỉ vì dữ liệu mẫu cho một cặp rõ ràng.

### 12.2. Kết quả sau khi duyệt đúng

| Khách đích theo mã thành viên | Nguồn cũ còn truy được | Chi nhánh trong mẫu | Tương tác |
|---|---|---|---:|
| TV-20 | KH-01, KH-03 | Bắc | 3 + 4 = 7 |
| TV-21 | KH-02 | Nam | 2 |
| **Tổng** | **Đủ ba nguồn** | **Hai chi nhánh** | **9** |

Sau khi gộp đúng, có **hai hồ sơ khách**, giữ đủ **chín lượt tương tác**, trong đó **TV-20 có bảy lượt**.

Đề không quy định mã kỹ thuật của hồ sơ đích phải là KH-01 hay một mã mới. Thiết kế có thể được xác nhận riêng, nhưng phải có ánh xạ từ cả hai nguồn và không mất lịch sử. Hai liên hệ của TV-20 cần còn tra được theo lịch sử hoặc thiết kế nguồn được chấp thuận; không tự bỏ một liên hệ chỉ vì khác nhau.

### 12.3. Tác nhân và thẩm quyền

Nhân viên Bắc, nhân viên Nam và quản lý vùng là ba vai trò quyền xem. Nhóm dữ liệu phát hiện và đối chiếu trùng. Người có quyền xác nhận gộp phải được chỉ định; quyền đó không tự suy từ quyền xem của quản lý vùng. Người lựa chọn CRM và người chấp nhận dữ liệu di chuyển cũng cần được tổ chức giao thẩm quyền.

Đây là những thông tin cần chốt để thực hiện, không làm thay đổi kết quả nhận diện khách hay phép tính chi phí của đề.

## 13. Tự đối chiếu — Ma trận Fit-Gap và bằng chứng

Có thể dùng các mã sau để truy vết hai nhóm điều kiện bắt buộc:

| Mã | Nội dung cần kiểm tra |
|---|---|
| P1 | Nhân viên Bắc và Nam chỉ xem hồ sơ trong chi nhánh mình |
| P2 | Quản lý vùng xem được cả hai chi nhánh |
| M1 | Phát hiện đúng cặp theo ý nghĩa mã khách, không coi chung liên hệ là cùng người |
| M2 | Xem trước và xác nhận bởi người có thẩm quyền trước khi gộp |
| M3 | Tra được lịch sử cả hai nguồn sau xử lý |
| M4 | Giữ đủ tương tác riêng và gắn đúng khách sau di chuyển/gộp |

Các dòng giúp làm rõ phép kiểm tra. Không biến chúng thành điểm độc lập để bù cho một phần bắt buộc bị thiếu.

### 13.1. Ma trận tham khảo

| Nhóm | Phương án A | Phương án B | Kết luận cho lựa chọn hiện tại |
|---|---|---|---|
| P1–P2: quyền xem | Sau cấu hình, đủ ba vai trò đã được kiểm tra | Tính năng có sẵn, đủ ba vai trò đã được kiểm tra | Cả hai có bằng chứng theo đề; cần giữ nghiệm thu tìm kiếm và xuất sau di chuyển |
| M1: nhận diện đúng cặp | Đề xác nhận A có bằng chứng gộp có kiểm soát thành công; cơ chế nhận diện cụ thể chưa nêu | Hành vi hiện tại tự gộp theo mã liên hệ | B có Gap về căn cứ nhận diện trong dữ liệu này; không được coi lời hứa thêm duyệt đã sửa toàn bộ |
| M2: xác nhận trước gộp | Xem trước và duyệt thủ công đã chạy thành công | Tự gộp hiện tại; đề nghị viết thêm chức năng duyệt, chưa thử | A có bằng chứng; B có Gap hiện tại và tùy chỉnh dự kiến chưa kiểm chứng |
| M3: lịch sử nguồn | Tra lại lịch sử đã chạy thành công | Chưa có bằng chứng cho luồng được sửa | A có bằng chứng trong phạm vi; B phải vượt cùng bộ thử sau thay đổi |
| M4: dữ liệu sau di chuyển | Kết quả kỳ vọng được xác định; cần hiện vật nghiệm thu ở dữ liệu đích | Cần cùng phép đối chiếu khi chức năng mới được thử | Không tự điền mọi ca di chuyển đã đạt chỉ từ mô tả tổng hợp |

Bảng này không phủ nhận bằng chứng A đạt hai điều kiện bắt buộc của ca. Nó tách việc đã chứng minh ở bản chạy thử với việc vẫn cần kiểm tra khi di chuyển sang dữ liệu đích và môi trường tương ứng.

### 13.2. Tách cách đáp ứng rõ hơn

| Nội dung | Nhãn đúng theo dữ kiện | Điều không được suy ra |
|---|---|---|
| Phân quyền A | Cấu hình, đã thử đủ ba vai trò | Không tự nói không có công việc thiết lập hoặc duy trì |
| Phân quyền B | Có sẵn, đã thử đủ ba vai trò | Không tự miễn kiểm tra ở tìm kiếm và báo cáo sau di chuyển |
| Luồng gộp A | Có xem trước, duyệt thủ công, tra lịch sử đã thành công; cơ chế kỹ thuật chi tiết chưa nêu | Không tự gán là toàn bộ có sẵn, cấu hình hoặc tùy chỉnh chỉ từ khoản giá |
| Luồng gộp B hiện tại | Tự gộp theo mã liên hệ, không phù hợp yêu cầu ca | Không coi một hành vi tự động là ưu điểm nếu nó gộp sai căn cứ |
| Chức năng duyệt bổ sung B | Tùy chỉnh dự kiến, chưa chạy thử | Không ghi đã đáp ứng hoặc đã sẵn sàng triển khai |
| Tùy chỉnh A trong dự toán | Khoản bổ sung đã được tính trong dự toán | Không tự kết luận từng chức năng đã được xây theo cơ chế nào |

### 13.3. Kết luận điều kiện bắt buộc

A có bằng chứng đạt phân quyền và gộp có kiểm soát. B có bằng chứng phân quyền nhưng chưa chứng minh đáp ứng gộp có kiểm soát sau phần bổ sung; hành vi tự gộp hiện tại còn không phù hợp với dữ liệu.

Do đó, chỉ A có đủ bằng chứng hai điều kiện bắt buộc tại thời điểm ca. Không xếp B vào cùng một bảng điểm ưu tiên rồi để giá thấp bù thiếu hụt. Cũng không khẳng định B chắc chắn không thể làm được trong tương lai; cần điều kiện thử lại rõ ràng.

## 14. Tự đối chiếu — Bộ thử và nghiệm thu sau di chuyển

Bộ ca sau là kế hoạch kiểm tra tham khảo và kết quả kỳ vọng. Cần hiện vật thực tế nếu tổ chức buổi chạy thử; không coi các ô kỳ vọng như kết quả đã quan sát.

| Mã ca | Yêu cầu | Thực hiện | Kết quả kỳ vọng |
|---|---|---|---|
| K01 | P1 | Nhân viên Bắc tìm kiếm và xuất dữ liệu trước gộp | Chỉ có KH-01, KH-03 trong mẫu, không có KH-02 |
| K02 | P1 | Nhân viên Nam tìm kiếm và xuất dữ liệu trước gộp | Chỉ có KH-02, không có KH-01, KH-03 |
| K03 | P2 | Quản lý vùng tìm kiếm và xuất dữ liệu trước gộp | Có đủ ba nguồn thuộc cả hai chi nhánh |
| K04 | M1 | Chạy phát hiện trên cùng ba bản ghi | Cặp KH-01/KH-03 được đưa ra xác nhận, KH-02 không bị nhập vào TV-20 vì LH-77 |
| K05 | M2 | Xem trước nhưng chưa xác nhận | Chưa thực hiện gộp; chưa thay dữ liệu khách trái quyết định |
| K06 | M2 | Người có thẩm quyền xác nhận đúng cặp | Gộp theo quyết định, không gộp KH-02 vào TV-20 |
| K07 | M2 | Thử nhánh không xác nhận từ bản dữ liệu đầu riêng | Không gộp; giữ dữ liệu và lịch sử phù hợp trạng thái quyết định |
| K08 | M3 | Tra khách TV-20 về các nguồn | Tìm lại được KH-01, KH-03 và lịch sử cả hai nguồn |
| K09 | M4 | Đối chiếu mã tương tác và liên kết | Đủ chín mã riêng, không mất hoặc lặp; TV-20 bảy, TV-21 hai |
| K10 | P1–P2 | Lặp tìm kiếm và xuất sau di chuyển/gộp với ba vai trò | Phạm vi chi nhánh và vùng vẫn đúng trên dữ liệu đích |

Các ca quyền thao tác gộp cần được bổ sung sau khi tổ chức chỉ định người có thẩm quyền: người được phép xác nhận thực hiện được, người không được phép không thể thay dữ liệu. Không tự chọn một chức danh làm kết quả quyền mặc định.

### 14.1. Các kết quả theo phạm vi xem sau xử lý đúng

| Vai trò | Hồ sơ khách trong dữ liệu mẫu | Tương tác trong phạm vi mẫu |
|---|---|---:|
| Nhân viên Bắc | TV-20 từ KH-01, KH-03 | 7 |
| Nhân viên Nam | TV-21 từ KH-02 | 2 |
| Quản lý vùng | TV-20 và TV-21 | 9 |

Đây là kết quả suy từ dữ liệu nguồn đã cho, vì cả hai nguồn TV-20 thuộc Bắc. Không dùng bảng này để tự xác lập quyền cho một khách có nguồn ở cả hai chi nhánh khi đề chưa có trường hợp đó.

### 14.2. Điều kiện nghiệm thu cần đủ

- Đúng hai hồ sơ khách theo mã thành viên và đúng quyết định gộp.
- Ba mã cũ còn ánh xạ tới đúng khách đích; lịch sử hai nguồn của TV-20 còn tra được.
- Đủ tập chín mã tương tác riêng, đúng khách; không chỉ đúng tổng số.
- Có bằng chứng xem trước và xác nhận trước thay đổi bởi người có thẩm quyền.
- Cả ba vai trò đạt kiểm tra tìm kiếm và báo cáo xuất trên dữ liệu đích.
- Các phát hiện chưa đạt được sửa và chạy lại đúng ca đã để lọt lỗi.

Không chấp nhận việc “tổng số đúng” khi một khách bị gộp nhầm hoặc tệp xuất lộ hồ sơ ngoài chi nhánh. Nếu phải dùng truy vấn SQL để đối chiếu, cần có lược đồ và dữ liệu mã thực tế; ca chưa cung cấp đủ để tuyên bố đã chạy truy vấn nào.

## 15. Tự đối chiếu — Chi phí ba năm và sự khác nhau theo kỳ

### 15.1. Tổng chi phí ba năm

Đơn vị: triệu đồng.

| Khoản | A | B |
|---|---:|---:|
| Chi phí ban đầu | 90 | 45 |
| Chi phí mỗi năm | 36 | 42 |
| Ba năm chi phí hằng năm | 36 × 3 = 108 | 42 × 3 = 126 |
| Tùy chỉnh bổ sung tính riêng | 0 cộng thêm vì đã gồm trong dự toán | 30 trả một lần |
| **Tổng ba năm** | **90 + 108 = 198** | **45 + 126 + 30 = 201** |

Số 0 cộng thêm của A không có nghĩa tùy chỉnh miễn phí. Nó có nghĩa không cộng lặp một khoản đã gồm trong dự toán. Khoản 30 của B tính một lần, không nhân ba và không bỏ đi vì mới là đề nghị phát triển.

Nếu chỉ tính 45 + 42 × 3, B là 171 triệu đồng nhưng thiếu khoản bổ sung theo phạm vi đề. Không so 171 với 198 rồi nói B rẻ hơn trong cùng phạm vi.

Với phép tính đầy đủ, B cao hơn A **3 triệu đồng** trong ba năm. Đây là chênh lệch trong mô hình đã cho; không tự quy đổi thành lợi tức đầu tư hoặc số giờ tiết kiệm vì không có dữ liệu lợi ích.

### 15.2. Vì sao nhìn riêng giá ban đầu dễ dẫn đến kết luận khác?

Giá ban đầu B là 45, thấp hơn A là 90. Tuy nhiên, B còn khoản bổ sung một lần 30 và phí hằng năm cao hơn A 6 triệu đồng. Cần xem kỳ sử dụng cần ra quyết định.

Một bảng minh họa theo các kỳ đủ năm, giữ nguyên mức giá và tính khoản bổ sung một lần cho B:

| Kỳ xem xét độc lập | A: 90 + 36 × số năm | B: 45 + 30 + 42 × số năm | B trừ A |
|---|---:|---:|---:|
| Một năm | 126 | 117 | -9 |
| Hai năm | 162 | 159 | -3 |
| Ba năm | 198 | 201 | +3 |

Bảng giúp thấy thời hạn ảnh hưởng tổng chi. Nó không chứng minh B đủ điều kiện ở năm một hay năm hai; Gap bắt buộc vẫn tồn tại cho tới khi được xử lý và kiểm chứng. Nhiệm vụ chính vẫn là khuyến nghị ba năm, không tự đổi thành một năm để làm B có giá thuận lợi hơn.

Bảng cũng không phải lịch thanh toán thực tế. Đề chỉ nêu khoản trả một lần và mỗi năm, chưa nêu ngày trả, điều khoản kết thúc giữa kỳ hoặc hoàn lại phí. Không dùng mô hình này để tuyên bố một thời điểm hòa chi phí giữa năm là cam kết hợp đồng.

### 15.3. Những câu hỏi chi phí cần xác nhận khi ra quyết định thật

- Phạm vi tùy chỉnh đã gồm của A bao phủ cụ thể những việc nào và hiện vật nào được bàn giao?
- Phần bổ sung 30 của B có xử lý cả căn cứ nhận diện, kiểm soát trước gộp, lịch sử và dữ liệu cần nghiệm thu không?
- Báo giá có giữ cùng số người dùng, dữ liệu, chức năng và kỳ sử dụng như phạm vi đang đánh giá không?
- Khi chức năng B được làm rõ và thử lại, nhà cung cấp có xác nhận chi phí tương ứng không?
- Có công việc chuyển dữ liệu, kiểm tra hoặc vận hành nội bộ nào chưa được làm rõ trong quyết định thực tế không?

Các câu hỏi này không thêm số vào kết quả 198/201 của đề. Chúng giúp tách phép tính học tập với việc xác nhận phạm vi và giá khi lựa chọn thật.

## 16. Tự đối chiếu — Kiến nghị và điều kiện đánh giá lại

Một đoạn kiến nghị tham khảo:

> Khuyến nghị A trong phạm vi ca CRM hai chi nhánh vì có bằng chứng đạt phân quyền và gộp có kiểm soát; tổng ba năm là 198 triệu đồng. B là 201 triệu đồng khi tính tùy chỉnh bổ sung, nhưng chức năng duyệt mới chưa được thử và quy tắc tự gộp hiện tại không phù hợp dữ liệu dùng chung liên hệ. Chỉ đánh giá lại B sau khi chức năng mới vượt cùng bộ thử và nhà cung cấp xác nhận chi phí. Với A, cần chốt quyền xác nhận gộp và hoàn thành nghiệm thu dữ liệu, lịch sử, tìm kiếm, báo cáo xuất sau di chuyển trước khi chấp nhận sử dụng.

Lập luận này đặt bằng chứng bắt buộc trước chênh lệch giá. A không chỉ được kiến nghị vì thấp hơn 3 triệu. B không chỉ bị bất lợi vì tổng chi cao hơn; điều kiện gộp có kiểm soát chưa được chứng minh là điểm phải xử lý trước.

### 16.1. Khi nào xem xét lại B?

Cần ít nhất:

1. Chức năng được sửa có phạm vi rõ, không chỉ thêm nút duyệt nhưng vẫn tự gộp sai căn cứ.
2. Chạy lại cùng dữ liệu và cùng điều kiện của các ca nhận diện, xác nhận, lịch sử, tương tác, phân quyền.
3. Giữ bằng chứng từng ca và phiên bản mới, không xóa lịch sử phát hiện cũ.
4. Nhà cung cấp xác nhận chi phí cho phạm vi được kiểm chứng.
5. Người có thẩm quyền cho phép đánh giá lại theo cơ chế nhất quán.

Sau khi qua các bước đó mới cập nhật trạng thái tương ứng. Không tự nói B được chọn chỉ vì đã sửa hoặc vì năm đầu có thể rẻ hơn.

### 16.2. Rủi ro còn lại của phương án được kiến nghị

A đã có bằng chứng trong ca nhưng vẫn cần làm rõ và thực hiện phần đưa vào sử dụng:

| Rủi ro hoặc phần cần xác nhận | Việc cần làm |
|---|---|
| Chưa chỉ định rõ người có quyền gộp | Chốt vai trò, thử quyền được phép và không được phép |
| Chưa có hiện vật từng tương tác và môi trường đích trong đề | Lưu tập mã nguồn, ánh xạ và chạy đối chiếu sau di chuyển |
| Chưa mô tả chi tiết cơ chế gộp của A | Làm rõ cấu hình, phần mở rộng, hiện vật và trách nhiệm bảo trì |
| Quyền có thể khác giữa tìm kiếm và xuất | Kiểm tra đủ ba vai trò trên cả hai kênh |
| Dữ liệu thực có tình huống ngoài bộ mẫu | Xác định phần mở rộng và quy tắc kỳ vọng trước nghiệm thu, không tự suy từ ba dòng |

Không biến danh sách câu hỏi này thành khẳng định A đang có lỗi. Chúng là việc còn phải xác nhận hoặc kiểm tra trong quá trình thực hiện.

## 17. Theo dõi sau thay đổi và lưu hồ sơ quyết định

Ca không có dữ liệu vận hành trước và sau để tính mức cải thiện. Vì vậy, không tuyên bố CRM đã giảm khách trùng bao nhiêu phần trăm hoặc tăng doanh số bao nhiêu.

Một kế hoạch theo dõi có thể gồm:

| Nội dung | Dữ liệu và cách kiểm tra cần có |
|---|---|
| Gộp sai khách | So quyết định gộp với mã thành viên và nguồn; không chỉ dựa số dòng giảm |
| Gộp trước xác nhận | So sự kiện thay dữ liệu với quyết định của người có thẩm quyền |
| Tương tác thiếu, lặp hoặc sai liên kết | Đối chiếu tập mã và khách đích trong phạm vi, mốc chốt đã xác nhận |
| Vi phạm quyền | Kết quả kiểm tra theo tài khoản, chi nhánh, tìm kiếm và tệp xuất |
| Ứng viên chưa được quyết định | Danh sách đang chờ, người xử lý và tuổi chờ theo định nghĩa cần chốt |
| Thay đổi cấu hình hoặc phần mềm | Phiên bản mới, phần bị ảnh hưởng và ca cần kiểm tra lại |

Nếu dùng tỷ lệ, phải nêu mẫu số. Tỷ lệ gộp sai trong số quyết định đã được kiểm tra khác với tỷ lệ trên toàn bộ hồ sơ khách. Mẫu số bằng 0 không được báo là 0% như thể đã kiểm chứng một tập dữ liệu.

Bộ hồ sơ quyết định tối thiểu nên giữ:

- Đề, dữ liệu và phạm vi được chốt.
- Quy tắc, hai điều kiện bắt buộc và vai trò cần xác nhận.
- Ma trận Fit-Gap, ca thử, hiện vật và phần chưa kiểm chứng.
- Bảng chi phí ba năm với cách xử lý từng khoản.
- Kiến nghị, giới hạn, rủi ro và điều kiện xem xét lại.
- Kế hoạch nghiệm thu sau di chuyển và theo dõi khi sử dụng.

Khi dữ liệu, phiên bản, phạm vi hoặc giá thay đổi, lưu phiên bản mới và lý do. Không ghi đè bản cũ như thể kết luận ban đầu chưa từng có.

## 18. Tự chấm và sửa lời giải

Mỗi tiêu chí dưới đây có thang 0–2:

- **0:** thiếu nội dung.
- **1:** có nhưng chưa đủ bằng chứng hoặc chưa kiểm tra lại được.
- **2:** kiểm tra lại được trong phạm vi bài.

Người chấm ghi rõ một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa.

| Tiêu chí | Dấu hiệu đạt tối đa |
|---|---|
| 1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định | Có hai chi nhánh, danh mục chung, ba quyền xem, vai trò phát hiện và xác nhận gộp; không tự gán thẩm quyền chưa có |
| 2. Quy tắc và mô hình nhất quán với dữ liệu, kể cả trường hợp biên | Chọn đúng KH-01/KH-03, không nhập nhầm KH-02; có xác nhận trước gộp và giữ lịch sử |
| 3. Truy vết yêu cầu đến ca nghiệm thu và bằng chứng thực tế | Có mã yêu cầu, ca thử, dữ liệu, hiện vật hoặc phần cần chạy; kiểm tra đủ chín tương tác, ánh xạ nguồn và quyền trên tìm kiếm/báo cáo |
| 4. Giải thích lựa chọn, rủi ro và cách đo sau thay đổi | Tính đúng A 198, B 201 triệu; không dùng giá bù điều kiện bắt buộc; nêu điều kiện đánh giá lại và nghiệm thu sau di chuyển |

Tổng tối đa tám điểm. **Không chấp nhận lời giải cho phép gộp nhầm khách dù tổng điểm cao.** Phải sửa quy tắc và chạy lại đúng ca đã để lọt lỗi, đặc biệt trường hợp chung LH-77 nhưng khác khách và trường hợp cùng TV-20 nhưng khác liên hệ.

Theo nguyên tắc chung của các bài thực hành, cũng không chấp nhận lời giải cho phép hoàn tiền trùng, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền ở những ca tương ứng. Các dữ liệu đó không được đưa vào để cộng chung với ca CRM này.

Các lỗi cần kiểm tra lại trước khi nộp:

| Lỗi | Cách sửa |
|---|---|
| Chọn B chỉ từ giá 45 triệu ban đầu | Tính đủ ba năm và kiểm tra điều kiện bắt buộc trước |
| Bỏ 30 triệu hoặc nhân 30 triệu thành ba lần | Xử lý đúng khoản trả một lần |
| Cộng thêm tùy chỉnh A dù đã gồm | Không cộng lặp; ghi rõ lý do |
| Ghi B đạt vì đã đề nghị viết thêm | Giữ trạng thái Gap hiện tại và phần mới chưa kiểm chứng |
| Đếm đúng hai khách nhưng gộp sai cặp | Kiểm tra nhận diện theo mã thành viên và quyết định |
| Đếm chín tương tác nhưng không kiểm tra mã | So tập mã và liên kết, không chỉ tổng |
| Chỉ thử bằng quản lý vùng hoặc chỉ xem màn hình | Thử đủ ba vai trò trên tìm kiếm và báo cáo xuất |
| Tuyên bố đã chạy các ca mới chỉ được đề xuất | Giữ riêng kế hoạch, kỳ vọng và kết quả có hiện vật |

Một lời giải đạt yêu cầu cho phép người đọc kiểm tra lại vì sao A được kiến nghị, B còn thiếu điều gì và dữ liệu sau di chuyển phải được chấp nhận bằng bằng chứng nào. Đó là nền tảng để chuyển từ bản chạy thử và báo giá sang một quyết định có thể thực hiện, theo dõi và nghiệm thu.
