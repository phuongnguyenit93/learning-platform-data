# Kiểm tra chất lượng liên tục là gì và giải quyết vấn đề nào

Kiểm tra chất lượng mã liên tục là cách đưa hoạt động phân tích mã và đo lường chất lượng vào những điểm mà nhóm phát triển làm việc hằng ngày: khi tạo commit, mở hoặc cập nhật pull request (PR), và chạy quy trình tích hợp liên tục (CI). Mỗi lần có thay đổi, hệ thống áp dụng các quy tắc đã thống nhất, tổng hợp những chỉ số như độ bao phủ kiểm thử, mã trùng lặp và độ phức tạp, sau đó trả kết quả đủ sớm để nhóm xử lý.

Mục tiêu là phát hiện vấn đề gần thời điểm tạo ra vấn đề, giữ cho phần mã mới có chất lượng ổn định và giúp nhóm quyết định dựa trên bằng chứng. Hoạt động này thường dùng phân tích tĩnh: công cụ đọc mã nguồn và cấu trúc chương trình để tìm mẫu lỗi hoặc dấu hiệu rủi ro mà không nhất thiết phải chạy ứng dụng. Nó bổ sung cho kiểm thử tự động và review của con người; nó không chứng minh chương trình hoàn toàn đúng, cũng không thay thế việc hiểu yêu cầu nghiệp vụ.

## Vì sao cần kiểm tra liên tục?

Nếu chỉ đánh giá chất lượng trước khi phát hành, vấn đề có thể đã lan qua nhiều module hoặc nhiều lần thay đổi. Khi đó, việc tìm nguyên nhân và sửa chữa thường tốn thời gian hơn vì người viết có thể đã chuyển sang công việc khác, còn những thay đổi liên quan đã được tích hợp.

Kiểm tra liên tục giải quyết một số vấn đề thường gặp:

- **Phát hiện lỗi quá muộn:** lỗi tiềm ẩn, xử lý ngoại lệ thiếu hoặc cách dùng API không an toàn được phát hiện ngay trên commit hay PR, trước khi đi sâu vào nhánh chính.
- **Tiêu chuẩn không nhất quán:** mỗi người có thể hiểu khác nhau về cách đặt tên, xử lý tài nguyên, cấu trúc hàm hoặc yêu cầu bảo mật. Bộ quy tắc dùng chung tạo ra một chuẩn có thể kiểm tra lặp lại.
- **Review bị quá tải:** người review có thể tập trung vào thiết kế, hành vi và quyết định nghiệp vụ khi các lỗi cơ học đã được công cụ chỉ ra. Kết quả phân tích cũng giúp reviewer đặt câu hỏi đúng trọng tâm.
- **Nợ kỹ thuật tích lũy:** mã khó đọc, trùng lặp hoặc quá phức tạp làm cho thay đổi tiếp theo chậm và dễ phát sinh lỗi. Theo dõi xu hướng giúp nhóm chọn phần cần cải thiện thay vì chỉ xử lý khi hệ thống gặp sự cố.
- **Thiếu căn cứ để quyết định:** một nhận xét như “đoạn mã này có vẻ khó bảo trì” khó chuyển thành hành động. Chỉ số và cảnh báo có vị trí cụ thể giúp nhóm kiểm tra, ưu tiên và xác nhận kết quả sửa.

Kiểm tra liên tục có ích nhất khi phản hồi gắn với thay đổi cụ thể và có người chịu trách nhiệm xử lý. Một báo cáo dài nhưng không được đọc hoặc không dẫn đến quyết định sẽ chỉ tạo thêm tiếng ồn.

## Một vòng kiểm tra diễn ra như thế nào?

Một luồng phổ biến kết hợp nhiều điểm kiểm tra với vai trò khác nhau:

1. **Trong lúc phát triển:** IDE hoặc lệnh chạy cục bộ có thể báo lỗi nhanh để người viết sửa trước khi commit. Bước này nên nhẹ và thuận tiện, vì môi trường của từng máy có thể khác CI.
2. **Khi tạo commit hoặc đẩy nhánh:** nhóm có thể chạy kiểm tra nhanh để phát hiện lỗi rõ ràng. Không phải dự án nào cũng cần chạy toàn bộ phân tích ở mỗi commit; lựa chọn phụ thuộc thời gian chạy và quy mô mã nguồn.
3. **Khi mở hoặc cập nhật PR:** CI chạy kiểm thử, thu thập dữ liệu coverage và gửi mã nguồn cùng thông tin nhánh cho công cụ phân tích. Kết quả được gắn với đúng lần thay đổi để reviewer biết cảnh báo xuất hiện ở đâu.
4. **Trước khi hợp nhất:** CI kiểm tra Quality Gate. Nếu kết quả không đạt điều kiện đã thống nhất, PR có thể bị chặn cho đến khi lỗi được sửa hoặc ngoại lệ được phê duyệt theo quy trình của nhóm.
5. **Sau khi hợp nhất:** kết quả của nhánh chính được lưu để theo dõi xu hướng, so sánh các lần phát hành và xác định khu vực cần đầu tư cải thiện.

