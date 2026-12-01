# Xây dựng danh mục khả năng theo nhu cầu thay vì tập hợp công cụ sẵn có

## Bắt đầu từ công việc của lập trình viên

Một Internal Developer Platform (IDP) tạo giá trị khi giúp lập trình viên hoàn thành công việc nhanh hơn, an toàn hơn và ít phải phối hợp thủ công hơn. Vì vậy, khi thiết kế sản phẩm nền tảng, câu hỏi đầu tiên không nên là tổ chức đang có những công cụ nào hoặc muốn triển khai thêm công nghệ gì. Câu hỏi cần trả lời là: **lập trình viên cần hoàn thành công việc nào, điều gì đang cản trở họ và nền tảng có thể cung cấp khả năng nào để giải quyết trở ngại đó?**

Một danh sách công cụ có thể bao gồm Kubernetes, hệ thống CI/CD, kho mã nguồn, hệ thống quản lý bí mật, công cụ giám sát và một portal. Danh sách này mô tả những thành phần kỹ thuật mà tổ chức sở hữu. Nó chưa cho biết lập trình viên có thể làm gì với chúng, công việc nào được hỗ trợ, cần đáp ứng điều kiện nào hoặc kết quả có đáng tin cậy hay không.

Ngược lại, một danh mục khả năng (*capability catalog*) mô tả những việc người dùng có thể thực hiện thông qua nền tảng. Ví dụ:

- Tạo một dịch vụ web từ template đã được hỗ trợ.
- Yêu cầu môi trường staging có cấu hình phù hợp với nhóm.
- Tạo cơ sở dữ liệu và nhận thông tin kết nối qua kho bí mật.
- Kiểm tra cấu hình trước khi triển khai.
- Phát hành phiên bản và theo dõi trạng thái triển khai.
- Xem dashboard, log và hướng dẫn xử lý sự cố của dịch vụ.
- Thay đổi cấu hình production qua quy trình review và phê duyệt.

Mỗi khả năng có thể cần nhiều công cụ ở phía sau. Người dùng không cần phải tự tìm hiểu cách ghép các công cụ đó để hoàn thành công việc. Đội nền tảng chịu trách nhiệm kết hợp chúng thành một trải nghiệm có đầu vào, kết quả, quy tắc, hỗ trợ và cách đo lường rõ ràng.

## Phân biệt công cụ, thành phần và khả năng

Ba khái niệm này liên quan nhưng không thể thay thế cho nhau:

- **Công cụ** là sản phẩm hoặc công nghệ được dùng để thực hiện một phần công việc, chẳng hạn hệ thống CI/CD, Kubernetes, Git, công cụ quản lý bí mật hoặc hệ thống quan sát.
- **Thành phần nền tảng** là phần kỹ thuật được tích hợp và vận hành để cung cấp một hoặc nhiều năng lực, chẳng hạn API cấp môi trường, bộ điều khiển triển khai, template repository hoặc bộ thực thi chính sách.
- **Khả năng nền tảng** là kết quả mà người dùng có thể yêu cầu và nhận được, chẳng hạn tạo môi trường kiểm thử có thể truy cập, triển khai dịch vụ theo lộ trình chuẩn hoặc truy xuất thông tin vận hành của dịch vụ.

Ví dụ, Kubernetes là một công cụ hoặc hạ tầng chạy workload. API yêu cầu môi trường, bộ điều khiển tạo namespace, quota, secret và cấu hình mạng là các thành phần triển khai. Khả năng mà lập trình viên nhìn thấy có thể là “Tạo môi trường staging cho dịch vụ”. Khả năng này có giá trị vì người dùng nhận được một môi trường đáp ứng quy ước của tổ chức mà không cần tự ghép từng bước hạ tầng.

| Góc nhìn | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Công cụ | Kubernetes, Git, CI/CD, hệ thống quan sát | Tổ chức dùng công nghệ nào? |
| Thành phần | API provision, template, controller, policy engine | Những phần kỹ thuật nào phối hợp để cung cấp dịch vụ? |
| Khả năng | Tạo môi trường staging, triển khai dịch vụ, xem tình trạng vận hành | Người dùng có thể hoàn thành công việc gì? |

