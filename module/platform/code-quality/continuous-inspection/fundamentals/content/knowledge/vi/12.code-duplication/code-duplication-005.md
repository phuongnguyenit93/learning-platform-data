# Ảnh hưởng của mã sinh, cấu hình lặp và dữ liệu kiểm thử

Chỉ số duplication thường được dùng để tìm những đoạn mã lặp lại, nhưng không phải mọi nội dung giống nhau đều có cùng nguyên nhân hoặc cách xử lý. Một repository có thể chứa mã được sinh tự động từ schema, cấu hình lặp giữa nhiều môi trường và dữ liệu kiểm thử giống nhau trong nhiều test. Công cụ phân tích có thể đếm một phần các trường hợp này như duplication, bỏ qua chúng theo cấu hình hoặc không đo chúng vì không thuộc ngôn ngữ nguồn được hỗ trợ.

Nếu nhóm chỉ nhìn tỷ lệ duplication tổng thể, mã sinh có thể làm con số tăng mạnh dù nhóm không viết trực tiếp các bản sao; cấu hình lặp có thể tạo ra rủi ro vận hành mà scanner mã nguồn không phát hiện; còn dữ liệu test lặp lại có thể là cách cố ý để mỗi test độc lập. Cần phân biệt ba loại này trước khi quyết định loại trừ, tạo thành phần dùng chung hay refactor.

## Mã trùng lặp không chỉ có một dạng

Duplication có thể xuất hiện ở nhiều cấp:

- **Trùng lặp văn bản hoặc cấu trúc:** nhiều đoạn mã có nội dung gần như giống nhau, chỉ khác định dạng hoặc tên biến.
- **Trùng lặp có thay đổi nhỏ:** các đoạn có cùng cấu trúc nhưng khác hằng số, biểu thức hoặc một vài câu lệnh.
- **Trùng lặp logic/nghiệp vụ:** nhiều nơi thực hiện cùng một quy tắc theo cách khác nhau. Công cụ clone detection có thể không nhận ra nếu cách viết khác biệt đáng kể.
- **Trùng lặp ngoài mã nguồn:** cấu hình, pipeline, manifest, dữ liệu test hoặc tài liệu lặp lại. Chúng có thể tạo chi phí bảo trì dù không được tính vào metric duplication của scanner.

Một số công cụ phân loại clone theo mức tương đồng. Clone chính xác có thể giống hệt nhau; clone cấu trúc có thể khác tên biến hoặc định dạng; clone gần giống có thể có thêm/bớt câu lệnh. Tên loại và thuật toán cụ thể tùy công cụ. Vì vậy, báo cáo duplication chỉ phản ánh những mẫu mà scanner hỗ trợ và được cấu hình để tìm.

**Mã giống nhau không mặc nhiên cần hợp nhất.** Hai đoạn có thể trùng cú pháp nhưng thuộc hai miền nghiệp vụ độc lập, có lý do thay đổi khác nhau hoặc cần triển khai riêng. Ngược lại, hai đoạn có cú pháp khác nhau vẫn có thể lặp lại cùng một quy tắc nghiệp vụ và cần một nguồn định nghĩa thống nhất.

## Mã sinh tự động ảnh hưởng đến duplication như thế nào?

Mã sinh tự động (generated code) được tạo từ schema, interface definition, model, compiler, ORM, serializer hoặc công cụ sinh client/server. Ví dụ thường gặp là lớp model được sinh từ OpenAPI, mã binding từ Protocol Buffers, file parser được sinh từ grammar hoặc mã truy cập database được sinh từ schema.

Mã sinh có một số đặc điểm:

- Nhiều file có cấu trúc giống nhau vì cùng một generator áp dụng template.
- Một file có thể chứa nhiều dòng boilerplate giống file khác.
- Mỗi lần chạy generator có thể viết lại hàng loạt file dù định nghĩa nguồn chỉ thay đổi ít.
- Sửa trực tiếp file sinh thường bị mất ở lần generate tiếp theo.
- Lỗi hoặc lỗ hổng trong template/generator có thể được nhân rộng sang mọi file được tạo ra.