Luồng này tạo một vòng phản hồi khép kín:

```text
Commit / Pull Request
        |
        v
  Kiểm thử tự động ----> Dữ liệu coverage
        |
        v
  Phân tích mã theo rules và quality profile
        |
        v
  Báo cáo cảnh báo và chỉ số
        |
        v
  Đánh giá Quality Gate
        |
   +----+----+
   |         |
  Đạt      Chưa đạt
   |         |
   v         v
Hợp nhất   Sửa lỗi / xem xét ngoại lệ
   |
   v
Theo dõi xu hướng trên nhánh chính
```

Các điểm kiểm tra nên dùng cùng cấu hình và cùng cách xác định nhánh hoặc commit. Nếu phân tích một phiên bản mã nhưng lại gắn kết quả với phiên bản khác, nhóm có thể điều tra nhầm thay đổi.

## Rule, Quality Profile và Quality Gate khác nhau thế nào?

Ba khái niệm này phối hợp với nhau nhưng trả lời ba câu hỏi khác nhau.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Rule (quy tắc)** | Dấu hiệu cụ thể nào cần phát hiện? | Phát hiện tài nguyên mở nhưng không được đóng, điều kiện luôn đúng, truy vấn có nguy cơ chèn SQL hoặc hàm có cấu trúc quá phức tạp. |
| **Quality Profile (hồ sơ chất lượng)** | Với ngôn ngữ hoặc dự án này, nhóm áp dụng tập quy tắc nào? | Hồ sơ Java bật các quy tắc về lỗi, bảo mật và khả năng bảo trì; hồ sơ TypeScript dùng tập quy tắc phù hợp với TypeScript. |
| **Quality Gate (cổng chất lượng)** | Kết quả tổng thể có đủ điều kiện để tiếp tục không? | Không có lỗi nghiêm trọng mới, coverage của mã mới đạt ngưỡng đã chọn và tỷ lệ mã trùng lặp mới nằm trong giới hạn. |

**Rule** là đơn vị kiểm tra nhỏ nhất. Mỗi rule thường có mô tả, vị trí phát hiện, mức độ nghiêm trọng và gợi ý xử lý. Một rule tốt cần chỉ ra vấn đề có ý nghĩa và giảm cảnh báo sai; bật càng nhiều rule không mặc nhiên làm chất lượng tốt hơn.

**Quality Profile** tập hợp các rule được bật, mức độ hoặc tham số áp dụng cho một ngôn ngữ hay loại dự án. Nhóm nên thống nhất profile theo tiêu chuẩn kỹ thuật và rủi ro thực tế. Có thể bắt đầu bằng bộ quy tắc được khuyến nghị, thử trên một số dự án, xem xét cảnh báo sai và điều chỉnh trước khi áp dụng rộng. Profile cần được quản lý có chủ đích để thay đổi cấu hình không khiến kết quả giữa các nhóm mất khả năng so sánh.

**Quality Gate** là bộ điều kiện đưa ra kết luận đạt hoặc chưa đạt. Gate có thể kết hợp số lượng lỗi mới theo mức độ, coverage, duplication hoặc các chỉ số khác. Ví dụ, nhóm có thể yêu cầu không có lỗ hổng nghiêm trọng mới và coverage của phần mã mới phải đạt ngưỡng đã thống nhất. Các con số cụ thể cần dựa trên đặc điểm sản phẩm, độ rủi ro và năng lực kiểm thử; không có một ngưỡng phù hợp cho mọi dự án.

Một rule có thể phát hiện cảnh báo nhưng không nhất thiết làm gate thất bại. Gate chỉ thất bại khi kết quả vi phạm điều kiện được cấu hình. Sự phân biệt này giúp nhóm xử lý cảnh báo theo mức độ ảnh hưởng thay vì xem mọi thông báo là lý do chặn phát hành.