Một công cụ có thể hỗ trợ nhiều khả năng, và một khả năng thường cần nhiều công cụ. Do đó, không nên xây dựng danh mục khả năng bằng cách đổi tên từng công cụ thành một mục catalog. Cần mô tả kết quả và giá trị đối với người dùng trước, sau đó mới xác định thành phần kỹ thuật cần thiết.

## Khám phá nhu cầu trước khi thiết kế danh mục

### Xác định nhóm người dùng và bối cảnh

Người dùng của Platform có thể là lập trình viên ứng dụng, trưởng nhóm, kỹ sư độ tin cậy, người phụ trách bảo mật, quản trị viên nền tảng hoặc hệ thống tự động. Mỗi nhóm có mục tiêu và giới hạn khác nhau. Một khả năng chỉ hữu ích khi được đặt trong bối cảnh cụ thể của người cần sử dụng nó.

Ví dụ:

| Nhóm người dùng | Mục tiêu thường gặp | Trở ngại có thể quan sát |
|---|---|---|
| Lập trình viên mới | Tạo dịch vụ đầu tiên và đưa mã nguồn vào pipeline | Không biết template, quy ước đặt tên hoặc các bước cần thiết |
| Lập trình viên trong nhóm đã có dịch vụ | Tạo môi trường, triển khai và kiểm tra lỗi | Phải gửi nhiều yêu cầu cho các đội khác nhau |
| Trưởng nhóm | Theo dõi quyền sở hữu, tiến độ và mức sẵn sàng của dịch vụ | Thông tin nằm ở nhiều hệ thống và không đồng nhất |
| Kỹ sư vận hành | Chẩn đoán sự cố và khôi phục dịch vụ | Thiếu liên kết giữa dịch vụ, dashboard, log và lịch sử triển khai |
| Đội bảo mật hoặc quản trị | Bảo đảm các dịch vụ tuân thủ yêu cầu tổ chức | Quy tắc được kiểm tra muộn hoặc phụ thuộc thao tác thủ công |
| Pipeline hoặc workload tự động | Yêu cầu tài nguyên và thực hiện triển khai | API thiếu hợp đồng ổn định hoặc không có cơ chế theo dõi trạng thái |

Không nên chỉ dựa vào giả định của đội nền tảng. Hãy phỏng vấn người dùng, quan sát một công việc thực tế, xem các ticket hỗ trợ, phân tích thời gian chờ và ghi lại những bước phải làm thủ công. Dữ liệu định lượng cho biết vấn đề xảy ra thường xuyên đến đâu; trao đổi với người dùng giúp hiểu vì sao nó xảy ra và ảnh hưởng đến họ như thế nào.

### Mô tả công việc thay vì yêu cầu công cụ

Một yêu cầu như “chúng tôi cần Kubernetes” chưa phải mô tả nhu cầu đủ rõ. Hãy tìm công việc mà người dùng muốn hoàn thành. Có thể họ cần tạo môi trường thử nghiệm cô lập, triển khai một dịch vụ có thể mở rộng hoặc khôi phục một workload sau lỗi.

Mẫu mô tả công việc có thể dùng:

> Khi **[bối cảnh]**, tôi muốn **[hành động hoặc kết quả]**, để **[giá trị đạt được]**.

Ví dụ:

> Khi bắt đầu phát triển một dịch vụ mới, tôi muốn tạo repository cùng pipeline kiểm thử và triển khai cơ bản, để có thể đưa thay đổi đầu tiên vào môi trường staging mà không phải tự thiết lập từng hệ thống.

Mô tả này gợi ra một hành trình có thể thiết kế và đo lường. Nó cũng giúp đội nền tảng đánh giá nhiều phương án kỹ thuật mà không bị ràng buộc quá sớm vào một công cụ cụ thể.

### Vẽ hành trình hiện tại và tìm điểm nghẽn

Với mỗi công việc quan trọng, hãy ghi lại các bước từ lúc người dùng bắt đầu tới khi nhận được kết quả. Ghi rõ người hoặc hệ thống chịu trách nhiệm ở từng bước, đầu vào cần có, thời gian chờ, lần bàn giao và lỗi thường gặp.