Nếu scanner phân tích toàn bộ generated source, số dòng trùng lặp có thể tăng cao và chi phối metric của repository. Điều này không nhất thiết phản ánh việc nhóm sao chép mã thủ công. Tuy nhiên, không nên mặc định mọi mã sinh đều an toàn hoặc không cần kiểm tra: mã được sinh vẫn được biên dịch và thực thi, nên lỗi trong generator, template hoặc schema có thể ảnh hưởng trực tiếp đến sản phẩm.

### Xác định nguồn sự thật của mã sinh

Khi phát hiện duplication trong generated source, trước hết hãy tìm nguồn tạo ra nó:

1. Xác định công cụ và phiên bản generator.
2. Tìm schema, interface definition, template hoặc cấu hình đầu vào.
3. Xác định lệnh generate và cách kết quả được đưa vào build.
4. Kiểm tra file có được sinh lại trong CI hay chỉ được commit sẵn.
5. Xác minh quy trình có kiểm tra thay đổi bất ngờ sau khi chạy generator không.

Nếu cùng một lỗi được tạo trong hàng trăm file, sửa từng file đầu ra không giải quyết được nguyên nhân. Cần sửa template, schema hoặc generator rồi sinh lại mã. Với mã bên thứ ba hoặc mã được sinh bởi công cụ không thể chỉnh sửa, nhóm cần đánh giá phiên bản nguồn, bản vá và chính sách cập nhật.

### Có nên loại trừ generated code khỏi phân tích?

Có thể loại trừ một số thư mục generated khỏi metric duplication hoặc một số rule maintainability khi có lý do rõ ràng. Nhưng quyết định này cần dựa trên mục đích đo:

| Mục tiêu | Cách xử lý thường phù hợp |
|---|---|
| Đo mức sao chép do nhóm phát triển tạo ra | Có thể loại generated source khỏi metric duplication để tránh boilerplate chi phối kết quả. |
| Phát hiện lỗ hổng hoặc lỗi trong mã sẽ được thực thi | Vẫn cần có cách kiểm tra generated code, dependency và generator phù hợp; không mặc nhiên bỏ qua mọi phân tích. |
| Kiểm soát chất lượng generator | Phân tích template, schema, phiên bản generator và kết quả sinh trong một quy trình riêng. |
| Xác nhận đầu ra được tái tạo ổn định | Generate trong CI và kiểm tra diff để phát hiện file đầu ra lệch với nguồn định nghĩa. |

Phạm vi loại trừ phải cụ thể theo đường dẫn hoặc loại file. Không nên loại trừ cả thư mục mã sản phẩm chỉ vì trong đó có một phần generated source. Ghi lại lý do, owner và tác động đến metric để người xem dashboard hiểu mẫu số đã thay đổi.

Ví dụ cấu hình minh họa:

```properties
# Pseudocode: tên thuộc tính phụ thuộc scanner đang sử dụng.
analysis.exclusions=src/generated/**,build/generated/**
```

Đây không phải cú pháp dùng chung cho mọi scanner. Hãy dùng đúng thuộc tính loại trừ của công cụ, sau đó kiểm tra log và danh sách file thực sự được phân tích. Nếu loại trừ ảnh hưởng đến rule bảo mật hoặc lỗi, cần có cơ chế kiểm tra tương ứng cho phần mã đó.

## Cấu hình lặp tạo ra rủi ro khác với mã nguồn lặp

Cấu hình có thể được lặp giữa nhiều file, module hoặc môi trường. Ví dụ:

- Nhiều service khai báo cùng timeout, retry policy hoặc giới hạn kết nối.
- Các pipeline có cùng bước build, test, scan nhưng sao chép toàn bộ YAML.
- Nhiều manifest Kubernetes lặp health check, resource limit hoặc security context.
- Cùng một endpoint, feature flag hoặc tên queue được khai báo ở nhiều nơi.
- Các file cấu hình development, staging và production lặp cấu trúc nhưng khác giá trị môi trường.

Những đoạn cấu hình giống nhau có thể trở thành nguồn sai lệch. Khi chính sách timeout thay đổi, một service có thể được cập nhật còn service khác giữ giá trị cũ. Một pipeline có thể bỏ sót bước kiểm tra bảo mật vì bản sao của nó chưa được cập nhật.

