# Giữ giao diện dễ truy cập và dùng được cho nhiều nhóm kỹ năng

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, yêu cầu tài nguyên và triển khai phần mềm qua những lộ trình chuẩn. Developer portal thường là điểm tiếp xúc chính để người dùng khám phá service catalog, chọn template, nhập thông tin, theo dõi yêu cầu và tìm hướng dẫn. Nếu giao diện khó hiểu, khó điều hướng hoặc chỉ phù hợp với người đã quen nền tảng, người dùng sẽ quay lại hỏi trực tiếp nhóm vận hành. Khi đó, khả năng tự phục vụ tồn tại về mặt kỹ thuật nhưng chưa tạo ra trải nghiệm tự phục vụ thực sự.

Một giao diện tốt cần hỗ trợ nhiều mức kỹ năng, nhiều cách tiếp cận và nhiều hoàn cảnh sử dụng. Người mới cần hiểu thuật ngữ, biết phải bắt đầu từ đâu và nhận được hướng dẫn khi gặp lỗi. Người có kinh nghiệm cần tìm nhanh chức năng, tái sử dụng cấu hình và thực hiện tác vụ lặp lại hiệu quả. Người dùng công nghệ hỗ trợ cần có thể điều hướng bằng bàn phím, trình đọc màn hình và các thiết lập hiển thị phù hợp. Các nhóm này có thể dùng chung một sản phẩm nếu giao diện có cấu trúc nhất quán, thông tin rõ ràng và cho phép chọn mức chi tiết phù hợp.

## 1. Hiểu các nhóm người dùng và bối cảnh sử dụng

Không nên thiết kế portal dựa trên giả định rằng mọi lập trình viên có cùng kiến thức về hạ tầng, cùng quyền truy cập hoặc cùng mục tiêu. Một người mới vào tổ chức có thể hiểu ngôn ngữ lập trình nhưng chưa biết quy ước đặt tên, môi trường hay quy trình bảo mật nội bộ. Một kỹ sư nền tảng có thể cần thao tác nhanh với nhiều dịch vụ và muốn dùng API hoặc CLI. Một trưởng nhóm có thể quan tâm đến quyền sở hữu, chi phí và trạng thái triển khai. Người dùng công nghệ hỗ trợ có thể cần điều hướng hoàn toàn bằng bàn phím.

Trước khi thiết kế, hãy xác định các nhóm và công việc thường gặp:

| Nhóm người dùng | Nhu cầu phổ biến | Trở ngại giao diện cần giảm |
|---|---|---|
| Lập trình viên mới | Tìm hướng dẫn, chọn template, tạo dịch vụ đầu tiên | Thuật ngữ nội bộ, thiếu ngữ cảnh, không biết bước tiếp theo |
| Lập trình viên đã quen nền tảng | Tạo và cập nhật nhiều dịch vụ, theo dõi yêu cầu | Quá nhiều bước lặp lại, tìm kiếm kém, thiếu khả năng tái sử dụng |
| Người phụ trách dịch vụ | Quản lý ownership, môi trường, tài nguyên và trạng thái | Thông tin phân tán, không rõ trách nhiệm và liên kết vận hành |
| Nhóm vận hành hoặc nền tảng | Hỗ trợ người dùng, quản lý template và xử lý lỗi | Thiếu mã yêu cầu, thiếu ngữ cảnh và khó truy vết lịch sử |
| Người dùng công nghệ hỗ trợ | Hoàn thành cùng tác vụ bằng bàn phím hoặc trình đọc màn hình | Điều khiển không có nhãn, thứ tự focus sai, thông báo trạng thái không được đọc |

Hãy phỏng vấn người dùng trong từng nhóm và quan sát họ thực hiện công việc thật. Hỏi họ đang cố hoàn thành điều gì, thông tin nào họ không hiểu, ở đâu họ phải nhờ trợ giúp và cách họ biết công việc đã hoàn tất. Những quan sát này có giá trị hơn việc chỉ hỏi người dùng thích màu sắc hoặc bố cục nào.

