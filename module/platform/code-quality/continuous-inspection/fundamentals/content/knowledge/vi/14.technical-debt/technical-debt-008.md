# Theo dõi nợ mới, nợ được xử lý và nợ tái xuất hiện

Nợ kỹ thuật (technical debt) tích lũy khi nhóm chọn một giải pháp giúp hoàn thành công việc trước mắt nhưng tạo thêm chi phí hoặc rủi ro cho những thay đổi về sau. Ví dụ, một nhóm có thể sao chép logic để kịp phát hành, trì hoãn viết test cho một luồng quan trọng, giữ một API cũ vì chưa thể chuyển đổi ngay, hoặc chấp nhận một cấu trúc phức tạp để đáp ứng thời hạn. Những lựa chọn này có thể hợp lý trong một bối cảnh cụ thể, nhưng cần được ghi nhận và theo dõi để nhóm hiểu chi phí còn lại.

Kiểm tra chất lượng mã liên tục giúp phát hiện một phần nợ kỹ thuật qua rule, quality profile và các chỉ số như coverage, duplication, complexity. Tuy nhiên, không phải mọi cảnh báo đều là nợ kỹ thuật và không phải mọi khoản nợ đều được công cụ phân tích tự động phát hiện. Muốn quản lý được nợ mới phát sinh, nợ đã trả và nợ tái xuất hiện, nhóm cần kết hợp kết quả phân tích với quyết định kỹ thuật trong review, thông tin commit/PR, ước lượng công sức khắc phục và bằng chứng xác minh sau sửa.

## Nợ kỹ thuật là gì và vì sao cần theo dõi theo dòng thời gian?

Nợ kỹ thuật là phần chi phí tương lai phát sinh từ một lựa chọn kỹ thuật khiến việc hiểu, kiểm thử, vận hành hoặc thay đổi hệ thống trở nên tốn kém hơn. Ẩn dụ “nợ” thường phân biệt hai thành phần:

- **Phần gốc (principal):** công sức hoặc chi phí ước tính để đưa thiết kế, mã nguồn, test, cấu hình hoặc dependency về trạng thái mong muốn.
- **Phần lãi (interest):** chi phí phát sinh khi tiếp tục làm việc trên nền tảng chưa được cải thiện, chẳng hạn thời gian phải sửa nhiều nơi, tốc độ phát triển chậm, lỗi lặp lại hoặc rủi ro vận hành tăng.

Phần gốc thường có thể ước lượng bằng giờ hoặc ngày công khắc phục. Phần lãi khó đo trực tiếp hơn; nhóm thường dùng các dấu hiệu như thời gian thực hiện thay đổi, số lần phát sinh lỗi, thời gian điều tra sự cố hoặc số module phải sửa cùng lúc.

Nợ kỹ thuật có thể được tạo ra có chủ đích hoặc vô tình. Một quyết định tạm thời có thể là lựa chọn hợp lý nếu nhóm hiểu tác động, ghi nhận lý do, có người chịu trách nhiệm và biết khi nào cần xem xét lại. Vấn đề xuất hiện khi khoản nợ không được nhìn thấy, không có chủ sở hữu hoặc tiếp tục tăng mà không ai nhận ra.

Theo dõi theo thời gian cần trả lời ba câu hỏi riêng:

1. **Nợ mới:** thay đổi nào đã đưa thêm nợ vào hệ thống hoặc làm khoản nợ hiện có nặng hơn?
2. **Nợ được xử lý:** khoản nợ nào đã được khắc phục và có bằng chứng xác nhận?
3. **Nợ tái xuất hiện:** khoản nợ nào đã được ghi nhận là xử lý nhưng sau đó quay lại, và vì sao biện pháp trước đó không được duy trì?

Nếu chỉ xem tổng số issue tại một thời điểm, nhóm sẽ không biết nợ tăng do PR mới, giảm do refactor, hay xuất hiện lại sau khi đóng. Cần theo dõi cả lượng nợ đang tồn tại (stock) và dòng thay đổi trong từng kỳ (flow).

## Phân biệt nợ kỹ thuật với phát hiện của công cụ

Bug, vulnerability và code smell là các nhóm phát hiện mô tả bản chất vấn đề. Nợ kỹ thuật mô tả chi phí hoặc rủi ro tương lai mà nhóm đang mang theo. Một code smell có thể là nợ kỹ thuật nếu nó làm tăng chi phí thay đổi; một vulnerability cần được xử lý theo quy trình bảo mật và không nên bị xem nhẹ bằng cách gọi đơn giản là “nợ”. Một bug có thể là lỗi cần sửa ngay, trong khi một quyết định dùng API cũ có thể là nợ cần kế hoạch chuyển đổi.

Không nên tự động chuyển mọi issue do scanner tạo ra thành một khoản nợ có cùng mức độ. Cần đánh giá nguyên nhân, tác động và cách khắc phục.

