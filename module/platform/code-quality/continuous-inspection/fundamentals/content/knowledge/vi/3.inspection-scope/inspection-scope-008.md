# Loại trừ có lý do và nguy cơ làm mất phạm vi bảo vệ

Phạm vi kiểm tra xác định những phần mã, loại phân tích và thay đổi mà quy trình kiểm tra chất lượng có thể đánh giá. Trong dự án thực tế, không phải mọi file đều phù hợp với mọi phép đo: mã sinh tự động có thể rất lớn và được tạo lại sau mỗi lần build, thư viện bên thứ ba có thể nằm ngoài quyền kiểm soát của nhóm, còn file nhị phân không thể được phân tích như mã nguồn. Vì vậy, công cụ phân tích thường cung cấp các cơ chế loại trừ.

Loại trừ có thể cần thiết, nhưng mỗi quy tắc loại trừ cũng làm giảm phần hệ thống được quan sát. Nếu mẫu đường dẫn quá rộng, cấu hình sai hoặc không được rà soát khi cấu trúc repository thay đổi, mã do nhóm viết có thể bị bỏ khỏi phân tích mà không ai nhận ra. Báo cáo vẫn có thể hiển thị trạng thái đạt vì công cụ chỉ đánh giá phần còn lại. Do đó, loại trừ cần có lý do, phạm vi rõ ràng, người chịu trách nhiệm và cách xác minh rằng nó không làm mất lớp bảo vệ quan trọng.

## Phạm vi kiểm tra quyết định điều gì được bảo vệ

Một lần phân tích chỉ đánh giá được những gì công cụ nhận diện và đưa vào phạm vi. Phạm vi có thể được hình thành từ repository, nhánh, module, ngôn ngữ, file nguồn, file kiểm thử, cấu hình build, rule đang bật và các bộ lọc của pipeline.

Ví dụ, một repository có thể chứa mã ứng dụng, test, mã sinh tự động, tài liệu, script build và thư viện được vendoring vào cùng cây thư mục. Công cụ phân tích tĩnh có thể xử lý mã ứng dụng và test; phép đo coverage cần biết file nguồn nào được tính vào mẫu số; phép đo duplication có thể dùng phạm vi riêng; các file nhị phân hoặc tài liệu không phải mã nguồn có thể không thuộc mục tiêu phân tích.

Vì thế, cần trả lời các câu hỏi sau khi thiết kế phạm vi:

- Repository và nhánh nào được kiểm tra?
- Những ngôn ngữ, module và thư mục nào được đưa vào?
- File nguồn và file kiểm thử được xử lý theo chính sách nào?
- Phân tích tĩnh, coverage, duplication và các phép đo khác có cùng phạm vi hay không?
- Có loại file hoặc thư mục nào bị bỏ qua? Vì sao?
- Khi build không tạo được một module hoặc công cụ không nhận diện được file, pipeline có báo rõ tình trạng thiếu phạm vi không?

Một quality gate chỉ có ý nghĩa khi nhóm hiểu phần mã nào đã được đo. Trạng thái đạt trên một phạm vi nhỏ không thể đại diện cho toàn bộ sản phẩm.

## Các loại loại trừ thường gặp

Không phải mọi cơ chế loại trừ đều có cùng tác động. Nhóm cần phân biệt chúng để tránh vô tình bỏ qua loại kiểm tra vẫn cần thiết.