Ví dụ, quy trình tạo môi trường có thể gồm:

1. Lập trình viên tìm hướng dẫn và điền yêu cầu.
2. Trưởng nhóm xác nhận mục đích và quyền sở hữu.
3. Đội hạ tầng kiểm tra quota và tạo tài nguyên.
4. Đội bảo mật xác nhận cấu hình mạng và quyền truy cập.
5. Đội phát triển nhận thông tin kết nối và tự cấu hình pipeline.
6. Lập trình viên kiểm tra môi trường và bắt đầu sử dụng.

Nếu phần lớn thời gian nằm ở việc chờ bàn giao, khả năng phù hợp có thể là “Yêu cầu môi trường theo mẫu đã phê duyệt”, kèm workflow kiểm tra quyền, quota và tự động cấp phát. Nếu thời gian chủ yếu mất ở bước tìm thông tin, cải thiện catalog và tài liệu có thể mang lại giá trị trước khi xây thêm API.

## Xây dựng mô hình danh mục khả năng

### Tổ chức theo hành trình và kết quả

Danh mục nên dùng ngôn ngữ gần với công việc của lập trình viên. Có thể nhóm các khả năng theo giai đoạn vòng đời dịch vụ:

| Nhóm khả năng | Kết quả người dùng cần | Ví dụ khả năng |
|---|---|---|
| Khám phá và bắt đầu | Hiểu lựa chọn và tạo điểm khởi đầu | Tìm template; xem yêu cầu; tạo repository |
| Phát triển và kiểm tra | Xây dựng, kiểm tra thay đổi một cách nhất quán | Chạy kiểm thử; kiểm tra chất lượng; tạo môi trường preview |
| Cấp tài nguyên | Có tài nguyên phù hợp với nhu cầu và chính sách | Tạo database; yêu cầu queue; cấp môi trường staging |
| Triển khai và phát hành | Đưa phiên bản tới môi trường đích | Triển khai dịch vụ; phát hành phiên bản; quay lui theo quy trình |
| Vận hành và quan sát | Hiểu tình trạng và xử lý vấn đề | Xem dashboard; truy xuất log; kiểm tra lịch sử triển khai |
| Quản trị và bảo vệ | Duy trì quyền sở hữu và tuân thủ | Đăng ký owner; kiểm tra policy; yêu cầu phê duyệt production |

Đây là cách nhóm để khám phá, không phải cấu trúc bắt buộc cho mọi tổ chức. Một khả năng có thể xuất hiện trong nhiều hành trình. Ví dụ, xem thông tin quyền sở hữu hữu ích khi tạo dịch vụ, khi bàn giao và khi xử lý sự cố. Hãy chọn cấu trúc giúp người dùng tìm đúng việc cần làm với ít suy nghĩ nhất.

### Định nghĩa ranh giới của một khả năng

Một mục trong catalog cần mô tả một kết quả có thể nhận biết và có thể kiểm tra. Nếu tên mục quá rộng như “Quản lý hạ tầng”, người dùng không biết mình có thể yêu cầu điều gì. Nếu quá nhỏ như “Tạo một namespace”, danh mục dễ biến thành danh sách thao tác nội bộ và buộc người dùng hiểu chi tiết triển khai.

Hãy mô tả khả năng theo các thành phần:

- **Người dùng và mục đích**: ai sử dụng và họ muốn hoàn thành việc gì?
- **Điều kiện bắt đầu**: cần quyền, dữ liệu hoặc trạng thái nào?
- **Đầu vào**: những thông tin nào người dùng phải cung cấp?
- **Kết quả**: tài nguyên, trạng thái hoặc thông tin nào được tạo ra?
- **Cam kết dịch vụ**: thời gian dự kiến, độ tin cậy, hỗ trợ và giới hạn là gì?
- **Chính sách**: quota, bảo mật, phê duyệt hoặc điều kiện tuân thủ nào được áp dụng?
- **Vòng đời**: cách cập nhật, gia hạn, thu hồi hoặc xóa tài nguyên ra sao?
- **Cách truy cập**: khả năng được cung cấp qua Portal, CLI, API hay Git?
- **Chủ sở hữu**: đội nào duy trì khả năng và tiếp nhận phản hồi?