## 2. Tổ chức điều hướng theo công việc của lập trình viên

Người dùng thường nghĩ theo công việc cần làm, chẳng hạn “tạo một dịch vụ”, “tìm database được hỗ trợ” hoặc “xem lần triển khai gần nhất”. Họ không nhất thiết biết tên nhóm nội bộ sở hữu từng hệ thống. Vì vậy, cấu trúc điều hướng nên phản ánh mục tiêu và hành trình phổ biến.

Một cấu trúc portal tham khảo:

| Khu vực | Nội dung | Câu hỏi người dùng có thể trả lời |
|---|---|---|
| Trang chủ | Hành động phổ biến, yêu cầu gần đây, thông báo quan trọng | Tôi có thể bắt đầu từ đâu? |
| Service catalog | Dịch vụ, chủ sở hữu, tài liệu, API và phụ thuộc | Dịch vụ này là gì và ai phụ trách? |
| Tạo mới | Template và lộ trình được hỗ trợ | Tôi cần chọn mẫu nào để bắt đầu? |
| Tài nguyên | Cơ sở dữ liệu, storage, môi trường và quota | Tôi có thể yêu cầu tài nguyên nào? |
| Triển khai | Pipeline, môi trường, lịch sử phát hành và trạng thái | Phiên bản của tôi đang ở đâu? |
| Yêu cầu của tôi | Yêu cầu đang chạy, đã hoàn tất hoặc cần hành động | Yêu cầu đã được xử lý đến bước nào? |
| Hướng dẫn và hỗ trợ | Tài liệu, câu hỏi thường gặp và kênh hỗ trợ | Tôi tìm trợ giúp ở đâu? |

Tên mục điều hướng nên dùng từ quen thuộc và nhất quán. Nếu tổ chức sử dụng một thuật ngữ nội bộ như “golden path”, cần giải thích ngắn gọn lần đầu xuất hiện, chẳng hạn “Lộ trình chuẩn (golden path) là cách được khuyến nghị để tạo và vận hành một loại dịch vụ”. Không nên buộc người dùng phải hiểu cấu trúc đội ngũ nội bộ mới tìm được chức năng.

Điều hướng chính nên ổn định giữa các trang. Người dùng cần nhận biết vị trí hiện tại, quay lại được trang trước và tìm thấy các thao tác thường dùng mà không phải ghi nhớ một chuỗi đường dẫn. Breadcrumb có ích với cấu trúc nhiều tầng; thanh tìm kiếm có ích khi catalog có nhiều mục; bộ lọc nên dùng tên và giá trị dễ hiểu.

## 3. Thiết kế cho nhiều mức kỹ năng bằng progressive disclosure

Progressive disclosure là cách hiển thị thông tin theo nhu cầu: trước tiên đưa ra những lựa chọn cần thiết để hoàn thành công việc phổ biến, sau đó cho phép mở phần cấu hình nâng cao khi người dùng cần. Cách này giúp người mới không bị choáng bởi quá nhiều trường, đồng thời người có kinh nghiệm vẫn tiếp cận được tùy chọn chuyên sâu.

Ví dụ, biểu mẫu tạo dịch vụ có thể chia thành các phần:

1. **Thông tin cơ bản:** tên dịch vụ, mô tả, nhóm sở hữu và template.
2. **Môi trường:** môi trường phát triển cần tạo và mức tài nguyên phù hợp.
3. **Cấu hình nâng cao:** biến môi trường, kết nối, chính sách triển khai hoặc tùy chọn đặc thù.
4. **Xem lại:** tóm tắt lựa chọn, quyền, chi phí ước tính nếu có và điều kiện cần xác nhận.

Các giá trị mặc định có thể giúp người mới bắt đầu nhanh hơn, nhưng phải hiển thị để người dùng biết nền tảng sẽ tạo ra cấu hình nào. Tùy chọn nâng cao không được che giấu yêu cầu bảo mật, chi phí hoặc giới hạn quan trọng. Nếu một trường bắt buộc vì policy, hãy giải thích lý do và cho biết cách đáp ứng.