| Thông tin | Nó mô tả điều gì? | Ví dụ |
|---|---|---|
| Finding / issue | Một phát hiện cụ thể từ rule hoặc review | Hàm có complexity vượt ngưỡng |
| Loại phát hiện | Bản chất của vấn đề | Bug, code smell, vulnerability, hotspot |
| Nợ kỹ thuật | Chi phí hoặc rủi ro tương lai do lựa chọn kỹ thuật | Logic nghiệp vụ bị sao chép khiến thay đổi phải sửa nhiều module |
| Mức độ nghiêm trọng | Hậu quả kỹ thuật theo thang của công cụ | Critical, major hoặc mức tương đương |
| Ưu tiên xử lý | Thứ tự công việc trong bối cảnh dự án | Xử lý trong sprint hiện tại hoặc lên kế hoạch sau |
| Công sức khắc phục | Ước lượng phần gốc cần bỏ ra để xử lý | Khoảng 4–6 giờ để tách logic và bổ sung test |

Một finding có thể liên quan đến một khoản nợ; một khoản nợ cũng có thể gồm nhiều finding, nhiều file hoặc một quyết định kiến trúc không được scanner phát hiện. Cần tránh đếm cùng một vấn đề nhiều lần khi tổng hợp số liệu.

## Ba dòng thay đổi của nợ kỹ thuật

### Nợ mới phát sinh

Nợ mới là khoản nợ được đưa vào hoặc làm tăng thêm bởi một thay đổi trong kỳ. Nó có thể xuất hiện khi:

- Sao chép logic đã tồn tại thay vì dùng thành phần chung phù hợp.
- Thêm một nhánh phức tạp mà không tách trách nhiệm hoặc bổ sung test cần thiết.
- Trì hoãn xử lý một dependency đã lỗi thời dù đã biết kế hoạch nâng cấp.
- Bổ sung workaround tạm thời mà không ghi nhận giới hạn hoặc điều kiện loại bỏ.
- Thêm API hoặc cấu trúc mới làm tăng coupling với thành phần cũ.
- Chấp nhận một ngoại lệ trong quality gate mà không có thời hạn xem xét.

Một PR có thể tạo nợ mới dù không có issue nào vượt ngưỡng của scanner. Ví dụ, thiết kế mới phụ thuộc trực tiếp vào nhiều dịch vụ khiến việc thay đổi sau này khó hơn, nhưng rule hiện tại không phát hiện được quan hệ phụ thuộc đó. Review cần ghi nhận khoản nợ nếu có bằng chứng về chi phí tương lai.

Ngược lại, một issue được phát hiện lần đầu trong kỳ chưa chắc là nợ mới. Có thể rule vừa được bật, phạm vi vừa được mở rộng hoặc scanner vừa nâng phiên bản. Nhóm cần xác định thời điểm vấn đề được đưa vào mã và thời điểm nó được phát hiện.

### Nợ được xử lý

Nợ được xử lý là khoản nợ đã có thay đổi khắc phục và được xác nhận bằng bằng chứng phù hợp. Việc tạo PR, đóng ticket hoặc thấy số issue giảm chưa đủ để kết luận nợ đã được trả.

Ví dụ, nhóm tách một đoạn logic trùng lặp thành thành phần dùng chung. Để xác nhận khoản nợ được xử lý, cần kiểm tra các luồng gọi đã dùng đúng thành phần mới, test bảo vệ hành vi đều đạt, phân tích lại cho thấy duplication trong phạm vi mục tiêu đã giảm và không tạo ra coupling mới khó kiểm soát.

Một khoản nợ chỉ nên chuyển sang trạng thái đã xác minh khi:

- Thay đổi khắc phục đúng nguyên nhân hoặc đạt mục tiêu đã thống nhất.
- Test, review hoặc kiểm tra phù hợp đã hoàn tất.
- Phân tích lại trên đúng commit cho kết quả mong đợi.
- Phạm vi và cấu hình đo đủ tương đương để so sánh trước/sau.
- Có liên kết đến commit, PR và kết quả xác minh.

Nếu một phần nợ được xử lý, cần cập nhật phần còn lại thay vì đóng toàn bộ khoản nợ. Ví dụ, trong ba module có logic lặp, PR chỉ chuyển đổi được hai module thì khoản nợ còn lại vẫn tồn tại ở module thứ ba.

### Nợ tái xuất hiện

Nợ tái xuất hiện là khoản nợ đã được xác nhận xử lý hoặc đóng nhưng một thay đổi sau đó làm vấn đề quay lại. Nguyên nhân có thể là:

- Một commit hoàn tác hoặc bỏ mất phần refactor trước.
- Một module khác sao chép lại logic đã được gom về thành phần dùng chung.
- Test hồi quy không bảo vệ đúng hành vi hoặc bị xóa trong một lần sửa khác.
- Workaround tạm thời được giữ lại lâu hơn dự kiến và trở thành cách triển khai mặc định.
- Dependency được nâng cấp rồi quay lại phiên bản cũ.
- Ngoại lệ quality gate hết hạn nhưng vẫn được duy trì trong cấu hình.