Ví dụ, “Tạo môi trường staging cho dịch vụ” có thể yêu cầu service ID, nhóm sở hữu, vùng triển khai và mức tài nguyên. Kết quả là một môi trường được gắn với dịch vụ, có quota, cấu hình mạng, quyền truy cập, thông tin trạng thái và hướng dẫn sử dụng. Khả năng cũng phải nói rõ môi trường có thời hạn hay không và cách thu hồi khi không còn cần thiết.

### Mẫu thẻ khả năng

Mỗi mục catalog nên có cấu trúc thông tin đủ nhất quán để người dùng so sánh và đội nền tảng quản lý. Ví dụ minh họa:

```yaml
id: provision-staging-environment
name: Tạo môi trường staging
description: Tạo môi trường kiểm thử cho một dịch vụ theo cấu hình chuẩn.
audience:
  - application-developer
outcome: Môi trường staging sẵn sàng để triển khai và kiểm thử.
inputs:
  - service
  - region
  - resource-profile
access:
  - portal
  - cli
  - api
policy:
  - approved-region
  - resource-quota
  - service-owner-required
owner: platform-environments
lifecycle:
  expiry: configurable
  deprovision: self-service
support: platform-support
status: generally-available
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Tổ chức có thể bổ sung phiên bản, tài liệu, thời gian cung cấp, mức hỗ trợ, phụ thuộc, liên kết dashboard và thông tin chi phí. Quan trọng là dữ liệu catalog có chủ sở hữu và được cập nhật cùng khả năng thực tế.

## Từ danh mục tới sản phẩm có thể sử dụng

### Thiết kế hợp đồng khả năng

Sau khi xác định nhu cầu và kết quả, đội nền tảng thiết kế hợp đồng để người dùng yêu cầu khả năng đó. Hợp đồng cần rõ đầu vào, đầu ra, trạng thái, lỗi, quyền và cách tương thích giữa các phiên bản.

Ví dụ, khả năng tạo môi trường có thể được tiếp cận qua:

- Portal: chọn dịch vụ, vùng và profile tài nguyên trong biểu mẫu có hướng dẫn.
- CLI: gọi lệnh tạo môi trường và nhận mã operation để theo dõi.
- API: gửi yêu cầu có schema rõ ràng để hệ thống tự động tích hợp.
- Git: khai báo môi trường mong muốn trong repository khi cấu hình cần review và quản lý phiên bản.

Các cách tiếp cận có thể khác nhau về trải nghiệm, nhưng phải dùng chung mô hình tài nguyên, quyền và chính sách. Người dùng không nên nhận một loại môi trường khác nhau chỉ vì chọn CLI thay vì Portal.

### Kết hợp công cụ phía sau

Một khả năng có thể cần nhiều hệ thống. Ví dụ, tạo môi trường staging có thể cần:

1. API nhận yêu cầu và xác thực người gọi.
2. Policy engine kiểm tra quyền, vùng và quota.
3. Workflow engine điều phối các bước.
4. Hệ thống hạ tầng tạo namespace hoặc tài nguyên tương ứng.
5. Hệ thống quản lý bí mật tạo và phân phối thông tin truy cập.
6. CI/CD đăng ký môi trường làm đích triển khai.
7. Catalog cập nhật liên kết, owner và trạng thái.

Người dùng nhìn thấy một công việc thống nhất. Đội nền tảng chịu trách nhiệm cho các tích hợp, lỗi phụ thuộc, retry, timeout, ghi nhận trạng thái và hỗ trợ vận hành. Việc lựa chọn công cụ cần dựa trên yêu cầu của khả năng: quy mô, độ tin cậy, bảo mật, chi phí, kỹ năng đội ngũ và khả năng tích hợp.

### Phân biệt khả năng dùng chung và lựa chọn riêng của nhóm

Không phải mọi quyết định kỹ thuật đều cần được chuẩn hóa thành một khả năng của Platform. Nền tảng nên chuẩn hóa những phần có thể dùng lại và đem lại lợi ích chung, chẳng hạn cách tạo dịch vụ, cấp môi trường, áp dụng chính sách và quan sát vận hành.

Những quyết định thuộc đặc thù sản phẩm có thể để nhóm phát triển lựa chọn trong ranh giới được hỗ trợ. Ví dụ, Platform có thể hỗ trợ một số runtime và loại cơ sở dữ liệu đã được kiểm chứng, còn nhóm chọn phương án phù hợp với đặc điểm ứng dụng. Nếu danh mục khóa quá nhiều lựa chọn mà không giải thích lý do, người dùng có thể tìm cách đi vòng. Nếu cho phép mọi lựa chọn mà không có ranh giới, đội nền tảng phải duy trì quá nhiều biến thể.

Mục tiêu là cung cấp một tập hợp lựa chọn đủ linh hoạt để giải quyết nhu cầu thực tế và đủ nhỏ để có thể bảo đảm chất lượng.

## Ưu tiên khả năng theo giá trị

### Đánh giá nhu cầu và tác động

Danh sách nhu cầu thường dài hơn khả năng thực hiện của đội nền tảng. Hãy ưu tiên theo tác động tới người dùng và mục tiêu tổ chức, không theo mức độ hấp dẫn của công nghệ.

Các tiêu chí có thể dùng gồm:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Tần suất | Bao nhiêu nhóm hoặc dịch vụ gặp vấn đề này? Công việc xảy ra thường xuyên đến đâu? |
| Mức độ đau | Người dùng đang mất bao nhiêu thời gian, phải chờ bao lâu hoặc gặp rủi ro gì? |
| Giá trị kinh doanh | Khả năng giúp rút ngắn thời gian đưa sản phẩm ra thị trường, tăng độ tin cậy hay giảm chi phí nào? |
| Tính dùng lại | Một giải pháp có thể phục vụ nhiều nhóm và hành trình không? |
| Rủi ro và tuân thủ | Khả năng có thể giảm sai sót hoặc đưa kiểm soát vào sớm hơn không? |
| Chi phí triển khai | Cần tích hợp, vận hành, hỗ trợ và duy trì bao nhiêu công sức? |
| Mức sẵn sàng | Có dữ liệu, chủ sở hữu, công cụ và quy trình đủ ổn định để cung cấp không? |

Có thể chấm điểm để so sánh tương đối, nhưng điểm số không thay thế thảo luận về bối cảnh. Một khả năng có điểm trung bình nhưng giải quyết một rủi ro nghiêm trọng có thể cần được ưu tiên. Ghi lại giả định và dữ liệu còn thiếu để có thể điều chỉnh quyết định sau khi thử nghiệm.

### Tìm điểm bắt đầu nhỏ nhưng có giá trị

Một khả năng đầu tiên tốt thường có các đặc điểm:

- Nhu cầu đã được nhiều người dùng xác nhận.
- Kết quả có thể mô tả và kiểm tra rõ ràng.
- Có thể tái sử dụng cho nhiều dịch vụ hoặc nhóm.
- Phạm vi tích hợp và chính sách đủ nhỏ để triển khai, nhưng vẫn giải quyết trọn một công việc.
- Có dữ liệu để đo thời gian, tỷ lệ hoàn tất và mức hỗ trợ cần thiết.

Ví dụ, thay vì xây một “portal quản lý mọi thứ”, tổ chức có thể chọn hành trình tạo dịch vụ web mới. Hành trình này có thể tạo repository từ template, cấu hình pipeline cơ bản, đăng ký owner và cung cấp môi trường staging. Sau khi có người dùng thật và dữ liệu vận hành, đội nền tảng có thể cải thiện hoặc mở rộng sang các khả năng khác.

### Quản lý danh mục như một roadmap

Danh mục khả năng là một sản phẩm sống. Mỗi khả năng có trạng thái vòng đời, chẳng hạn:

- **Đề xuất**: đã ghi nhận nhu cầu nhưng chưa xác nhận phạm vi.
- **Đang khám phá**: phỏng vấn người dùng, kiểm chứng giả định và xác định giải pháp.
- **Thử nghiệm**: cung cấp cho một nhóm nhỏ để kiểm tra giá trị và vận hành.
- **Sẵn sàng sử dụng**: có tài liệu, chủ sở hữu, chính sách, hỗ trợ và mức chất lượng được công bố.
- **Đang cải tiến**: phân tích dữ liệu và phản hồi để điều chỉnh.
- **Ngừng cung cấp**: có thông báo, phương án chuyển đổi và kế hoạch kết thúc vòng đời.

Roadmap nên mô tả kết quả người dùng sẽ nhận được và vấn đề được giải quyết. Ví dụ “Giảm thời gian tạo môi trường kiểm thử cho nhóm dịch vụ web” có ý nghĩa sản phẩm rõ hơn “Triển khai thêm một controller”. Công nghệ có thể xuất hiện trong kế hoạch kỹ thuật, nhưng mục tiêu và tiêu chí hoàn thành cần gắn với kết quả của người dùng.

## Ví dụ xuyên suốt: danh mục khả năng cho một nhóm dịch vụ web

Giả sử nhiều nhóm phát triển đang tạo các dịch vụ web mới. Mỗi nhóm phải tự tạo repository, viết pipeline, xin môi trường, cấu hình bí mật và tìm dashboard. Các bước này lặp lại, thời gian chờ dài và chất lượng không đồng đều.

### Bước 1: Ghi nhận nhu cầu

Đội nền tảng phỏng vấn một số nhóm, quan sát quy trình khởi tạo dịch vụ và xem các ticket hỗ trợ. Họ phát hiện những vấn đề lặp lại: nhóm không biết template nào được hỗ trợ, cấu hình pipeline khác nhau, môi trường staging cần nhiều lần bàn giao và thông tin owner không được đăng ký đầy đủ.

Từ đó, đội mô tả kết quả cần đạt: một lập trình viên có thể tạo dịch vụ web mới, nhận repository có cấu trúc chuẩn, có pipeline kiểm thử, đăng ký quyền sở hữu và yêu cầu môi trường staging theo chính sách.

### Bước 2: Tách kết quả thành các khả năng

Thay vì tạo một mục chung tên “Platform tools”, danh mục được tổ chức thành các khả năng người dùng có thể hiểu:

| Khả năng | Kết quả | Điều kiện hoặc kiểm soát |
|---|---|---|
| Tạo dịch vụ từ template | Repository và cấu trúc khởi đầu được tạo | Tên duy nhất, owner hợp lệ, template còn được hỗ trợ |
| Đăng ký quyền sở hữu | Dịch vụ có nhóm và người liên hệ rõ ràng | Nhóm tồn tại và có quyền quản lý |
| Kiểm tra cấu hình | Phản hồi về lỗi schema và policy trước khi triển khai | Dùng phiên bản quy tắc hiện hành |
| Tạo môi trường staging | Môi trường sẵn sàng cho kiểm thử | Quota, vùng và cấu hình mạng hợp lệ |
| Triển khai dịch vụ | Phiên bản được đưa tới môi trường đích | Pipeline đạt điều kiện và quyền triển khai phù hợp |
| Theo dõi dịch vụ | Dashboard, log và trạng thái triển khai có thể truy cập | Dịch vụ đã đăng ký và có dữ liệu quan sát |

### Bước 3: Ánh xạ công cụ và thành phần

Đội nền tảng chọn hoặc tái sử dụng công cụ phù hợp cho từng phần. Kho mã nguồn hỗ trợ tạo repository; hệ thống CI/CD chạy kiểm thử; API và workflow điều phối yêu cầu; Kubernetes hoặc hạ tầng tương đương cung cấp môi trường; hệ thống bí mật quản lý thông tin truy cập; hệ thống quan sát cung cấp dashboard và log.

Việc chọn công cụ diễn ra sau khi đã hiểu kết quả cần cung cấp. Nếu công cụ hiện tại đáp ứng yêu cầu về độ tin cậy, bảo mật và chi phí, có thể tiếp tục sử dụng. Nếu có khoảng trống, đội nền tảng đánh giá thành phần cần bổ sung dựa trên hợp đồng của khả năng.

### Bước 4: Cung cấp và thử nghiệm

Đội nền tảng phát hành khả năng tạo dịch vụ cho một nhóm thử nghiệm. Họ hướng dẫn người dùng thực hiện hành trình, quan sát nơi người dùng gặp khó khăn và theo dõi lỗi workflow. Nếu người dùng thường nhập sai owner, biểu mẫu và tài liệu cần được cải thiện. Nếu repository được tạo thành công nhưng môi trường thường chậm, cần điều tra bước cấp phát và phụ thuộc hạ tầng.

Sau khi hành trình ổn định, khả năng được mở rộng cho các nhóm khác với tài liệu, mức hỗ trợ, giới hạn và trạng thái sẵn sàng được công bố.

### Bước 5: Đo kết quả và mở rộng danh mục

Đội nền tảng đo thời gian từ yêu cầu tới repository sẵn sàng, thời gian cấp môi trường, tỷ lệ workflow hoàn tất, số lần cần can thiệp thủ công và phản hồi của lập trình viên. Kết quả cho biết bước nào cần cải tiến tiếp theo.

Sơ đồ sau tóm tắt cách đi từ nhu cầu tới danh mục khả năng:

```mermaid
flowchart TD
    A[Nhu cầu và công việc của lập trình viên] --> B[Quan sát hành trình hiện tại]
    B --> C[Xác định trở ngại và kết quả mong muốn]
    C --> D[Định nghĩa khả năng và hợp đồng]
    D --> E[Ánh xạ thành phần và công cụ]
    E --> F[Thử nghiệm với nhóm người dùng]
    F --> G[Đo lường và thu thập phản hồi]
    G --> H{Đạt tiêu chí?}
    H -->|Có| I[Công bố và mở rộng]
    H -->|Chưa| J[Điều chỉnh khả năng hoặc hành trình]
    J --> D
    I --> K[Cải tiến danh mục và roadmap]