Không nên dùng “chế độ người mới” và “chế độ chuyên gia” như hai sản phẩm tách biệt nếu chỉ khác nhau ở lượng thông tin hiển thị. Hãy xây một cấu trúc chung có mức chi tiết linh hoạt. Ví dụ, người dùng có thể bắt đầu với template được khuyến nghị, rồi mở phần cấu hình nâng cao khi có nhu cầu cụ thể.

## 4. Giúp người dùng chọn đúng template và lộ trình

Service catalog và template catalog thường là nơi người dùng phải đưa ra quyết định đầu tiên. Danh sách chỉ có tên kỹ thuật như `service-a`, `web-v2` hoặc `standard-stack` không đủ để người dùng hiểu lựa chọn nào phù hợp.

Mỗi template nên có mô tả ngắn gọn và thông tin so sánh:

- Loại ứng dụng hoặc tình huống phù hợp.
- Thành phần được tạo, chẳng hạn repository, pipeline, manifest và môi trường.
- Ngôn ngữ, runtime hoặc framework được hỗ trợ.
- Nhóm hoặc kênh hỗ trợ và người sở hữu template.
- Phiên bản, trạng thái hỗ trợ và ngày cập nhật.
- Yêu cầu quyền, môi trường, chi phí hoặc giới hạn có liên quan.
- Liên kết đến hướng dẫn và ví dụ.

Tìm kiếm nên hỗ trợ tên thường dùng, tên kỹ thuật và từ đồng nghĩa. Bộ lọc theo loại dịch vụ, ngôn ngữ, môi trường hoặc trạng thái hỗ trợ giúp thu hẹp kết quả. Nếu không tìm thấy kết quả, giao diện nên gợi ý cách thay đổi từ khóa hoặc đường dẫn yêu cầu hỗ trợ; không nên chỉ hiện một trang trống.

Nhãn “Được khuyến nghị” hoặc “Đang hỗ trợ” cần có ý nghĩa rõ ràng. Không dùng nhãn gây hiểu nhầm rằng một template đã được kiểm tra bảo mật hoặc phù hợp với mọi loại ứng dụng nếu điều đó chưa được xác minh. Trạng thái ngừng hỗ trợ cần đi kèm thông tin phiên bản thay thế và thời hạn chuyển đổi nếu có.

## 5. Viết biểu mẫu rõ ràng và giảm lỗi đầu vào

Biểu mẫu self-service là hợp đồng giữa người dùng và nền tảng. Mỗi trường cần có nhãn, mô tả khi cần, định dạng mong đợi và trạng thái bắt buộc hoặc tùy chọn. Đừng dùng placeholder thay cho nhãn vì nội dung placeholder biến mất khi người dùng nhập dữ liệu và có thể không được công nghệ hỗ trợ đọc như một nhãn.

Ví dụ, thay vì chỉ hiển thị trường `ownerTeam`, giao diện có thể dùng:

```text
Nhóm sở hữu dịch vụ *
Chọn nhóm chịu trách nhiệm vận hành và nhận thông báo khi dịch vụ gặp sự cố.
[ Chọn một nhóm                         v ]
```

Các nguyên tắc quan trọng:

- Đặt nhãn gần trường nhập và dùng ngôn ngữ nhất quán.
- Đánh dấu trường bắt buộc rõ ràng và giải thích điều kiện nếu không hiển nhiên.
- Chỉ yêu cầu dữ liệu người dùng thực sự cần quyết định; tự điền dữ liệu đã biết từ danh tính hoặc ngữ cảnh khi phù hợp.
- Cung cấp ví dụ định dạng, giới hạn độ dài và giá trị cho phép trước khi gửi.
- Giữ lại dữ liệu hợp lệ khi có lỗi để người dùng không phải nhập lại toàn bộ.
- Với biểu mẫu dài, chia thành các bước có tiêu đề và cho biết tiến độ.
- Trước hành động có tác động lớn, hiển thị tóm tắt để người dùng kiểm tra.