Nhóm cần phân biệt cùng một khoản nợ quay lại với một khoản nợ mới có cùng kiểu. Nếu cùng vị trí và cùng nguyên nhân quay lại, có thể mở lại hồ sơ cũ để giữ lịch sử. Nếu một module khác lặp lại cùng mẫu, nên tạo hồ sơ mới và liên kết với vấn đề gốc hoặc nguyên nhân chung. Không nên gộp hai vị trí khác nhau thành một khoản nợ nếu điều đó làm mất khả năng truy vết và phân công.

## Theo dõi cả lượng nợ và dòng thay đổi

Một bảng theo dõi chỉ có số nợ hiện tại không thể giải thích xu hướng. Nhóm nên ghi nhận lượng nợ đầu kỳ, nợ mới, nợ tái xuất hiện, nợ được xử lý và các điều chỉnh phạm vi.

Một phương trình quản lý đơn giản là:

\[
\text{Nợ cuối kỳ} = \text{Nợ đầu kỳ} + \text{Nợ mới} + \text{Nợ tái xuất hiện} - \text{Nợ đã xử lý} \pm \text{Điều chỉnh phạm vi}
\]

Đây là phương trình theo dõi quản trị, không phải công thức chuẩn hóa bắt buộc của mọi công cụ. Mỗi thành phần phải dùng cùng đơn vị và quy tắc ghi nhận. Nếu đo bằng công sức khắc phục ước tính, tất cả giá trị cộng trừ cần là effort; không cộng số issue với số giờ.

### Ví dụ tính dòng nợ trong một sprint

Giả sử đầu sprint, backlog có 120 giờ công sức khắc phục ước tính. Trong sprint:

- PR mới tạo thêm 18 giờ nợ.
- Một khoản nợ đã xử lý trước đó quay lại, ước tính 6 giờ.
- Nhóm khắc phục và xác minh được 25 giờ nợ.
- Không có thay đổi phạm vi đo.

Khi đó:

\[
120 + 18 + 6 - 25 = 119\text{ giờ}
\]

Backlog cuối kỳ là 119 giờ. Dù nhóm đã xử lý nhiều hơn lượng nợ mới phát sinh, khoản nợ tái xuất hiện làm giảm một phần kết quả. Nếu chỉ báo cáo “đã trả 25 giờ” mà không nêu 18 giờ nợ mới và 6 giờ nợ quay lại, nhóm sẽ có bức tranh thiếu chính xác.

### Điều chỉnh phạm vi phải được ghi riêng

Số nợ có thể thay đổi khi nhóm bật thêm rule, thêm module vào phân tích, thay thuật toán ước lượng remediation effort hoặc phát hiện một nhóm vấn đề chưa được ghi nhận. Đây là điều chỉnh phạm vi hoặc phương pháp đo, không phải nợ mới do PR hiện tại tạo ra.

Khi có điều chỉnh, cần lưu lý do và thời điểm. Nếu có thể, chạy lại baseline với cấu hình mới để tạo mốc so sánh. Không cộng phần tăng do mở rộng phạm vi vào nợ mới mà không giải thích.

## Đo nợ kỹ thuật bằng công sức và chỉ số hỗ trợ

Không có một metric duy nhất mô tả đầy đủ nợ kỹ thuật. Nhóm có thể theo dõi nhiều đại lượng bổ sung nhau.

### Remediation effort

Remediation effort là công sức ước tính để khắc phục một issue hoặc khoản nợ. Công cụ phân tích có thể cung cấp effort theo quy tắc, còn nhóm có thể điều chỉnh dựa trên độ phức tạp thực tế, test cần bổ sung, rủi ro triển khai và phối hợp giữa các module.

Ước lượng nên được xem là khoảng hoặc mức tương đối khi độ bất định cao. Ví dụ, “4–8 giờ” có thể trung thực hơn một con số “6 giờ” tạo cảm giác chính xác giả. Sau khi xử lý, so sánh effort thực tế với ước lượng để hiệu chỉnh cách dự báo cho các khoản tương tự.

### Debt stock và debt flow

- **Debt stock:** tổng nợ còn tồn tại tại một thời điểm, theo đơn vị đã chọn.
- **Debt inflow:** nợ mới được thêm vào trong kỳ.
- **Debt repayment/outflow:** nợ đã được xử lý và xác minh trong kỳ.
- **Debt reintroduced:** nợ đã đóng nhưng quay lại.
- **Net change:** mức thay đổi ròng của lượng nợ trong kỳ.

Theo dõi riêng từng dòng giúp nhóm biết nợ đang tăng vì phát sinh nhiều, vì xử lý chậm hay vì các khoản đã sửa liên tục quay lại.

### Technical Debt Ratio

Một số nền tảng dùng tỷ lệ nợ kỹ thuật (Technical Debt Ratio) để so sánh effort khắc phục với một ước lượng chi phí phát triển phần mềm. Cách tính và mẫu số phụ thuộc công cụ, nên không có một công thức phổ quát có thể áp dụng mà không kiểm tra định nghĩa.

Khi sử dụng ratio, cần ghi rõ:

- Effort khắc phục lấy từ rule, ước lượng của nhóm hay nguồn nào.
- Mẫu số đại diện cho chi phí phát triển, quy mô mã hay cách tính khác.
- Phạm vi đo là toàn dự án, module hay mã mới.
- Phiên bản công cụ và cấu hình tạo ra giá trị.