| Loại cấu hình | Tác động chính | Ví dụ sử dụng hợp lý | Rủi ro cần xem xét |
|---|---|---|---|
| Loại trừ file khỏi phân tích mã nguồn | File không được đưa vào một hoặc nhiều bộ phân tích | File nhị phân, file sinh tự động không có mã nguồn có thể phân tích | File mã ứng dụng bị khớp nhầm mẫu đường dẫn và không còn được quét |
| Loại trừ mã sinh tự động | Bỏ qua vùng mã được tạo từ schema, compiler hoặc generator | File được tái tạo ở mỗi build và không phải nơi lập trình viên sửa trực tiếp | Template, generator hoặc mã tùy biến có thể bị bỏ qua cùng file sinh |
| Loại trừ thư viện bên thứ ba | Không đánh giá mã phụ thuộc được vendoring vào repository theo cùng chính sách với mã nội bộ | Mã nguồn thư viện được quản lý ở upstream và nhóm theo dõi bằng quy trình dependency riêng | Lỗ hổng trong thư viện hoặc bản fork đã chỉnh sửa có thể bị bỏ sót |
| Loại trừ khỏi mẫu số coverage | File không được tính khi đo tỷ lệ mã được test thực thi | File cấu hình, bootstrap hoặc mã sinh có thể không phải mục tiêu coverage hữu ích | Coverage tổng thể có thể tăng giả tạo khi bỏ nhiều mã khó kiểm thử |
| Loại trừ khỏi phép đo duplication | Một số file không tham gia phép đo trùng lặp | Mã sinh lớn lặp theo cấu trúc template | Mã nghiệp vụ trùng lặp có thể bị che nếu pattern quá rộng |
| Miễn trừ hoặc bỏ qua một cảnh báo | Một issue cụ thể không được tính hoặc không còn chặn gate theo quy tắc công cụ | False positive đã được xác minh hoặc rủi ro được phê duyệt có kiểm soát | Miễn trừ cả rule hoặc cả thư mục có thể che các vấn đề thật khác |
| Bỏ qua trong pipeline hoặc build | Một module hay bước phân tích không chạy | Module chưa hỗ trợ trong môi trường build, có kế hoạch xử lý riêng | Pipeline có thể báo xanh trong khi một phần sản phẩm chưa được kiểm tra |

Một file có thể bị loại khỏi coverage nhưng vẫn cần phân tích tĩnh. Ví dụ, mã test có thể không nằm trong mẫu số coverage của mã sản phẩm nhưng vẫn cần được kiểm tra về chất lượng, bảo mật và khả năng bảo trì. Tương tự, mã sinh tự động có thể được loại khỏi một số phép đo, trong khi template hoặc mã nguồn generator vẫn cần được kiểm tra.

### Loại trừ phạm vi khác với miễn trừ cảnh báo

Loại trừ phạm vi khiến công cụ không đánh giá một tập file hoặc một loại dữ liệu. Miễn trừ cảnh báo xử lý một vấn đề cụ thể đã được phát hiện. Hai thao tác này có mức ảnh hưởng khác nhau.

Nếu một cảnh báo là false positive, nhóm nên xác minh ngữ cảnh rồi dùng cơ chế miễn trừ issue cụ thể nếu công cụ hỗ trợ. Tắt toàn bộ rule hoặc loại trừ cả thư mục chỉ để làm biến mất một cảnh báo sẽ che các vấn đề khác mà rule có thể phát hiện.

Nếu vấn đề là thật nhưng nhóm quyết định chưa sửa, cần ghi nhận đây là quyết định chấp nhận rủi ro hoặc hoãn xử lý. Không nên gọi đó là false positive. Quyết định phải nêu lý do, người phê duyệt, phạm vi ảnh hưởng và thời điểm xem xét lại.

## Khi nào loại trừ là hợp lý?

Một loại trừ có cơ sở khi nhóm chỉ ra được mục tiêu của phép đo, đặc điểm của phần mã bị loại và cách kiểm soát rủi ro còn lại. Các trường hợp thường gặp gồm:

### File không phải mã nguồn có thể phân tích

Ảnh, font, file nén, dữ liệu nhị phân và tài nguyên tĩnh thường không cần đưa vào bộ phân tích mã nguồn. Cần cấu hình đúng loại file và tránh pattern tổng quát khiến các file script hoặc cấu hình có thể thực thi bị bỏ qua.

### Mã được sinh tự động

Mã sinh từ schema, compiler hoặc công cụ tạo client thường có đặc điểm lặp lại, khó sửa trực tiếp và có thể được tạo lại. Nếu đưa toàn bộ mã này vào một số phép đo, báo cáo có thể bị chi phối bởi vấn đề định dạng hoặc cấu trúc do generator tạo ra.

Tuy nhiên, loại trừ file đầu ra không đồng nghĩa với việc bỏ qua nguồn sinh. Template, schema, plugin, script generator và các đoạn tùy biến có thể chứa lỗi do nhóm kiểm soát. Nên kiểm tra những đầu vào này, xác minh đầu ra được tạo đúng và cân nhắc quét đầu ra khi có rủi ro phù hợp.

### Thư viện bên thứ ba được vendoring

Một số repository lưu trực tiếp mã nguồn phụ thuộc để build hoặc triển khai. Nhóm có thể quản lý chúng qua quy trình cập nhật dependency, quét thành phần và theo dõi upstream riêng, nên không nhất thiết áp cùng quality gate với mã sản phẩm do nhóm viết.