## Đọc các chỉ số chất lượng chính

Các chỉ số cung cấp góc nhìn khác nhau. Không nên dùng một chỉ số đơn lẻ để kết luận toàn bộ chất lượng của hệ thống.

### Độ bao phủ kiểm thử (coverage)

Coverage cho biết phần mã có thể thực thi nào đã được kiểm thử. Tùy công cụ và cấu hình, báo cáo có thể gồm:

- **Line coverage:** tỷ lệ dòng lệnh có thể thực thi đã được chạy trong kiểm thử.
- **Branch hoặc condition coverage:** tỷ lệ nhánh hay điều kiện logic đã được kiểm tra theo các kết quả cần thiết.

Coverage cao cho thấy nhiều phần mã đã được chạy, nhưng không chứng minh kiểm thử xác nhận đúng kết quả. Một test có thể chạy qua dòng lệnh mà không có assertion hữu ích; một trường hợp biên cũng có thể chưa được kiểm tra. Vì vậy, hãy đọc coverage cùng chất lượng assertion, dữ liệu đầu vào, trường hợp lỗi và mức độ quan trọng của luồng nghiệp vụ.

Ví dụ, một hàm tính phí có thể đạt coverage dòng cao nhưng chưa kiểm thử trường hợp số lượng bằng không, giá trị âm hoặc làm tròn tiền. Nhóm cần bổ sung các tình huống có ý nghĩa thay vì chỉ thêm test để tăng phần trăm.

### Mã trùng lặp (duplication)

Duplication đo phần mã có cấu trúc hoặc nội dung lặp lại theo cách công cụ nhận diện. Khi cùng một quy tắc nghiệp vụ được sao chép ở nhiều nơi, một lần sửa có thể phải lặp lại nhiều lần; bỏ sót một vị trí dễ tạo ra hành vi không nhất quán.

Tuy nhiên, không phải mọi đoạn giống nhau đều cần gom thành hàm dùng chung. Mã sinh tự động, cấu hình khai báo hoặc các đoạn giống nhau nhưng thuộc hai miền nghiệp vụ độc lập có thể được giữ riêng để tránh ghép các thành phần vốn nên tách biệt. Hãy xem vị trí và ý nghĩa của phần trùng lặp trước khi refactor.

### Độ phức tạp (complexity)

Độ phức tạp đo mức khó khăn khi hiểu, kiểm thử và thay đổi logic. **Cyclomatic complexity** thường phản ánh số đường đi độc lập qua cấu trúc điều khiển; **cognitive complexity** hướng đến mức nỗ lực cần thiết để người đọc hiểu luồng xử lý, chẳng hạn khi có nhiều nhánh lồng nhau.

Hàm có quá nhiều điều kiện, vòng lặp hoặc nhánh lồng nhau thường khó bao phủ đầy đủ bằng test và khó review. Có thể giảm độ phức tạp bằng cách tách hàm theo trách nhiệm, đặt tên cho điều kiện nghiệp vụ hoặc làm rõ các nhánh xử lý. Dù vậy, chia nhỏ tùy tiện cũng có thể làm luồng chương trình khó theo dõi hơn. Chỉ số nên là tín hiệu để xem xét mã, không phải mục tiêu tối ưu độc lập.

### Đọc các chỉ số cùng nhau

| Chỉ số | Câu hỏi hữu ích | Điều chỉ số không tự chứng minh |
|---|---|---|
| Coverage | Những dòng hoặc nhánh nào đã được chạy bởi test? | Test có assertion đúng hoặc bao quát đầy đủ yêu cầu hay không. |
| Duplication | Logic nào đang được lặp lại và có nguy cơ sửa không đồng bộ? | Mọi đoạn mã giống nhau đều nên được hợp nhất. |
| Complexity | Hàm hoặc luồng nào khó hiểu, khó kiểm thử? | Mọi hàm có chỉ số cao đều sai hoặc phải chia nhỏ theo cùng một cách. |
| Số lượng cảnh báo | Loại vấn đề nào đang xuất hiện và xu hướng thay đổi ra sao? | Một dự án có ít cảnh báo chắc chắn tốt hơn dự án khác có nhiều cảnh báo. |

## Phân loại và xử lý cảnh báo

Tên nhóm cảnh báo có thể khác nhau giữa các công cụ, nhưng thường bao gồm:

- **Bug:** dấu hiệu có thể làm chương trình chạy sai, chẳng hạn lỗi điều kiện, giá trị null không được xử lý hoặc tài nguyên được sử dụng sai vòng đời.
- **Vulnerability:** điểm yếu bảo mật có khả năng bị khai thác, chẳng hạn xử lý đầu vào không an toàn hoặc kiểm soát truy cập thiếu.
- **Code smell:** dấu hiệu mã khó bảo trì hoặc dễ gây lỗi khi thay đổi, chẳng hạn logic lặp lại, hàm quá dài hoặc cấu trúc quá phức tạp. Code smell không nhất thiết là lỗi đang xảy ra.
- **Security hotspot:** vị trí cần người có chuyên môn xem xét để xác định có rủi ro bảo mật thực sự hay không. Một hotspot chưa đồng nghĩa với một vulnerability đã được xác nhận.

Ngoài loại cảnh báo, cần đọc **severity** (mức độ nghiêm trọng), phạm vi ảnh hưởng, vị trí mã, trạng thái mới hay cũ và khả năng tái hiện. Mức severity của công cụ là đầu vào để ưu tiên; nhóm vẫn cần cân nhắc ngữ cảnh sản phẩm, dữ liệu được xử lý và mức phơi bày của chức năng.

Một quy trình xử lý thực tế có thể gồm bốn bước:

1. **Xác minh:** đọc mô tả rule và đoạn mã liên quan; xác định cảnh báo có đúng trong ngữ cảnh này hay là cảnh báo sai.
2. **Đánh giá tác động:** xem khả năng gây lỗi hoặc khai thác, phạm vi người dùng bị ảnh hưởng, và liệu vấn đề có nằm trong phần mã mới của PR hay không.
3. **Chọn hành động:** sửa mã hoặc bổ sung test; chuyển cho người phụ trách bảo mật khi cần; hoặc ghi nhận ngoại lệ có lý do và người phê duyệt nếu nhóm chấp nhận rủi ro.
4. **Xác nhận:** chạy lại kiểm thử và phân tích trên cùng thay đổi để bảo đảm cảnh báo đã được xử lý, không chỉ bị ẩn khỏi báo cáo.

Khi đánh dấu false positive hoặc chấp nhận rủi ro, cần ghi lý do có thể kiểm tra lại. Ngoại lệ nên có phạm vi hẹp, người chịu trách nhiệm và thời điểm xem xét lại nếu phù hợp. Tắt rule trên toàn dự án chỉ để làm báo cáo sạch sẽ khiến nhóm mất tín hiệu phát hiện vấn đề.

## Vì sao cần theo dõi mã mới?

Một dự án lâu năm có thể đã chứa nhiều cảnh báo và nợ kỹ thuật. Nếu đặt gate yêu cầu toàn bộ mã cũ phải sạch ngay, nhóm có thể phải sửa một lượng lớn mã ngoài phạm vi PR hiện tại. Điều này làm thay đổi nhỏ trở nên khó hợp nhất và khiến việc áp dụng kiểm tra bị trì hoãn.

Một cách tiếp cận thực tế là xác lập **baseline** cho mã hiện có, sau đó tập trung gate vào phần mã mới hoặc phần mã bị thay đổi. Công cụ có thể xác định mã mới dựa trên nhánh đích, lần phát hành trước hoặc một khoảng thời gian được cấu hình; nhóm cần hiểu rõ cách công cụ tính phạm vi này để kết quả không thay đổi bất ngờ.

Nguyên tắc làm việc là giữ cho phần mã mới đạt chuẩn đã thống nhất, đồng thời cải thiện mã cũ theo kế hoạch. Khi sửa một file cũ, nhóm có thể đưa phần được chỉnh sửa vào phạm vi kiểm tra và tránh tạo thêm nợ kỹ thuật. Baseline không phải lý do bỏ qua vấn đề cũ có rủi ro cao; lỗ hổng nghiêm trọng hoặc lỗi ảnh hưởng người dùng vẫn cần được ưu tiên theo quy trình xử lý sự cố và bảo mật.

## Ví dụ: đánh giá một pull request

Giả sử PR bổ sung chức năng nhập danh sách đơn hàng. CI chạy unit test, tạo báo cáo coverage và gửi thay đổi đến công cụ phân tích. Báo cáo cho thấy:

- Một nhánh xử lý dữ liệu rỗng chưa có test.
- Đoạn kiểm tra định dạng đầu vào được sao chép từ một module khác.
- Hàm xử lý chính có nhiều nhánh điều kiện lồng nhau.
- Một cảnh báo bảo mật yêu cầu xem xét cách dữ liệu đầu vào được sử dụng trong truy vấn.