Không so sánh ratio giữa các công cụ hoặc dự án nếu phương pháp tính khác nhau. Ratio thấp cũng không chứng minh không có rủi ro nghiêm trọng; một vulnerability quan trọng có thể nằm trong dự án có tổng debt ratio thấp.

### Debt age và thời gian xử lý

Tuổi nợ cho biết một khoản nợ đã tồn tại bao lâu. Thời gian xử lý cho biết khoảng thời gian từ lúc ghi nhận hoặc tiếp nhận đến khi được xác minh khắc phục. Hai đại lượng giúp nhận ra vấn đề bị trì hoãn, nhưng cần diễn giải theo loại nợ và mức rủi ro.

Một code smell ít ảnh hưởng có thể tồn tại lâu mà không tạo chi phí lớn. Một vulnerability có thể cần xử lý ngay dù vừa được phát hiện. Vì vậy, không nên ưu tiên chỉ theo tuổi issue.

### Tỷ lệ tái xuất hiện

Tỷ lệ tái xuất hiện có thể được theo dõi bằng số khoản nợ đã đóng nhưng quay lại chia cho số khoản nợ đã đóng trong một kỳ hoặc một cohort. Cần định nghĩa rõ kỳ theo dõi và cách nhận diện cùng một khoản nợ. Nếu chỉ đếm cảnh báo giống nhau ở vị trí khác, tỷ lệ sẽ phản ánh tái diễn của mẫu lỗi hơn là cùng khoản nợ quay lại.

### Chỉ số về chất lượng mã

Coverage, duplication, complexity và số issue có thể là tín hiệu giúp nhận diện nợ:

| Chỉ số | Dấu hiệu nợ có thể liên quan | Giới hạn |
|---|---|---|
| Coverage | Thiếu test cho vùng logic quan trọng hoặc nhánh khó kiểm thử | Coverage không đánh giá assertion có tốt hay không |
| Duplication | Logic lặp làm tăng chi phí sửa nhiều nơi | Không phải mọi đoạn lặp đều nên hợp nhất |
| Complexity | Hàm nhiều nhánh làm tăng chi phí hiểu, test và thay đổi | Complexity cao không tự chứng minh mã có lỗi |
| Issue theo rule | Mẫu mã có rủi ro hoặc khó bảo trì được phát hiện | Một finding không nhất thiết tương đương một khoản nợ độc lập |

Các chỉ số nên được đọc cùng lịch sử thay đổi, mức độ quan trọng của module và bằng chứng vận hành. Không nên biến một metric riêng lẻ thành tổng điểm nợ nếu chưa hiểu cách tính.

## Ghi nhận khoản nợ ngay khi phát sinh

Nợ mới cần được nhận diện gần thời điểm quyết định kỹ thuật được đưa vào. Nếu đợi đến đợt quét hoặc refactor sau, nhóm có thể quên lý do, người quyết định và điều kiện cần loại bỏ workaround.

Một khoản nợ nên có hồ sơ tối thiểu:

| Trường | Nội dung cần lưu |
|---|---|
| ID | Mã duy nhất để liên kết PR, issue và dashboard |
| Mô tả | Vấn đề hoặc lựa chọn kỹ thuật đang tạo chi phí tương lai |
| Lý do phát sinh | Ràng buộc thời gian, dependency, tương thích hoặc quyết định thiết kế |
| Phạm vi | Repository, module, file, dịch vụ hoặc luồng nghiệp vụ |
| Nguồn | Commit, PR, review hoặc finding liên quan |
| Bản chất | Maintainability, test gap, dependency, kiến trúc, cấu hình hoặc nhóm phù hợp khác |
| Tác động | Chi phí thay đổi, rủi ro lỗi, bảo mật, vận hành hoặc khả năng mở rộng |
| Effort khắc phục | Ước lượng và mức độ tin cậy của ước lượng |
| Owner | Người hoặc nhóm chịu trách nhiệm theo dõi |
| Kế hoạch | Mốc xem xét, điều kiện loại bỏ hoặc thời hạn |
| Bằng chứng | Rule, metric, review note, test hoặc dữ liệu sự cố |

Không phải khoản nợ nào cũng cần một ticket riêng. Nhóm có thể gom các finding có cùng nguyên nhân và cùng biện pháp xử lý thành một hồ sơ nợ, nhưng vẫn cần giữ liên kết tới từng vị trí và issue để tránh mất khả năng truy vết.

### Ghi nhận quyết định chấp nhận nợ

Nếu nhóm chủ động chấp nhận workaround để đáp ứng một ràng buộc, hồ sơ cần ghi rõ:

- Vì sao lựa chọn tạm thời phù hợp trong thời điểm đó.
- Hạn chế và rủi ro được chấp nhận.
- Biện pháp giảm thiểu trong thời gian chờ.
- Điều kiện kích hoạt việc xem xét lại.
- Người phê duyệt và owner.