```

## Đo lường giá trị của danh mục khả năng

Đếm số công cụ tích hợp, số template hoặc số endpoint API không cho biết Platform có giải quyết đúng nhu cầu hay không. Cần đo cả kết quả của từng khả năng và trải nghiệm xuyên suốt hành trình.

| Nhóm chỉ số | Ví dụ | Ý nghĩa |
|---|---|---|
| Mức sử dụng | Số nhóm sử dụng khả năng, số lần yêu cầu hợp lệ | Cho biết khả năng có được người dùng tiếp nhận không |
| Hiệu quả | Thời gian hoàn tất, thời gian chờ, số bước thủ công | Cho biết công việc có nhanh và đơn giản hơn không |
| Độ tin cậy | Tỷ lệ thành công, lỗi, retry, thời gian gián đoạn | Cho biết khả năng có hoạt động ổn định không |
| Tự phục vụ | Tỷ lệ hoàn tất không cần hỗ trợ, số ticket liên quan | Cho biết người dùng có thể tự hoàn thành không |
| Bảo vệ | Tỷ lệ kiểm tra policy đạt, số vi phạm và ngoại lệ | Cho biết khả năng hỗ trợ tuân thủ ra sao |
| Giá trị vận hành | Chi phí mỗi lần cấp phát, công sức bảo trì và hỗ trợ | Cho biết khả năng có bền vững với đội nền tảng không |
| Trải nghiệm | Mức hài lòng, phản hồi và tỷ lệ bỏ dở | Cho biết người dùng có hiểu và muốn tiếp tục sử dụng không |

Nên xác định chỉ số trước khi thử nghiệm để có đường cơ sở so sánh. Ví dụ, nếu mục tiêu là giảm thời gian tạo môi trường, cần đo thời gian hiện tại từ lúc gửi yêu cầu tới lúc môi trường có thể sử dụng, sau đó đo lại với quy trình tự phục vụ. Đồng thời theo dõi tỷ lệ lỗi và mức hỗ trợ để tránh cải thiện tốc độ bằng cách chuyển thêm gánh nặng sang người dùng hoặc đội vận hành.

Không phải mọi khả năng đều cần cùng một bộ chỉ số. Khả năng tạo repository có thể được đánh giá qua thời gian khởi tạo và tỷ lệ thành công; khả năng xem thông tin sở hữu có thể được đánh giá qua độ đầy đủ và độ mới của dữ liệu; khả năng triển khai production cần chú ý tới độ tin cậy, kiểm soát thay đổi và kết quả phát hành.

## Những sai lầm khi xây dựng danh mục

- **Bắt đầu từ danh sách công cụ**: danh mục trở thành nơi liệt kê công nghệ mà không giải thích người dùng làm được gì. Hãy bắt đầu từ công việc và kết quả mong muốn.
- **Đặt tên khả năng theo chi tiết triển khai**: người dùng phải hiểu namespace, controller hoặc tên sản phẩm nội bộ mới biết cách sử dụng. Hãy dùng ngôn ngữ của công việc và chỉ đưa chi tiết kỹ thuật vào phần mô tả cần thiết.
- **Gộp nhiều kết quả khác nhau vào một khả năng quá lớn**: khó biết phần nào được hỗ trợ, khó đo và khó cải tiến. Hãy chia theo kết quả có thể kiểm tra, nhưng vẫn giữ trọn hành trình người dùng.
- **Chia nhỏ thành danh sách thao tác hạ tầng**: người dùng phải tự phối hợp nhiều bước. Hãy gom các thao tác thành khả năng hướng tới kết quả có ý nghĩa.
- **Công bố khả năng khi chưa có chủ sở hữu**: lỗi, thay đổi phiên bản và câu hỏi hỗ trợ không có nơi tiếp nhận. Mỗi khả năng cần đội phụ trách và cách liên hệ rõ ràng.
- **Không mô tả giới hạn và vòng đời**: người dùng không biết quota, thời hạn, điều kiện thu hồi hoặc cách xử lý khi cần thay đổi. Hãy công bố các điều kiện này ngay trong catalog.
- **Tối ưu cho đội nền tảng thay vì người dùng**: kiến trúc có thể gọn với đội xây dựng nhưng buộc lập trình viên hiểu nhiều khái niệm nội bộ. Hãy kiểm chứng bằng hành trình thật.
- **Không cập nhật catalog**: thông tin cũ khiến người dùng chọn template hoặc quy trình đã ngừng hỗ trợ. Hãy gắn dữ liệu catalog với chủ sở hữu và vòng đời phát hành.
- **Đo số lượt gọi thay cho giá trị**: một khả năng có thể được gọi nhiều lần do lỗi hoặc thử lại. Hãy kết hợp mức sử dụng với tỷ lệ hoàn tất, thời gian và chất lượng kết quả.

## Quy trình thực hành để tạo một mục catalog

Khi đề xuất một khả năng mới, hãy thực hiện theo trình tự sau:

1. **Thu thập bằng chứng**: phỏng vấn người dùng, quan sát công việc, xem ticket và đo thời gian chờ.
2. **Viết vấn đề**: mô tả nhóm người dùng, bối cảnh, trở ngại và tác động hiện tại.
3. **Định nghĩa kết quả**: nêu điều kiện để người dùng biết công việc đã hoàn tất và kết quả có thể sử dụng.
4. **Thiết kế hợp đồng**: xác định đầu vào, đầu ra, trạng thái, lỗi, quyền, chính sách và vòng đời.
5. **Ánh xạ giải pháp**: chọn hoặc tích hợp công cụ, thành phần và workflow cần thiết.
6. **Thử nghiệm**: cung cấp cho một nhóm phù hợp, quan sát hành trình và ghi nhận phản hồi.
7. **Công bố**: bổ sung tài liệu, chủ sở hữu, giới hạn, mức hỗ trợ và trạng thái sẵn sàng vào catalog.
8. **Đo và cải tiến**: so sánh với đường cơ sở, xử lý điểm nghẽn và cập nhật roadmap.

Một danh mục khả năng tốt giúp lập trình viên nhận ra nền tảng có thể giúp họ hoàn thành việc gì và cách bắt đầu. Nó cũng giúp đội Platform quyết định nên đầu tư vào năng lực nào, cần tích hợp công cụ gì và đo giá trị ra sao. Khi nhu cầu dẫn dắt thiết kế, công cụ trở thành phương tiện để cung cấp sản phẩm nội bộ; khi công cụ dẫn dắt, tổ chức có nguy cơ sở hữu nhiều thành phần kỹ thuật nhưng vẫn để lập trình viên tự ghép chúng thành quy trình của mình.