Nhóm không nên chỉ nhìn tổng số cảnh báo rồi yêu cầu người viết “làm sạch” tất cả. Người viết và reviewer cần kiểm tra từng phát hiện: bổ sung test cho dữ liệu rỗng và các trường hợp biên; quyết định có nên dùng chung logic xác thực hay giữ riêng theo ranh giới nghiệp vụ; tách nhánh xử lý nếu việc đó làm luồng dễ hiểu hơn; và nhờ người phù hợp đánh giá hotspot bảo mật. Sau khi cập nhật, CI chạy lại trên commit mới. PR chỉ được hợp nhất khi các điều kiện Quality Gate được đáp ứng hoặc ngoại lệ hợp lệ đã được phê duyệt.

Một cấu hình CI ở mức khái niệm có thể trông như sau:

```yaml
# Pseudocode minh họa; thay bằng lệnh của công cụ CI và scanner đang dùng.
pull_request:
  steps:
    - run: unit-tests --with-coverage
    - run: publish-coverage-report
    - run: code-quality-scan --project current-change
    - run: wait-for-quality-gate
```

Trong triển khai thật, token của scanner và thông tin kết nối nên được lưu trong secret hoặc biến môi trường được quản lý bởi CI. Không đưa token vào mã nguồn hoặc file cấu hình được commit. Bước chờ Quality Gate cần trả trạng thái thất bại cho CI khi gate không đạt; nếu chỉ tải báo cáo mà không truyền kết quả về PR, nhóm sẽ khó dùng gate như một điều kiện hợp nhất.

## Bắt đầu áp dụng trong một nhóm phát triển

Có thể triển khai theo từng bước để kiểm tra liên tục trở thành một phần tự nhiên của quy trình:

1. **Chọn phạm vi:** xác định repository, ngôn ngữ, nhánh chính và những thành phần có rủi ro cao cần kiểm tra trước.
2. **Thống nhất Quality Profile:** chọn các rule hữu ích cho ngôn ngữ và tiêu chuẩn của nhóm; chạy thử để nhận diện cảnh báo sai hoặc rule gây quá nhiều nhiễu.
3. **Đo baseline:** phân tích mã hiện tại, lưu lại nợ kỹ thuật và xác định cách công cụ nhận diện mã mới.
4. **Thiết kế Quality Gate:** bắt đầu với một số điều kiện có ý nghĩa, chẳng hạn không thêm lỗi hoặc lỗ hổng nghiêm trọng và đặt mục tiêu coverage phù hợp cho mã mới. Điều chỉnh theo dữ liệu thực tế thay vì chọn ngưỡng chỉ vì một con số phổ biến.
5. **Tích hợp vào CI và PR:** hiển thị kết quả ở nơi người viết và reviewer đang làm việc; bảo đảm trạng thái gate gắn với đúng commit.
6. **Phân công xử lý:** xác định ai sửa bug, ai xem xét hotspot, ai quản lý profile và ai có quyền phê duyệt ngoại lệ.
7. **Xem lại định kỳ:** theo dõi cảnh báo mới, thời gian xử lý, xu hướng coverage và duplication; tinh chỉnh rule hoặc gate khi dữ liệu cho thấy cấu hình không còn phù hợp.

Một số dấu hiệu cho thấy cách triển khai cần điều chỉnh là PR thường xuyên bị chặn bởi cảnh báo không liên quan, nhóm tắt rule hàng loạt, coverage tăng nhưng lỗi vẫn lọt qua, hoặc báo cáo được tạo ra mà không có người xử lý. Khi gặp các dấu hiệu này, hãy xem lại chất lượng rule, cách đo, ngưỡng gate và trách nhiệm của nhóm trước khi thêm nhiều điều kiện hơn.

Kiểm tra chất lượng liên tục phát huy tác dụng khi nó tạo được phản hồi nhanh, nhất quán và có thể hành động. Rule giúp nhận diện vấn đề cụ thể; Quality Profile thống nhất cách kiểm tra; Quality Gate chuyển kết quả thành quyết định trong CI; còn coverage, duplication, complexity và cảnh báo giúp nhóm hiểu nơi cần cải thiện. Kết hợp các thành phần này với kiểm thử và review có trách nhiệm sẽ giúp chất lượng mã được duy trì qua từng thay đổi, thay vì chỉ được đánh giá ở cuối dự án.