Không nên dùng nhãn “tạm thời” mà không có điều kiện kết thúc. Nếu không có ngày hoặc sự kiện xem xét lại, workaround có thể trở thành thiết kế lâu dài mà không có quyết định rõ ràng.

## Nhận diện nợ mới trong commit, PR và CI

Phân tích liên tục giúp phát hiện một phần nợ mới ngay khi thay đổi được tạo. Quy trình có thể vận hành như sau:

1. Developer tạo commit và mở PR.
2. CI build đúng commit, chạy test và phân tích mã theo quality profile.
3. Scanner tạo finding và metric cho mã mới; hệ thống đối chiếu baseline để phân biệt vấn đề mới với issue cũ.
4. Reviewer xem các finding cùng thay đổi kiến trúc, test gap, dependency hoặc workaround được ghi trong mô tả PR.
5. Nhóm quyết định finding nào là nợ kỹ thuật, mức tác động và effort khắc phục.
6. Nợ mới được sửa ngay, hoặc được ghi thành khoản nợ có owner, lý do và kế hoạch nếu được chấp nhận.
7. Quality gate áp dụng điều kiện bắt buộc đối với mã mới theo chính sách.
8. Sau hợp nhất, dashboard cập nhật stock và flow của nợ kỹ thuật.

```mermaid
flowchart TD
    A[Commit và mở PR] --> B[Build, test và phân tích]
    B --> C[Đối chiếu baseline và phát hiện vấn đề mới]
    C --> D[Review finding và quyết định kỹ thuật]
    D --> E{Có tạo nợ kỹ thuật?}
    E -->|Không| F[Tiếp tục review các điều kiện khác]
    E -->|Có| G{Có thể xử lý trong PR?}
    G -->|Có| H[Sửa và bổ sung test]
    H --> I[Phân tích lại và xác minh]
    G -->|Chưa| J[Ghi hồ sơ nợ, owner và kế hoạch]
    J --> K[Chấp nhận theo chính sách]
    I --> L[Hợp nhất theo quality gate]
    K --> L
    F --> L
    L --> M[Cập nhật debt stock và dashboard]
```

Quality gate không cần chặn mọi khoản nợ. Nhóm có thể đặt điều kiện cứng cho vulnerability, bug blocker hoặc metric mã mới, trong khi các quyết định thiết kế được ghi nhận và xử lý qua review/backlog. Điều quan trọng là nợ được nhìn thấy và có người chịu trách nhiệm, không bị biến mất khỏi báo cáo.

## Xác nhận nợ đã được xử lý

Khi một khoản nợ được sửa, nhóm cần kiểm tra kết quả ở cả cấp mã và cấp mục tiêu ban đầu. Chỉ số có thể giảm nhưng nguyên nhân chưa chắc đã được giải quyết; ngược lại, một refactor tốt có thể không làm giảm mọi metric nhưng vẫn loại bỏ chi phí thay đổi cụ thể.

### Xác minh đúng phạm vi

Chạy phân tích trên đúng commit chứa bản sửa. Đảm bảo module, file, rule và profile vẫn được áp dụng. Nếu cảnh báo biến mất vì file bị loại khỏi phạm vi, rule bị tắt hoặc baseline thay đổi, đó không phải bằng chứng khoản nợ đã được xử lý.

### Xác minh mục tiêu khắc phục

Đối chiếu kết quả với mô tả khoản nợ. Nếu mục tiêu là loại bỏ duplication, kiểm tra các vị trí lặp đã được xử lý và logic nghiệp vụ vẫn đúng. Nếu mục tiêu là giảm complexity, xem trách nhiệm và luồng điều khiển mới có rõ hơn không, không chỉ nhìn con số giảm. Nếu mục tiêu là bổ sung test, kiểm tra test thực sự xác nhận hành vi quan trọng.

### Xác minh hành vi và rủi ro hồi quy

Chạy test hồi quy, review thay đổi và kiểm tra các trường hợp biên. Với khoản nợ liên quan kiến trúc hoặc dependency, cần kiểm tra các module phụ thuộc, tương thích và cách triển khai. Một khoản nợ có thể được giải quyết về mặt cấu trúc nhưng tạo ra chi phí mới ở nơi khác; cần ghi nhận sự dịch chuyển đó.

### Đóng hồ sơ bằng bằng chứng

Hồ sơ nên lưu commit/PR, kết quả phân tích trước và sau, test liên quan, review note và ngày xác minh. Nếu chỉ xử lý một phần, cập nhật effort còn lại và giữ trạng thái đang mở hoặc một trạng thái một phần theo workflow nhóm.

## Điều tra khi nợ tái xuất hiện

Khi một khoản nợ đã đóng quay lại, cần tìm hiểu vì sao cách sửa trước không được giữ. Việc chỉ tạo ticket mới và sửa lần nữa có thể giải quyết triệu chứng nhưng bỏ lỡ nguyên nhân khiến nợ lặp lại.

Một trình tự điều tra hữu ích:

1. **Đối chiếu hồ sơ cũ:** xác định ID, vị trí, mô tả, finding, effort và trạng thái đã đóng.
2. **Xác minh cùng khoản nợ hay mẫu tương tự:** so sánh nguyên nhân, phạm vi và vị trí logic.
3. **Tìm commit/PR liên quan:** xác định thay đổi nào hoàn tác, bỏ qua hoặc tái tạo vấn đề.
4. **Đọc bằng chứng xác minh trước:** xem test, review và phân tích nào đã được dùng để đóng hồ sơ.
5. **Tìm lỗ hổng trong biện pháp phòng ngừa:** test không bảo vệ đúng hành vi, rule không bao phủ pattern, helper không được dùng hoặc review thiếu tiêu chí.
6. **Mở lại hoặc liên kết hồ sơ:** giữ lịch sử và phân công owner rõ ràng.
7. **Sửa nguyên nhân và cập nhật phòng ngừa:** bổ sung test hồi quy, cải thiện rule/profile, hướng dẫn review hoặc kiến trúc nếu phù hợp.
8. **Xác minh lại và theo dõi:** chạy phân tích/test trên commit mới và quan sát các kỳ tiếp theo.

### Cùng khoản nợ quay lại hay khoản nợ mới cùng mẫu?

| Tình huống | Cách ghi nhận phù hợp |
|---|---|
| Refactor cũ bị hoàn tác và cùng logic lặp xuất hiện lại ở vị trí ban đầu | Mở lại hồ sơ cũ hoặc đánh dấu tái xuất hiện, giữ liên kết lịch sử |
| Module khác sao chép logic cũ và tạo chi phí tương tự | Tạo hồ sơ nợ mới, liên kết với khoản nợ gốc hoặc pattern chung |
| Rule mới được bật và phát hiện một issue đã tồn tại từ lâu | Ghi nhận là nợ/issue tồn đọng được phát hiện mới, không tự coi là nợ vừa phát sinh |
| Baseline hoặc phạm vi thay đổi làm issue chuyển nhóm | Ghi nhận điều chỉnh phương pháp/phạm vi, không gọi là tái xuất hiện nếu không có bằng chứng |
| Test hồi quy bị xóa và lỗi hành vi quay lại | Mở lại vấn đề liên quan, điều tra commit xóa test và bổ sung kiểm soát |

Giữ đúng quan hệ giữa hồ sơ cũ và mới giúp báo cáo không đếm trùng, đồng thời cho thấy một mẫu nợ đang lặp ở nhiều khu vực.

## Ưu tiên trả nợ theo tác động, không chỉ theo số lượng

Không phải khoản nợ có effort lớn nhất là khoản cần xử lý đầu tiên. Một khoản nợ nhỏ trong luồng xác thực có thể có rủi ro cao hơn một đợt refactor lớn ở module ít quan trọng. Ngược lại, một khoản nợ có effort lớn nhưng gây chậm mọi thay đổi có thể tạo chi phí lãi đáng kể.

Khi ưu tiên, cân nhắc:

- **Tác động nghiệp vụ:** ảnh hưởng đến giao dịch, người dùng, dữ liệu hoặc tính sẵn sàng.
- **Mức phơi nhiễm và bảo mật:** khả năng bị khai thác, quyền cần có và ranh giới tin cậy.
- **Chi phí lãi:** thời gian bổ sung mỗi lần thay đổi, số nơi phải đồng bộ và công sức điều tra.
- **Tần suất thay đổi:** module được chỉnh sửa thường xuyên có thể mang lại lợi ích trả nợ sớm.
- **Khả năng tái diễn:** khoản nợ đã quay lại nhiều lần cho thấy biện pháp phòng ngừa chưa hiệu quả.
- **Effort và rủi ro khắc phục:** thời gian, phụ thuộc, nguy cơ hồi quy và khả năng chia nhỏ công việc.
- **Cơ hội thực hiện:** PR hiện tại, đợt nâng cấp dependency hoặc thay đổi kiến trúc có thể tạo thời điểm phù hợp.

Nhóm có thể dùng ma trận ưu tiên định tính:

| Ưu tiên | Đặc điểm | Cách hành động |
|---|---|---|
| Khẩn cấp | Rủi ro bảo mật hoặc chức năng nghiêm trọng, có khả năng ảnh hưởng production | Giảm thiểu và khắc phục theo quy trình sự cố/rủi ro |
| Cao | Chi phí lãi lớn, module quan trọng, nợ thường xuyên gây lỗi hoặc cản trở thay đổi | Đưa vào kế hoạch gần nhất, có owner và mốc xác minh |
| Trung bình | Tạo thêm công sức nhưng có thể kiểm soát trong ngắn hạn | Lên backlog và xử lý khi có cơ hội thay đổi phù hợp |
| Thấp | Tác động hạn chế, ít thay đổi và chưa có dấu hiệu gây sự cố | Theo dõi, rà soát định kỳ và tránh refactor không cần thiết |

Ma trận này là gợi ý lập kế hoạch. Với vulnerability hoặc rủi ro tuân thủ, phải áp dụng quy trình chuyên môn của tổ chức thay vì chỉ dùng điểm ưu tiên chung.

## Dashboard theo dõi nợ mới, nợ đã xử lý và nợ tái xuất hiện