Tuy nhiên, cấu hình lặp không phải lúc nào cũng là lỗi. Hai môi trường có thể cần timeout khác nhau; hai service có thể có yêu cầu retry khác nhau; một manifest có thể cần ngoại lệ bảo mật được phê duyệt. Mục tiêu là loại bỏ việc lặp lại cùng một quyết định mà không có chủ đích, đồng thời giữ các khác biệt có ý nghĩa và dễ nhìn thấy.

### Khi nào nên dùng cấu hình dùng chung?

Hãy cân nhắc template, module, base configuration, pipeline reusable hoặc cấu trúc kế thừa khi:

- Nhiều nơi phải tuân thủ cùng một chính sách.
- Giá trị và cách diễn giải phải luôn nhất quán.
- Thay đổi ở một nơi cần được áp dụng đồng bộ.
- Có thể định nghĩa giao diện tham số rõ ràng cho phần khác biệt.
- Người vận hành vẫn có thể truy ra cấu hình hiệu lực của từng môi trường.

Ví dụ, nhiều pipeline có thể gọi một workflow dùng chung để chạy test và scan. Các pipeline vẫn truyền tham số như phiên bản runtime hoặc thư mục dự án, trong khi logic bảo mật và thứ tự bước kiểm tra được quản lý tập trung.

```yaml
# Pseudocode minh họa cấu hình pipeline dùng chung.
jobs:
  quality-check:
    uses: shared-workflows/code-quality.yml
    with:
      source-path: src/
      run-integration-tests: true
```

Ví dụ trên chỉ mô tả ý tưởng. Cú pháp tái sử dụng workflow khác nhau giữa các nền tảng CI. Cần kiểm tra quyền truy cập, phiên bản workflow và cách thay đổi ở nguồn dùng chung ảnh hưởng tới các repository gọi nó.

### Tránh trừu tượng hóa quá mức

Nếu hai cấu hình chỉ giống nhau về hình thức nhưng có ý nghĩa vận hành khác nhau, ép chúng dùng chung có thể tạo nhiều tham số và điều kiện rẽ nhánh khó hiểu. Khi đó, một bản sao có chủ đích đôi khi dễ bảo trì hơn một abstraction phức tạp.

Trước khi hợp nhất cấu hình, hãy hỏi:

- Các giá trị có cùng ý nghĩa và cùng vòng đời thay đổi không?
- Nếu chính sách thay đổi, các thành phần có cần cập nhật cùng lúc không?
- Có ngoại lệ môi trường hoặc yêu cầu riêng nào phải giữ lại không?
- Cấu hình dùng chung có khiến một thay đổi nhỏ ảnh hưởng quá nhiều service không?
- Người vận hành có thể xác định giá trị cuối cùng sau khi kế thừa và ghi đè không?

Nên tập trung hóa những chính sách thực sự chung, còn các khác biệt theo môi trường cần được khai báo tường minh. Một template tốt làm rõ điểm chung và điểm được phép tùy chỉnh; nó không che giấu hành vi thực tế.

## Dữ liệu kiểm thử lặp lại có ý nghĩa gì?

Test thường cần dữ liệu đầu vào giống nhau để tái hiện một tình huống. Nhiều test có thể cùng dùng một email giả, một mã sản phẩm hoặc một trạng thái đơn hàng. Việc lặp lại này không nhất thiết là duplication có hại; nó có thể giúp mỗi test tự mô tả điều kiện và chạy độc lập.

Ví dụ, nhiều test có thể tạo đơn hàng ở trạng thái `PENDING` vì đó là tiền điều kiện của từng kịch bản. Nếu gom mọi dữ liệu vào một fixture toàn cục khó hiểu, test có thể phụ thuộc lẫn nhau và khó xác định hành vi nào đang được kiểm tra.

Điều cần tránh là lặp lại dữ liệu hoặc thiết lập phức tạp đến mức thay đổi một quy tắc test phải sửa ở nhiều nơi, hoặc các bản sao dần không còn nhất quán.

### Fixture, factory, builder và dữ liệu tham số

Có một số cách tổ chức dữ liệu test:

| Cách tổ chức | Phù hợp khi | Rủi ro cần tránh |
|---|---|---|
| Dữ liệu inline trong test | Tình huống ngắn, dữ liệu giúp hiểu ngay kịch bản. | Lặp quá nhiều cấu trúc dài khiến test khó đọc và khó cập nhật. |
| Fixture dùng chung | Nhiều test cần cùng một trạng thái nền ổn định. | Fixture ẩn quá nhiều mặc định hoặc tạo trạng thái dùng chung có thể bị thay đổi. |
| Factory | Cần tạo nhiều đối tượng hợp lệ với giá trị mặc định và tùy chọn rõ. | Factory có quá nhiều tham số hoặc hành vi ngầm làm test khó hiểu. |
| Builder | Đối tượng có nhiều trường và test cần khai báo rõ những thuộc tính quan trọng. | Builder che giấu giá trị mặc định ảnh hưởng kết quả. |
| Parameterized test | Cùng một hành vi cần kiểm tra với nhiều bộ dữ liệu. | Bộ dữ liệu thiếu tên hoặc mô tả khiến không biết trường hợp nào đang được kiểm tra. |

Ví dụ dữ liệu lặp có thể được gom vào factory:

```java
// Pseudocode minh họa.
Order pendingOrder() {
    return Order.builder()
        .status(PENDING)
        .total(250_000)
        .customerId("customer-123")
        .build();
}

@Test
void rejectsCancellationAfterShipment() {
    Order order = pendingOrder().withStatus(SHIPPED);

    assertThrows(InvalidOrderState.class,
        () -> service.cancel(order));
}
```

Đoạn mã minh họa cách gom phần khởi tạo chung; API `withStatus` và builder cần được điều chỉnh theo mô hình thực tế. Test vẫn nên thể hiện rõ trạng thái quan trọng đối với hành vi đang kiểm tra.

### Giữ test độc lập và dễ hiểu

Không nên gom dữ liệu chỉ vì chúng có cùng giá trị. Hai test có thể dùng cùng mã khách hàng giả nhưng kiểm tra hai hợp đồng khác nhau. Nếu dùng một fixture chung có quá nhiều dữ liệu và mặc định, người đọc phải lần theo nhiều file để hiểu điều kiện test.

Một số nguyên tắc hữu ích:

- Dữ liệu quan trọng đối với kịch bản nên xuất hiện rõ trong test hoặc tên fixture.
- Dùng factory/builder cho phần khởi tạo dài và thực sự lặp lại.
- Tránh mutable global fixture khiến thứ tự test ảnh hưởng kết quả.
- Mỗi test nên tự thiết lập trạng thái cần thiết và không phụ thuộc test chạy trước.
- Với dữ liệu tham số, đặt tên cho từng trường hợp hoặc dùng bảng dữ liệu có mô tả.
- Không dùng dữ liệu thật nhạy cảm; dữ liệu test nên giả lập hoặc được khử nhận dạng theo chính sách.

## Vì sao duplication của scanner có thể không phản ánh toàn bộ vấn đề?

Một công cụ clone detection thường phân tích các file ngôn ngữ được hỗ trợ và tìm những khối mã có cấu trúc tương đồng. Cấu hình YAML, JSON, dữ liệu CSV hoặc file snapshot test có thể không được tính vào metric code duplication. Vì vậy, dashboard duplication thấp không chứng minh repository không có cấu hình lặp hoặc dữ liệu test khó bảo trì.

Ngược lại, nếu scanner đưa generated source vào phạm vi, tỷ lệ duplication có thể tăng mạnh do template sinh ra các cấu trúc giống nhau. Điều đó không nhất thiết có nghĩa nhóm viết mã trùng lặp, nhưng vẫn có thể làm metric không còn phù hợp để đánh giá chất lượng mã do con người duy trì.

Để có bức tranh đầy đủ, hãy phân biệt:

1. **Metric của công cụ:** những clone mà scanner phát hiện trong phạm vi file và ngôn ngữ được cấu hình.
2. **Đánh giá cấu hình:** những giá trị hoặc đoạn cấu hình lặp cần đồng bộ theo chính sách.
3. **Đánh giá test data:** các fixture, factory, builder và bộ dữ liệu có dễ hiểu, độc lập và nhất quán không.
4. **Đánh giá logic nghiệp vụ:** cùng một quy tắc có được triển khai lặp ở nhiều nơi dù cú pháp khác nhau không.