Kiểm tra đầu vào nên diễn ra gần trường liên quan và có thông báo cụ thể. “Yêu cầu không hợp lệ” không đủ hữu ích. Hãy nêu trường nào sai, lý do và cách sửa, ví dụ “Tên dịch vụ chỉ được dùng chữ thường, số và dấu gạch nối; không bắt đầu hoặc kết thúc bằng dấu gạch nối”. Các lỗi phụ thuộc vào trạng thái máy chủ như tên đã tồn tại hoặc quota thay đổi cần được kiểm tra lại khi gửi.

## 6. Cung cấp hướng dẫn đúng thời điểm

Người mới cần học quy ước và khái niệm nội bộ, nhưng không nên phải rời hành trình để đọc một tài liệu dài mới hiểu từng trường. Hướng dẫn ngắn ngay cạnh lựa chọn sẽ giúp người dùng ra quyết định khi thông tin còn liên quan.

Có thể sử dụng:

- Mô tả một câu dưới tiêu đề hoặc trường nhập.
- Ví dụ giá trị hợp lệ và liên kết đến hướng dẫn chi tiết.
- Giải thích thuật ngữ bằng tooltip hoặc phần trợ giúp có thể mở bằng bàn phím.
- Checklist trước khi bắt đầu hành trình.
- Bản xem trước kết quả sẽ được tạo.
- Hướng dẫn xử lý lỗi gắn với chính lỗi vừa xuất hiện.

Hướng dẫn cần phân biệt nội dung bắt buộc và nội dung tham khảo. Ví dụ, nếu người dùng phải có quyền trong một nhóm trước khi tạo dịch vụ, hãy nói rõ cách kiểm tra hoặc yêu cầu quyền. Nếu một giá trị chỉ là khuyến nghị, hãy nói đó là khuyến nghị và giải thích lợi ích.

Tài liệu chi tiết nên có chủ sở hữu, phiên bản và liên kết từ nơi người dùng cần đến. Một portal với hướng dẫn lỗi thời hoặc link hỏng làm giảm niềm tin, ngay cả khi biểu mẫu và API hoạt động đúng.

## 7. Thiết kế phản hồi, trạng thái và thông báo lỗi dễ hiểu

Nhiều hành trình IDP chạy bất đồng bộ. Sau khi gửi yêu cầu, người dùng cần biết nền tảng đã tiếp nhận hay chưa, đang thực hiện bước nào, có cần họ hành động hay không và khi nào có thể tiếp tục. Trạng thái như `accepted`, `validating`, `provisioning`, `ready`, `rejected` hoặc `failed` nên được diễn giải bằng ngôn ngữ người dùng.

| Trạng thái hệ thống | Cách diễn đạt trên giao diện | Thông tin nên cung cấp |
|---|---|---|
| `accepted` | Đã tiếp nhận yêu cầu | Mã yêu cầu và thời điểm gửi |
| `validating` | Đang kiểm tra thông tin và quyền | Bước đang thực hiện |
| `provisioning` | Đang tạo dịch vụ và tài nguyên | Các bước đã hoàn tất và bước đang chạy |
| `ready` | Dịch vụ đã sẵn sàng | Liên kết repository, catalog, môi trường và tài liệu |
| `rejected` | Yêu cầu chưa đáp ứng điều kiện | Lý do, quy tắc liên quan và cách khắc phục |
| `failed` | Có lỗi khi thực hiện yêu cầu | Bước lỗi, mã theo dõi, phần việc đã hoàn tất và hướng tiếp theo |

Thông báo lỗi nên dùng ngôn ngữ bình tĩnh, mô tả hành động người dùng có thể thực hiện và tránh đổ lỗi. Nếu lỗi cần nhóm nền tảng xử lý, cung cấp request ID và nút hoặc liên kết để gửi thông tin hỗ trợ. Không hiển thị stack trace, token, secret hoặc chi tiết hạ tầng nhạy cảm trong giao diện người dùng.