Dashboard cần cho thấy cả lượng nợ hiện tại và các dòng thay đổi. Một bố cục thực tế có thể gồm:

### Tổng quan lượng nợ

- Tổng remediation effort còn lại.
- Số khoản nợ đang mở theo mức độ ưu tiên.
- Nợ theo module, loại vấn đề và owner.
- Tuổi của khoản nợ và các ngoại lệ quá hạn.

### Dòng nợ theo kỳ

- Effort nợ mới phát sinh trong tuần/sprint/tháng.
- Effort nợ được xử lý và xác minh.
- Effort nợ tái xuất hiện.
- Điều chỉnh do thay đổi rule, baseline hoặc phạm vi.
- Mức thay đổi ròng của stock.

### Chất lượng xử lý

- Tỷ lệ khoản nợ được đóng với đủ bằng chứng.
- Tỷ lệ tái xuất hiện trong một khoảng theo dõi đã định nghĩa.
- Chênh lệch giữa effort ước tính và effort thực tế.
- Thời gian từ ghi nhận đến có owner, từ nhận xử lý đến xác minh.
- Số khoản nợ không có owner hoặc kế hoạch.

### Hiệu quả của cải tiến

- Xu hướng coverage, duplication và complexity trên phạm vi ổn định.
- Số finding mới trên mã mới.
- Số finding tồn đọng đã xử lý.
- Số lần issue tái xuất hiện theo rule hoặc module.
- Các thay đổi profile, baseline và exclusions ảnh hưởng đến khả năng so sánh.

Không nên dùng dashboard như bảng xếp hạng cá nhân. Nợ kỹ thuật thường là kết quả của quyết định nhóm, lịch sử kiến trúc và ràng buộc sản phẩm. Dữ liệu nên giúp xác định điểm nghẽn và hướng cải tiến, không khuyến khích đóng ticket nhanh hoặc giảm số liệu bằng cách loại trừ tùy tiện.

## Ví dụ xuyên suốt: nợ duplication được tạo, trả và tái xuất hiện

Một nhóm phát triển dịch vụ đơn hàng có ba module cùng triển khai logic kiểm tra trạng thái giao dịch. Trong một PR, để kịp phát hành, developer sao chép một đoạn kiểm tra từ module `checkout` sang `refund`. Review nhận ra logic lặp nhưng quyết định chấp nhận tạm thời vì cần hoàn tất thay đổi gấp.

### Ghi nhận nợ mới

Nhóm tạo hồ sơ `TD-104` với phạm vi hai module, mô tả logic kiểm tra trạng thái bị sao chép, lý do phát sinh, owner và effort dự kiến 6–8 giờ. Finding duplication từ scanner được liên kết với hồ sơ. PR vẫn phải đáp ứng các điều kiện quality gate bắt buộc; quyết định chấp nhận khoản nợ được ghi rõ và có thời hạn xem xét.

### Xác nhận nợ đã được xử lý

Ở sprint sau, nhóm tạo một thành phần dùng chung cho quy tắc trạng thái, chuyển hai module sang sử dụng và bổ sung test cho trạng thái hợp lệ, không hợp lệ và chuyển tiếp. CI chạy lại trên commit mới. Review xác nhận cả hai module dùng cùng quy tắc, test đạt và duplication trong phạm vi mục tiêu giảm. Hồ sơ `TD-104` được đóng với liên kết đến PR và báo cáo.

### Điều tra nợ tái xuất hiện

Vài tháng sau, một module `batch-reconciliation` thêm logic tương tự bằng cách sao chép từ một đoạn cũ trong tài liệu nội bộ. Scanner phát hiện duplication. Đây là vị trí mới nên nhóm tạo hồ sơ nợ mới, liên kết với `TD-104` như một lần tái diễn của cùng mẫu thiết kế. Nếu chính thành phần dùng chung bị thay thế bằng logic cũ trong `refund`, nhóm sẽ mở lại `TD-104` vì cùng khoản nợ đã quay lại.

Nhóm bổ sung hướng dẫn sử dụng thành phần dùng chung, cập nhật test ở các module và thêm bước review khi tạo logic trạng thái mới. Dashboard ghi nhận khoản nợ mới ở module batch, khoản nợ cũ vẫn đã xử lý và một quan hệ tái diễn cùng nguyên nhân. Cách ghi nhận này giúp nhóm hiểu cả kết quả trả nợ lẫn lỗ hổng trong cách phòng ngừa.

## Những sai lầm làm sai lệch số liệu nợ kỹ thuật