Không cộng các loại này thành một tỷ lệ duplication duy nhất nếu không có công thức và đơn vị đo thống nhất. Có thể theo dõi chúng bằng các chỉ số hoặc checklist riêng.

## Chọn cách xử lý theo nguyên nhân

Khi phát hiện đoạn lặp, đừng refactor ngay chỉ dựa vào số dòng trùng. Hãy xác định nguyên nhân và nguồn cần thay đổi:

| Loại lặp | Câu hỏi chẩn đoán | Hướng xử lý thường phù hợp |
|---|---|---|
| Generated source | File được sinh từ schema/template nào? Có thể sửa nguồn tạo không? | Sửa generator/schema/template; cân nhắc loại trừ khỏi metric phù hợp nhưng vẫn kiểm tra rủi ro của đầu ra. |
| Cấu hình lặp | Các nơi có cùng chính sách và vòng đời thay đổi không? | Dùng template/module chung khi ý nghĩa thực sự giống nhau; giữ ngoại lệ tường minh. |
| Test data lặp | Dữ liệu có dài, phức tạp và cần cập nhật đồng bộ không? | Dùng fixture/factory/builder hoặc parameterized test, nhưng giữ rõ dữ liệu quan trọng của từng kịch bản. |
| Logic nghiệp vụ lặp | Các đoạn có cùng quy tắc và cần thay đổi cùng nhau không? | Tách hàm, module hoặc policy dùng chung nếu ranh giới trách nhiệm phù hợp. |
| Boilerplate có chủ đích | Cấu trúc lặp có làm mã rõ ràng và độc lập hơn không? | Có thể giữ lại; ghi nhận lý do nếu ảnh hưởng metric hoặc chính sách. |

Một abstraction dùng chung chỉ có lợi khi các nơi thực sự chia sẻ cùng một khái niệm và có lý do thay đổi tương tự. Nếu hai đoạn chỉ giống nhau hôm nay nhưng sẽ phát triển theo yêu cầu khác nhau, hợp nhất có thể tạo coupling và khiến thay đổi tương lai khó hơn.

## Quy trình rà soát duplication trong dự án

Nhóm có thể dùng quy trình sau khi xem báo cáo duplication:

1. **Xác nhận phạm vi đo:** scanner đã phân tích ngôn ngữ và thư mục nào? Generated source, vendor, test code và cấu hình có nằm trong phạm vi không?
2. **Chọn finding đại diện:** xem vị trí, số dòng, số lần xuất hiện và các file liên quan; không chỉ dựa vào tỷ lệ tổng.
3. **Phân loại nguyên nhân:** generated code, cấu hình, test data, logic nghiệp vụ hay boilerplate có chủ đích.
4. **Xác định nguồn sự thật:** tìm schema/template, module cấu hình, factory dữ liệu hoặc quy tắc nghiệp vụ gốc.
5. **Đánh giá tính đồng nhất:** các bản sao có cùng ý nghĩa, cùng vòng đời thay đổi và cùng owner không?
6. **Chọn hành động nhỏ nhất có ích:** sửa nguồn sinh, tạo cấu hình chung, gom fixture hoặc refactor logic khi phù hợp.
7. **Bổ sung xác minh:** chạy generator, test, kiểm tra cấu hình hoặc test hồi quy để bảo đảm hành vi không đổi ngoài dự kiến.
8. **Đo lại cùng phạm vi:** chạy scanner trên cùng commit và cùng chính sách include/exclude; giải thích mọi thay đổi metric do cấu hình.
9. **Ghi nhận ngoại lệ:** nếu giữ duplication có chủ đích hoặc loại trừ generated code, lưu lý do và owner.

Đừng dùng số lượng dòng giảm làm bằng chứng duy nhất rằng chất lượng tốt hơn. Một refactor có thể giảm clone nhưng làm API phức tạp, tăng coupling hoặc che giấu logic. Cần xem khả năng hiểu, trách nhiệm module, test và chi phí thay đổi sau refactor.