Trước khi loại trừ, cần xác minh thư mục thực sự chỉ chứa mã upstream. Nếu nhóm đã chỉnh sửa thư viện, tạo fork nội bộ hoặc thêm adapter nghiệp vụ vào đó, phần mã tùy biến cần được đưa trở lại phạm vi kiểm tra thích hợp. Việc bỏ qua phân tích mã không được làm mất quy trình theo dõi lỗ hổng và phiên bản phụ thuộc.

### File kiểm thử và phạm vi coverage

Test có thể được phân loại riêng để công cụ tính coverage trên mã sản phẩm chính xác. Ví dụ, file test thường không nằm trong mẫu số coverage của mã ứng dụng vì chính test là thứ thực thi mã ứng dụng.

Nhưng loại trừ test khỏi coverage không có nghĩa là bỏ qua phân tích chất lượng test. Test yếu, dễ sai, dùng dữ liệu nhạy cảm hoặc có lỗ hổng vẫn có thể làm giảm độ tin cậy của hệ thống. Nhóm nên tách cấu hình nhận diện test, phép đo coverage và rule áp dụng cho test thay vì dùng một pattern loại trừ chung.

### Khu vực có giới hạn kỹ thuật rõ ràng

Một số file có thể chưa được công cụ hỗ trợ, quá lớn, dùng cú pháp đặc thù hoặc phụ thuộc môi trường build không sẵn có. Nếu chưa thể phân tích, cần ghi rõ phần mã nào bị ảnh hưởng, lý do kỹ thuật, mức rủi ro và biện pháp bù đắp như review chuyên biệt, test bổ sung hoặc công cụ phù hợp khác.

Không nên để giới hạn kỹ thuật biến thành ngoại lệ vĩnh viễn. Khi công cụ hoặc môi trường thay đổi, nhóm cần đánh giá lại khả năng đưa phần mã đó vào phạm vi.

## Nguy cơ khi phạm vi bị thu hẹp quá mức

Loại trừ thiếu kiểm soát tạo ra các điểm mù. Một số rủi ro thường thấy:

- **Mã nghiệp vụ bị bỏ khỏi phân tích:** pattern như `**/generated/**` có thể vô tình khớp thư mục chứa mã do lập trình viên viết nếu tên thư mục hoặc cấu trúc repository không nhất quán.
- **Lỗ hổng trong mã tùy biến không được phát hiện:** thư mục được gọi là vendor có thể chứa bản fork hoặc thay đổi nội bộ.
- **Coverage tăng nhưng mức kiểm thử không tăng:** loại nhiều file khó kiểm thử khỏi mẫu số có thể làm tỷ lệ đẹp hơn mà không cải thiện test.
- **Duplication bị đánh giá thấp:** loại trừ quá rộng làm mất các đoạn mã lặp trong khu vực nghiệp vụ.
- **Rule quan trọng bị tắt:** một false positive ở một vị trí khiến nhóm tắt rule trên toàn dự án.
- **Module không được build bị xem như đã kiểm tra:** pipeline bỏ qua bước phân tích và vẫn kết thúc thành công mà không thể hiện phạm vi thiếu.
- **Mã mới nằm ngoài quality gate:** nhánh, thư mục hoặc loại file mới không được thêm vào cấu hình khi repository mở rộng.
- **Báo cáo mất khả năng so sánh:** thay đổi phạm vi mà không ghi nhận khiến xu hướng coverage, duplication hoặc số cảnh báo trước và sau không còn cùng cơ sở.

Nguy cơ lớn nhất là cảm giác an toàn giả. Một quality gate đạt chỉ chứng minh các điều kiện đã cấu hình đạt trên dữ liệu mà công cụ thực sự phân tích. Nó không chứng minh phần mã bị loại cũng an toàn hoặc đạt chuẩn.

## Pattern loại trừ cần được giới hạn cẩn thận

Pattern đường dẫn thường dùng wildcard để chọn file. Một mẫu quá rộng có thể khớp nhiều file hơn dự kiến; một mẫu quá hẹp có thể bỏ sót các file cần loại trừ. Cú pháp wildcard và cách phân giải đường dẫn thay đổi theo công cụ, vì vậy phải xác minh trên công cụ và repository thực tế.

Ví dụ minh họa dưới đây chỉ thể hiện ý định của pattern, không phải cấu hình có thể sao chép trực tiếp vào mọi sản phẩm:

```text
# Ý định: chỉ loại file đầu ra trong thư mục sinh mã đã xác định
src/generated/client/**

# Ý định: loại một định dạng tài nguyên nhị phân
assets/**/*.png

# Rủi ro: pattern tổng quát có thể khớp mã nguồn nội bộ
**/generated/**

# Rủi ro: bỏ toàn bộ một module mà không thể hiện rõ lý do
modules/**
```

Khi tạo pattern, nhóm nên:

1. Dùng đường dẫn cụ thể nhất có thể để mô tả đúng phần cần loại.
2. Xem danh sách file thực tế được pattern khớp, không suy luận chỉ từ tên pattern.
3. Kiểm tra cả file mới sẽ được tạo trong tương lai và các module có cấu trúc tương tự.
4. Đảm bảo file nguồn, template, script build và cấu hình nhạy cảm không bị khớp ngoài ý muốn.
5. Xác minh cú pháp wildcard, dấu phân cách đường dẫn, cách xử lý chữ hoa/chữ thường và đường dẫn tương đối theo tài liệu công cụ đang dùng.

Không nên dùng một pattern loại trừ chung cho mọi phép đo. Phạm vi phân tích tĩnh, coverage và duplication có thể cần các quy tắc khác nhau. Cấu hình riêng giúp người đọc hiểu chính xác tác động của từng ngoại lệ.

## Quy trình phê duyệt và quản lý ngoại lệ

Loại trừ là một phần của cấu hình chất lượng, vì vậy cần được quản lý như thay đổi có ảnh hưởng đến kiểm soát rủi ro. Một quy trình đơn giản có thể gồm các bước:

1. **Nêu nhu cầu:** người đề xuất chỉ ra file hoặc khu vực gây vấn đề, loại phân tích liên quan và mục tiêu cần đạt.
2. **Xác minh bản chất:** kiểm tra đó là mã sinh, mã bên thứ ba, file nhị phân, false positive hay giới hạn kỹ thuật. Xác định ai sở hữu và có mã tùy biến hay không.
3. **Đánh giá phạm vi tác động:** liệt kê file hiện bị khớp, file có thể bị khớp trong tương lai, rule và chỉ số chịu ảnh hưởng.
4. **Chọn ngoại lệ hẹp nhất:** chỉ loại đúng phần cần thiết và đúng phép đo cần điều chỉnh. Giữ các phép kiểm tra khác nếu chúng vẫn có giá trị.
5. **Xác định biện pháp bù đắp:** chọn dependency scanning, kiểm thử, review, kiểm tra thủ công hoặc phân tích thay thế phù hợp với rủi ro còn lại.
6. **Ghi nhận và phê duyệt:** lưu lý do, người đề xuất, người phê duyệt, phạm vi, ngày áp dụng và thời điểm rà soát.
7. **Xác minh sau cấu hình:** chạy pipeline và xem danh sách file được phân tích, bị loại, các chỉ số cùng trạng thái quality gate.
8. **Rà soát định kỳ:** kiểm tra ngoại lệ còn cần thiết không, cấu trúc thư mục có thay đổi không và biện pháp bù đắp có còn hoạt động không.

Với ngoại lệ có rủi ro cao, người phê duyệt nên là người chịu trách nhiệm về chất lượng hoặc bảo mật của khu vực liên quan. Người đề xuất không nên tự xác nhận một ngoại lệ làm giảm lớp bảo vệ mà không có review độc lập.

## Hồ sơ tối thiểu cho một ngoại lệ

Một ngoại lệ có thể được ghi trong cấu hình hoặc hệ thống quản lý công việc, nhưng cần truy vết được từ cấu hình đến quyết định. Ví dụ về hồ sơ:

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã ngoại lệ | ID duy nhất để tham chiếu trong PR và đánh giá sau này |
| Phạm vi | Đường dẫn, module, loại file, rule hoặc chỉ số bị ảnh hưởng |
| Lý do | Đặc điểm kỹ thuật hoặc nghiệp vụ khiến việc loại trừ cần thiết |
| Chủ sở hữu | Nhóm hoặc người chịu trách nhiệm với phần mã bị loại |
| Đánh giá rủi ro | Vấn đề nào có thể không được phát hiện sau khi loại trừ |
| Biện pháp bù đắp | Kiểm tra nào vẫn bảo vệ khu vực đó |
| Người phê duyệt | Người chấp nhận tác động đến phạm vi kiểm tra |
| Thời điểm | Ngày bắt đầu, ngày rà soát hoặc điều kiện kết thúc |
| Bằng chứng | Kết quả kiểm tra pattern, pipeline và xác nhận phạm vi |