- **Coi mọi finding là một khoản nợ độc lập:** có thể đếm trùng một nguyên nhân xuất hiện ở nhiều dòng hoặc nhiều rule.
- **Coi issue phát hiện lần đầu là nợ mới:** rule hoặc phạm vi thay đổi có thể chỉ làm lộ nợ cũ.
- **Đóng nợ khi PR được merge:** chưa có bằng chứng rằng mục tiêu khắc phục đã đạt.
- **Chỉ ghi số nợ đã trả:** không ghi nợ mới và nợ tái xuất hiện khiến dòng nợ bị thiếu.
- **Cộng các đơn vị khác nhau:** trộn số issue, giờ công, phần trăm coverage và điểm severity trong cùng một tổng.
- **Dùng effort ước tính như số chính xác:** không ghi độ bất định và không hiệu chỉnh theo kết quả thực tế.
- **Đổi rule hoặc baseline mà không ghi nhận:** làm metric thay đổi nhưng dashboard diễn giải như chất lượng mã đã thay đổi.
- **Xem N/A hoặc exclusions là trả nợ:** bỏ mã khỏi phạm vi không có nghĩa nguyên nhân kỹ thuật được khắc phục.
- **Không phân biệt tái mở và mẫu lỗi mới ở nơi khác:** làm mất lịch sử hoặc đếm sai tỷ lệ tái xuất hiện.
- **Ưu tiên theo số lượng hoặc tuổi đơn thuần:** bỏ qua tác động, khả năng khai thác và chi phí lãi.
- **Đặt mục tiêu giảm debt ratio bằng mọi giá:** có thể dẫn đến refactor hình thức, giảm phạm vi đo hoặc né ghi nhận khoản nợ mới.
- **Không có owner và điều kiện kết thúc:** workaround tạm thời trở thành nợ vô thời hạn.

## Quy ước vận hành đề xuất

Để quản lý nợ kỹ thuật nhất quán, nhóm có thể thống nhất:

1. Mỗi khoản nợ quan trọng có ID, mô tả, phạm vi, owner, effort và lý do phát sinh.
2. Phân biệt finding với hồ sơ nợ; liên kết nhiều finding vào cùng khoản nợ khi chúng có chung nguyên nhân và cách khắc phục.
3. Gắn nợ mới với commit/PR đã đưa ra quyết định hoặc thay đổi tạo nợ.
4. Ghi nhận nợ mới, nợ được xử lý, nợ tái xuất hiện và điều chỉnh phạm vi thành các dòng riêng.
5. Chỉ tính nợ đã trả khi có phân tích, test hoặc review xác nhận mục tiêu khắc phục.
6. Khi nợ quay lại, đối chiếu hồ sơ cũ và phân biệt mở lại cùng khoản nợ với tạo hồ sơ mới cho vị trí khác.
7. Ước lượng effort theo đơn vị thống nhất và ghi độ bất định khi cần.
8. Ưu tiên theo rủi ro, chi phí lãi, tần suất thay đổi và khả năng khắc phục.
9. Theo dõi mã mới qua PR/CI và tiếp tục đo overall code để không bỏ quên nợ lịch sử.
10. Ghi nhận mọi thay đổi baseline, rule, profile, phạm vi và exclusions ảnh hưởng đến số liệu.
11. Rà soát khoản nợ không có owner, ngoại lệ quá hạn và nợ tái xuất hiện theo lịch.

## Checklist theo dõi vòng đời nợ kỹ thuật

- [ ] Đã xác định vấn đề có thực sự tạo chi phí hoặc rủi ro tương lai hay chỉ là một finding đơn lẻ.
- [ ] Khoản nợ có mô tả, phạm vi, nguồn phát sinh và owner.
- [ ] Nợ mới được liên kết với commit/PR và lý do quyết định.
- [ ] Effort khắc phục dùng đơn vị thống nhất và có ghi nhận độ bất định.
- [ ] Nợ tồn đọng được ưu tiên theo tác động, phơi nhiễm và chi phí lãi.
- [ ] Nợ đã xử lý có kết quả phân tích/test/review xác nhận trên đúng commit.
- [ ] Nợ tái xuất hiện được đối chiếu với lịch sử và nguyên nhân gốc.
- [ ] Cùng một khoản nợ không bị đếm nhiều lần qua các finding liên quan.
- [ ] Dashboard tách stock, nợ mới, nợ đã trả, nợ tái xuất hiện và điều chỉnh phạm vi.
- [ ] Thay đổi baseline, rule và exclusions được ghi nhận để bảo toàn khả năng so sánh.
- [ ] Ngoại lệ và workaround có thời hạn, owner và điều kiện xem xét lại.

## Kết luận

Theo dõi nợ kỹ thuật cần nhìn cả lượng nợ đang tồn tại và dòng nợ mới, nợ được xử lý, nợ tái xuất hiện. Finding từ scanner là nguồn bằng chứng quan trọng nhưng không tự động tương đương với một khoản nợ; nhóm cần xác định nguyên nhân, chi phí tương lai, phạm vi và cách khắc phục. Nợ chỉ được xem là đã trả khi thay đổi được xác minh trên đúng commit bằng phân tích, test hoặc review phù hợp. Khi vấn đề quay lại, cần giữ liên kết với lịch sử để tìm ra lỗ hổng trong biện pháp phòng ngừa. Với hồ sơ có owner, effort nhất quán, baseline rõ ràng và dashboard theo dõi stock/flow, nhóm có thể kiểm soát nợ mới qua commit, PR và CI, giảm nợ cũ theo rủi ro và ngăn các khoản đã xử lý tiếp tục quay lại.