## Ví dụ tổng hợp: service có mã sinh, cấu hình và test data lặp

Giả sử repository gồm ba service. Mỗi service có một thư mục client được sinh từ cùng OpenAPI schema, một file pipeline gần giống nhau và nhiều test tạo dữ liệu khách hàng theo cùng cấu trúc.

Scanner báo duplication cao trong các client được sinh. Review cho thấy mỗi lần cập nhật schema, generator tạo ra các class có cấu trúc gần như giống nhau. Nhóm quyết định loại thư mục generated khỏi metric maintainability/duplication theo chính sách, đồng thời giữ kiểm tra build và các kiểm tra bảo mật phù hợp trên artifact được sinh. Schema và phiên bản generator được quản lý chung; CI chạy generate và kiểm tra diff để phát hiện đầu ra không đồng bộ.

Ở pipeline, ba file có cùng bước build, test và scan. Nhóm xác nhận các bước này dùng chung chính sách và chuyển chúng vào workflow tái sử dụng, còn tham số source path và môi trường được truyền tường minh. Một service cần integration test bổ sung nên giữ phần khác biệt ở cấu hình riêng.

Trong test, nhiều kịch bản khởi tạo khách hàng với cùng dữ liệu nền. Nhóm tạo factory cho phần thông tin mặc định dài, nhưng vẫn khai báo rõ trạng thái và thuộc tính đặc biệt trong từng test. Test tiếp tục chạy độc lập và dễ hiểu.

Sau thay đổi, metric duplication của mã nguồn do nhóm duy trì giảm. Số liệu này không bao gồm mọi dạng lặp của cấu hình và test data, vì vậy nhóm theo dõi thêm việc tái sử dụng workflow và chất lượng fixture bằng review/checklist riêng. Cách báo cáo rõ phạm vi giúp tránh hiểu nhầm rằng một tỷ lệ scanner duy nhất mô tả toàn bộ mức độ lặp trong repository.

## Checklist đánh giá mã sinh, cấu hình lặp và dữ liệu test

- [ ] Đã xác định file nào là generated source và công cụ/schema/template tạo ra chúng.
- [ ] Không sửa trực tiếp file sinh nếu thay đổi cần được duy trì ở nguồn tạo.
- [ ] Chính sách loại trừ generated code có phạm vi rõ và không bỏ sót kiểm tra bảo mật cần thiết.
- [ ] Đã kiểm tra tính ổn định của generator và xác minh đầu ra trong CI khi phù hợp.
- [ ] Các cấu hình lặp đã được phân biệt giữa chính sách chung và khác biệt theo môi trường.
- [ ] Cấu hình dùng chung có giao diện tham số rõ, không che giấu giá trị hiệu lực.
- [ ] Không tạo abstraction phức tạp chỉ để loại bỏ những đoạn giống nhau về hình thức.
- [ ] Test data được gom khi giúp giảm bảo trì nhưng vẫn thể hiện rõ điều kiện của từng test.
- [ ] Fixture/factory/builder không tạo trạng thái mutable dùng chung gây phụ thuộc thứ tự test.
- [ ] Metric duplication được đọc đúng phạm vi file, ngôn ngữ và chính sách loại trừ.
- [ ] Logic nghiệp vụ lặp được đánh giá theo ý nghĩa và vòng đời thay đổi, không chỉ theo cú pháp.
- [ ] Sau refactor, test và phân tích được chạy lại; thay đổi metric có thể giải thích được.

Mã sinh, cấu hình lặp và dữ liệu kiểm thử đều có thể tạo ra sự lặp, nhưng cần cách quản lý khác nhau. Với mã sinh, hãy tìm và sửa nguồn tạo; với cấu hình, chỉ tập trung hóa những chính sách thực sự chung; với dữ liệu test, giảm lặp khi điều đó làm test dễ duy trì mà vẫn giữ tính độc lập và rõ ràng. Khi hiểu phạm vi mà scanner đo, nhóm có thể diễn giải duplication đúng hơn, chọn refactor có ích và tránh làm giảm khả năng bảo trì chỉ để đạt một tỷ lệ đẹp trên dashboard.