Với thao tác dài, không chỉ dùng spinner vô thời hạn. Hãy hiển thị trạng thái có ý nghĩa, thời điểm cập nhật gần nhất và khả năng rời trang mà không mất yêu cầu. Nếu có thể hủy, cần nêu rõ thao tác hủy ảnh hưởng thế nào đến tài nguyên đã tạo. Nếu người dùng cần phê duyệt hoặc bổ sung thông tin, trạng thái phải chỉ ra ai cần làm gì.

## 8. Bảo đảm khả năng tiếp cận cho nhiều cách tương tác

Khả năng tiếp cận (accessibility) giúp người dùng có thể hoàn thành tác vụ với nhiều cách tương tác và điều kiện hiển thị khác nhau. Đây là một phần của chất lượng giao diện, không phải bước trang trí cuối cùng.

Những điểm cần kiểm tra:

- **Bàn phím:** mọi thao tác chính có thể thực hiện bằng bàn phím; thứ tự focus hợp lý; focus luôn nhìn thấy; không có bẫy bàn phím.
- **Trình đọc màn hình:** nút, trường nhập, menu, trạng thái và thông báo có tên và vai trò phù hợp; thay đổi trạng thái quan trọng được thông báo.
- **Nhãn và lỗi:** trường có label được liên kết đúng; lỗi được liên kết với trường và không chỉ biểu thị bằng màu.
- **Màu sắc và độ tương phản:** văn bản, biểu tượng và trạng thái đủ tương phản; không dùng màu sắc làm cách duy nhất truyền đạt ý nghĩa.
- **Phóng to và bố cục:** nội dung vẫn đọc và thao tác được khi phóng to; không bắt buộc cuộn ngang cho nội dung thông thường trên màn hình nhỏ.
- **Chuyển động:** tránh chuyển động gây khó chịu; hỗ trợ tùy chọn giảm chuyển động của hệ điều hành.
- **Nội dung:** heading theo thứ bậc, liên kết có tên mô tả, hình ảnh có văn bản thay thế khi cần.

Có thể dùng WCAG 2.2 mức AA làm mục tiêu tham chiếu cho nhiều giao diện web. Ví dụ, văn bản thông thường thường cần tỷ lệ tương phản ít nhất 4,5:1; văn bản lớn có ngưỡng 3:1. Thành phần giao diện và trạng thái trực quan quan trọng cũng cần được đánh giá về tương phản phi văn bản. Các con số này là một phần của tiêu chuẩn; cần kiểm tra toàn bộ tiêu chí áp dụng thay vì coi đạt tương phản là đủ.

Kiểm thử tự động có thể phát hiện một số lỗi như thiếu tên accessible hoặc tương phản thấp, nhưng không thay thế được kiểm thử thủ công bằng bàn phím và trình đọc màn hình. Nên mời người dùng có nhu cầu tiếp cận khác nhau tham gia thử nghiệm các hành trình quan trọng.

## 9. Hỗ trợ các thiết bị, môi trường và ngôn ngữ khác nhau

Lập trình viên có thể truy cập portal từ màn hình lớn, laptop, máy tính bảng hoặc môi trường mạng hạn chế. Giao diện cần thích ứng với kích thước màn hình, giữ nội dung và thao tác chính dễ tìm. Bảng dữ liệu rộng có thể cần chế độ xem thay thế hoặc cuộn có kiểm soát; thao tác quan trọng không nên chỉ xuất hiện khi rê chuột.

Trong tổ chức có người dùng ở nhiều khu vực hoặc trình độ ngôn ngữ khác nhau, cần thống nhất cách trình bày thuật ngữ. Nếu portal dùng tiếng Việt, có thể giữ tên kỹ thuật phổ biến như API, pipeline hoặc repository nhưng nên giải thích khi chúng ảnh hưởng đến quyết định của người dùng. Ngày giờ, múi giờ, số lượng và đơn vị tài nguyên phải hiển thị nhất quán. Tránh trộn nhiều cách dịch cho cùng một khái niệm trong menu, biểu mẫu và thông báo lỗi.