Ví dụ, nhóm loại trừ `src/generated/client/**` khỏi một số phép đo duplication vì các file được tạo tự động từ schema và thay đổi thủ công sẽ bị ghi đè. Hồ sơ cần ghi generator và schema tương ứng, chủ sở hữu, xác nhận thư mục không chứa mã tùy biến, cách kiểm tra schema/template, cùng ngày xem xét lại khi thay đổi generator. Chỉ ghi “mã sinh tự động” là chưa đủ để người khác đánh giá ngoại lệ.

## Xác minh phạm vi thực tế sau mỗi thay đổi

Không thể chỉ đọc cấu hình để biết chắc công cụ đã phân tích những gì. Cần kiểm tra kết quả thực thi.

### Đối chiếu số lượng file

Theo dõi số file nguồn được phát hiện, số file phân tích thành công, số file bị loại và số file không được nhận diện. Khi số lượng thay đổi đột ngột, cần tìm nguyên nhân trước khi tin vào báo cáo. Một repository tăng thêm module nhưng số file phân tích không đổi có thể là dấu hiệu cấu hình chưa bao phủ phần mới.

### Kiểm tra danh sách file bị loại

Nếu công cụ cung cấp log hoặc báo cáo phạm vi, hãy xem một số đường dẫn đại diện, đặc biệt các thư mục chứa mã nghiệp vụ và file mới. Tìm các pattern quá rộng, thư mục có tên trùng với pattern và phần mã được nhóm sở hữu.

### Theo dõi chỉ số cùng phạm vi

Khi thay đổi loại trừ coverage hoặc duplication, ghi nhận ngày và lý do. Không so sánh trực tiếp các tỷ lệ trước và sau nếu mẫu số hoặc tập file thay đổi. Nếu cần báo cáo xu hướng, hãy đánh dấu mốc thay đổi và giải thích ảnh hưởng.

### Kiểm tra trạng thái pipeline khi thiếu dữ liệu

Pipeline cần phân biệt rõ “phân tích hoàn tất và đạt”, “phân tích hoàn tất nhưng không đạt”, “phân tích thất bại” và “một phần phạm vi không được phân tích”. Nếu module không build hoặc scanner không nhận diện file, trạng thái không nên được diễn giải như một lần kiểm tra đầy đủ.

### Rà soát khi repository thay đổi

Thêm module, đổi tên thư mục, chuyển mã sang ngôn ngữ mới, thay generator hoặc thay cấu trúc build đều có thể làm pattern cũ không còn đúng. Nên đưa việc rà soát phạm vi vào thay đổi cấu hình CI và quy trình tạo module mới.

## Ví dụ: loại trừ làm coverage tăng bất thường

Một nhóm có coverage 62% trên mã sản phẩm. Để đạt mục tiêu nội bộ, nhóm thêm pattern loại trừ thư mục `src/common/**` vì nhiều file trong đó khó viết test. Sau thay đổi, coverage báo cáo tăng lên 81%.

Nhóm kiểm tra lại và phát hiện thư mục `src/common` chứa cả file sinh tự động lẫn các hàm tiện ích do nhóm viết, trong đó có xử lý phân quyền và xác thực dữ liệu. Pattern đã loại cả mã nghiệp vụ khỏi mẫu số coverage. Tỷ lệ tăng không phản ánh test được cải thiện; nó phản ánh phạm vi đo bị thu hẹp.

Nhóm sửa cấu hình để chỉ loại thư mục đầu ra do generator quản lý, giữ mã tiện ích trong phạm vi coverage, rồi bổ sung test cho các nhánh phân quyền. Họ ghi nhận thay đổi phạm vi để giải thích vì sao số liệu mới không thể so sánh trực tiếp với báo cáo trước đó. Ngoại lệ được gắn với chủ sở hữu generator và có lịch rà soát khi cấu trúc mã thay đổi.

Ví dụ này cho thấy số liệu cần được đọc cùng mẫu số và danh sách file thực tế. Một tỷ lệ đẹp hơn không tự chứng minh chất lượng tốt hơn.

## Ví dụ: mã bên thứ ba có phần tùy biến nội bộ

Một repository lưu thư viện HTTP trong thư mục `vendor/http-client`. Ban đầu, nhóm loại toàn bộ thư mục khỏi phân tích vì mã được đồng bộ từ upstream. Sau đó, nhóm thêm một bản vá nội bộ để xử lý xác thực theo yêu cầu sản phẩm.

Nếu vẫn giữ nguyên ngoại lệ, bản vá nội bộ có thể không được kiểm tra cùng mã sản phẩm. Nhóm cần tách phần thay đổi nội bộ thành module hoặc patch dễ truy vết, xem xét đưa nó vào phạm vi phân tích, và duy trì quy trình theo dõi lỗ hổng cho phần upstream. Nếu chưa thể tách ngay, cần ghi rõ phần mã tùy biến bị bỏ qua, chủ sở hữu, review bảo mật bù đắp và kế hoạch loại bỏ ngoại lệ.

Việc mã nằm trong thư mục vendor không đủ để kết luận mọi dòng mã ở đó đều nằm ngoài trách nhiệm của nhóm.

## Các dấu hiệu cho thấy phạm vi đang mất kiểm soát

Nhóm nên điều tra khi gặp một trong các dấu hiệu sau:

- Số file được phân tích giảm mạnh sau một thay đổi cấu hình dù repository không nhỏ đi.
- Coverage tăng đột ngột nhưng số test hoặc mức thực thi không thay đổi tương ứng.
- Duplication giảm đáng kể ngay sau khi thêm pattern loại trừ.
- Một module mới không xuất hiện trong báo cáo phân tích hoặc dashboard.
- Pipeline báo thành công dù một bước build hoặc phân tích module bị bỏ qua.
- Danh sách ngoại lệ không có chủ sở hữu, lý do hoặc ngày rà soát.
- Một rule bị tắt trên toàn dự án để xử lý một cảnh báo ở một vị trí.
- Pattern loại trừ được sao chép giữa các repository mà không kiểm tra cấu trúc khác nhau.
- Số cảnh báo giảm sau khi thay đổi profile nhưng không có ghi nhận về rule bị thay đổi.

Khi phát hiện, cần đối chiếu commit thay đổi cấu hình, log scanner, danh sách file và kết quả chỉ số. Nếu không thể xác minh phần mã quan trọng đã được kiểm tra, nhóm cần khôi phục phạm vi hoặc áp dụng biện pháp bù đắp trước khi xem quality gate là bằng chứng đủ.

## Checklist rà soát trước khi chấp nhận một loại trừ

- [ ] Mục tiêu loại trừ và loại phân tích bị ảnh hưởng được mô tả rõ.
- [ ] Đường dẫn hoặc rule được giới hạn ở phạm vi nhỏ nhất cần thiết.
- [ ] Danh sách file khớp pattern đã được kiểm tra trên repository thực tế.
- [ ] Đã xác nhận không bỏ qua mã nghiệp vụ hoặc mã tùy biến ngoài dự kiến.
- [ ] Các phép phân tích khác vẫn chạy nếu còn phù hợp, ví dụ test vẫn được phân tích tĩnh dù không nằm trong mẫu số coverage.
- [ ] Rủi ro còn lại và biện pháp bù đắp đã được ghi nhận.
- [ ] Có chủ sở hữu, người phê duyệt và thời điểm rà soát.
- [ ] Pipeline sau thay đổi thể hiện rõ số file được phân tích, bị loại và lỗi phạm vi.
- [ ] Tác động đến coverage, duplication và xu hướng cảnh báo đã được giải thích.

## Kết luận

Loại trừ giúp phạm vi kiểm tra phù hợp với bản chất của mã và mục tiêu từng phép đo. Nhưng mỗi ngoại lệ cũng có thể tạo điểm mù nếu pattern quá rộng, mã tùy biến bị nhầm là mã bên thứ ba hoặc pipeline bỏ qua module mà vẫn báo thành công. Nhóm cần phân biệt loại trừ file, loại trừ coverage/duplication và miễn trừ issue; giới hạn ngoại lệ ở mức nhỏ nhất; ghi lý do, chủ sở hữu, rủi ro và biện pháp bù đắp; rồi xác minh danh sách file thực tế sau mỗi thay đổi. Khi phạm vi được quản lý và rà soát có bằng chứng, quality gate mới phản ánh đáng tin cậy phần mã mà nhóm thực sự bảo vệ.