Các thông báo không nên phụ thuộc vào văn bản được ghép cứng trong mã giao diện. Dùng hệ thống quản lý nội dung hoặc cơ chế quốc tế hóa để dịch chuỗi, định dạng ngày giờ và xử lý số nhiều. Khi nội dung thay đổi, cần kiểm tra lại độ dài nhãn để tránh vỡ bố cục.

## 10. Duy trì các cách sử dụng thay thế có hợp đồng nhất quán

Portal là một điểm truy cập hữu ích, nhưng người dùng có kinh nghiệm hoặc nhóm tự động hóa có thể muốn dùng API, CLI hoặc pipeline. Những cách này nên thực hiện cùng một hành động và tuân theo cùng quy tắc quyền, validation và policy.

Ví dụ, một hành động tạo dịch vụ có thể được cung cấp qua portal và API. Cả hai nên dùng cùng schema, cùng định nghĩa trạng thái và cùng mã lỗi có thể xử lý. CLI có thể giúp người dùng lặp lại thao tác hoặc tích hợp vào workflow cá nhân, nhưng cần tài liệu, phiên bản và thông báo khi API thay đổi.

Không nên xem API hoặc CLI là đường vòng để bỏ qua kiểm tra của portal. Mọi điểm vào cần được xác thực và áp dụng policy ở phía máy chủ. Khi một hành động chỉ hỗ trợ qua một kênh, cần công bố rõ để người dùng không kỳ vọng các kênh khác có cùng khả năng.

## 11. Ví dụ: cải thiện hành trình tạo dịch vụ cho người mới và người có kinh nghiệm

Giả sử portal có hành động tạo dịch vụ web. Phiên bản đầu yêu cầu người dùng tự nhập tên template, loại runtime, cấu hình pipeline, môi trường, namespace, profile tài nguyên và một số biến cấu hình mà không giải thích. Người mới thường chọn sai hoặc mở ticket hỏi nhóm nền tảng. Người có kinh nghiệm phải điền lại nhiều trường giống nhau cho mỗi dịch vụ.

Một thiết kế cải tiến có thể:

1. Hiển thị các template theo mục đích, ví dụ “API web”, “worker nền” hoặc “ứng dụng giao diện”, kèm mô tả và phiên bản được hỗ trợ.
2. Hỏi các trường cơ bản như tên dịch vụ, mô tả và nhóm sở hữu; tự điền thông tin người yêu cầu từ danh tính đã xác thực.
3. Cung cấp giá trị mặc định có giải thích cho runtime và môi trường phát triển.
4. Đưa cấu hình nâng cao vào phần có thể mở rộng, với ví dụ và quy tắc hợp lệ.
5. Hiển thị bản tóm tắt về tài nguyên, policy, chi phí ước tính nếu có và các bước sẽ chạy.
6. Sau khi gửi, hiển thị mã yêu cầu, trạng thái từng bước và liên kết đến kết quả.
7. Nếu thất bại, giữ lại đầu vào hợp lệ, chỉ rõ trường hoặc bước lỗi và cung cấp cách tiếp tục hoặc liên hệ hỗ trợ.

Người mới có thể hoàn thành bằng lộ trình được hướng dẫn; người có kinh nghiệm có thể tái sử dụng cấu hình hoặc gọi API/CLI với cùng hợp đồng. Cả hai nhóm đều nhận được trạng thái và kết quả nhất quán.

## 12. Đo lường khả năng sử dụng và cải tiến giao diện

Một giao diện dễ dùng cần được đánh giá qua hành vi thực tế. Có thể kết hợp dữ liệu định lượng và định tính:

| Chỉ số | Ý nghĩa | Cách thu thập |
|---|---|---|
| Tỷ lệ hoàn tất hành trình | Người dùng có đạt kết quả cuối cùng không? | Theo dõi request và trạng thái workflow |
| Thời gian hoàn tất | Người dùng mất bao lâu để hoàn thành? | Thời gian sự kiện bắt đầu và kết thúc |
| Tỷ lệ bỏ dở | Người dùng rời hành trình trước khi gửi hoặc hoàn tất | Phân tích sự kiện theo bước, tôn trọng quyền riêng tư |
| Tỷ lệ lỗi biểu mẫu | Trường nào thường bị nhập sai hoặc phải sửa? | Validation event và phân loại lỗi |
| Tỷ lệ cần hỗ trợ | Bao nhiêu hành trình cần ticket hoặc can thiệp thủ công? | Liên kết request ID với kênh hỗ trợ |
| Khả năng tiếp cận | Các tác vụ chính có thể hoàn thành với công nghệ hỗ trợ không? | Kiểm tra WCAG, bàn phím, trình đọc màn hình và thử nghiệm người dùng |
| Mức hài lòng | Người dùng cảm thấy quy trình rõ ràng và dễ thực hiện đến đâu? | Khảo sát ngắn sau hành trình và phỏng vấn |

Không nên diễn giải tỷ lệ bỏ dở một cách máy móc. Người dùng có thể mở portal để tra cứu rồi rời đi vì đã tìm được thông tin, hoặc họ có thể dừng vì biểu mẫu khó hiểu. Cần kết hợp dữ liệu hành vi với phỏng vấn và phản hồi. Khi ghi nhận tương tác, tránh thu thập nội dung nhạy cảm hoặc dữ liệu cá nhân không cần thiết.

Một chu kỳ cải tiến thực tế là chọn một hành trình quan trọng, quan sát người dùng thuộc nhiều nhóm kỹ năng thực hiện, xác định điểm gây nhầm lẫn, thay đổi một số yếu tố và kiểm tra lại. Kiểm thử nên bao gồm cả người mới, người có kinh nghiệm và người sử dụng công nghệ hỗ trợ. Sau khi phát hành, theo dõi các chỉ số và phản hồi để phát hiện vấn đề phát sinh trong bối cảnh sử dụng thực tế.

## 13. Mẫu rà soát một hành trình self-service

Trước khi đưa một hành trình lên portal, nhóm sản phẩm và nhóm nền tảng có thể dùng mẫu sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Người dùng mục tiêu | Những vai trò và mức kỹ năng nào sẽ dùng hành trình? |
| Công việc | Người dùng muốn hoàn thành điều gì và kết quả cuối là gì? |
| Điều hướng | Người dùng tìm thấy hành động từ trang nào và bằng từ khóa nào? |
| Thuật ngữ | Tên gọi, mô tả và hướng dẫn có dễ hiểu với người mới không? |
| Biểu mẫu | Trường có nhãn, ví dụ, validation và giá trị mặc định phù hợp không? |
| Mức chi tiết | Có thể bắt đầu đơn giản và mở cấu hình nâng cao khi cần không? |
| Trạng thái | Người dùng có biết yêu cầu đang ở bước nào và có cần hành động không? |
| Lỗi và hỗ trợ | Lỗi có thể hiểu và sửa được không; request ID có sẵn khi cần hỗ trợ không? |
| Accessibility | Có thể hoàn thành bằng bàn phím, trình đọc màn hình và khi phóng to không? |
| Kênh thay thế | API hoặc CLI có cùng hợp đồng và chính sách khi được hỗ trợ không? |
| Đo lường | Có chỉ số hoàn tất, thời gian, lỗi, hỗ trợ và phản hồi người dùng không? |
| Chủ sở hữu | Ai duy trì nội dung, template, hướng dẫn và trải nghiệm sau phát hành? |

Giao diện self-service thành công khi nhiều nhóm người dùng có thể tìm đúng khả năng, hiểu lựa chọn, hoàn thành công việc và biết cách xử lý khi có vấn đề. Thiết kế theo công việc thực tế, cung cấp mức hướng dẫn linh hoạt và kiểm tra khả năng tiếp cận thường xuyên sẽ giúp IDP trở thành một sản phẩm nội bộ mà lập trình viên có thể tin cậy và sử dụng lâu dài.
