# Quản lý dữ liệu có thời hạn, phiên bản và quan hệ phụ thuộc

Dữ liệu kiểm thử cần được quản lý như một thành phần có vòng đời của test suite. Một test case có thể chạy đúng nhưng cho kết quả khác nhau nếu bộ dữ liệu đã bị thay đổi, hết hạn, thiếu bản ghi tham chiếu hoặc phụ thuộc vào dữ liệu do test khác tạo ra. Khi nhiều pipeline chạy đồng thời, việc dùng chung dữ liệu còn có thể gây ghi đè, xóa nhầm hoặc tạo ra lỗi không ổn định.

Quản lý dữ liệu kiểm thử cần trả lời được ba câu hỏi: dữ liệu được giữ đến khi nào, chính xác phiên bản nào đã được dùng và dữ liệu phụ thuộc vào những tài nguyên nào. Thời hạn giúp kiểm soát lưu trữ và dọn dẹp; phiên bản giúp tái lập; quan hệ phụ thuộc giúp chuẩn bị, thực thi và thu hồi dữ liệu đúng thứ tự.

Trong vận hành kiểm thử, các nội dung này gắn với fixture, seed script, data factory, schema migration, test environment, CI/CD, bằng chứng và cleanup. Một bộ dữ liệu tốt phải có chủ sở hữu, mục đích, phạm vi sử dụng, cách tạo lại, quy tắc bảo vệ và trạng thái vòng đời rõ ràng.

## 1. Mục tiêu và nguyên tắc quản lý dữ liệu

Mục tiêu là cung cấp đúng dữ liệu cho đúng test trong đúng môi trường, đồng thời bảo đảm kết quả có thể tái lập và dữ liệu được xử lý sau khi hết nhu cầu sử dụng.

Các nguyên tắc chính:

- **Có định danh:** mỗi dataset, fixture hoặc bản ghi quan trọng có ID ổn định hoặc quy tắc sinh ID có thể truy vết.
- **Có phiên bản:** ghi rõ nội dung dữ liệu, schema, script tạo dữ liệu và các tham chiếu liên quan.
- **Có thời hạn:** xác định thời điểm hết hiệu lực hoặc thời hạn lưu trữ, cùng hành động khi hết hạn.
- **Có quan hệ phụ thuộc:** biết dữ liệu cần những bản ghi, dịch vụ, schema hoặc cấu hình nào trước khi sử dụng.
- **Có thể tái tạo:** dữ liệu được sinh từ script, factory, fixture hoặc snapshot đã định danh.
- **Có cô lập:** một test run không làm thay đổi dữ liệu của run khác ngoài phạm vi được phép.
- **Có bảo vệ:** dữ liệu thật hoặc nhạy cảm được xử lý theo chính sách, giới hạn quyền và thời gian lưu.
- **Có thể truy vết:** kết quả test liên kết với dataset version, seed run, schema version và Run ID.

Không nên coi một file CSV hoặc một database snapshot là toàn bộ chiến lược quản lý dữ liệu. Cần có metadata mô tả nguồn, phiên bản, cấu trúc, dependency, owner, TTL và cách phục hồi. Nếu chỉ lưu dữ liệu mà không lưu cách tạo và điều kiện sử dụng, nhóm khó giải thích vì sao hai lần chạy cho kết quả khác nhau.

## 2. Phân biệt dataset, fixture, seed và test data factory

Các thuật ngữ này thường được dùng gần nhau nhưng có vai trò khác nhau:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Dataset | Tập dữ liệu có định danh, phiên bản và mục đích sử dụng | Bộ dữ liệu đơn hàng cho regression |
| Fixture | Dữ liệu hoặc trạng thái chuẩn bị cho một test hoặc nhóm test | Một khách hàng đã xác minh và một đơn hàng nháp |
| Seed | Quá trình nạp dữ liệu ban đầu vào môi trường | Script tạo danh mục và tài khoản kiểm thử |
| Data factory | Thành phần sinh dữ liệu theo tham số hoặc quy tắc | Factory tạo đơn hàng với trạng thái và số lượng chỉ định |
| Snapshot | Bản chụp dữ liệu tại một thời điểm | Snapshot database đã làm sạch |
| Reference data | Dữ liệu nền được nhiều test sử dụng | Quốc gia, tiền tệ, loại sản phẩm, bảng mã |
| Generated data | Dữ liệu được sinh khi test chạy | Email giả lập, ID đơn hàng, chuỗi ngẫu nhiên có seed |

Một dataset có thể chứa nhiều fixture. Seed script có thể tạo dataset từ các file fixture và data factory. Snapshot có thể là đầu vào cho một dataset, nhưng snapshot cần metadata và quy tắc hết hạn riêng. Reference data thường ít thay đổi hơn dữ liệu giao dịch, nhưng vẫn cần phiên bản hóa nếu thay đổi của nó có thể ảnh hưởng kết quả.

Cần chọn cách biểu diễn theo mục tiêu. Fixture nhỏ, tĩnh phù hợp với test đơn vị. Data factory phù hợp khi cần nhiều biến thể hoặc dữ liệu duy nhất cho từng test run. Snapshot có thể phù hợp với kiểm thử tích hợp hoặc hiệu năng khi chi phí tạo dữ liệu lớn, nhưng cần kiểm soát dung lượng, tính nhạy cảm và khả năng khôi phục.

## 3. Mô hình metadata cho một dataset

Mỗi dataset nên có metadata đủ để người khác xác định nó là gì, được tạo như thế nào, dùng cho test nào và khi nào phải làm mới hoặc xóa.

| Trường | Mục đích |
|---|---|
| Dataset ID | Định danh logic ổn định |
| Dataset version | Phiên bản nội dung hoặc bản phát hành dữ liệu |
| Description | Mục tiêu và phạm vi dữ liệu |
| Owner | Nhóm hoặc người chịu trách nhiệm |
| Environment scope | Môi trường được phép sử dụng |
| Schema version | Phiên bản cấu trúc dữ liệu tương thích |
| Source | Fixture, factory, snapshot hoặc nguồn đã xử lý |
| Dependencies | Dataset, reference data hoặc dịch vụ cần có |
| Created at | Thời điểm tạo |
| Expires at / TTL | Thời hạn sử dụng hoặc lưu trữ |
| Classification | Mức độ nhạy cảm và yêu cầu bảo vệ |
| Cleanup policy | Xóa, reset, archive hoặc gia hạn có kiểm soát |
| Integrity | Checksum, số lượng bản ghi hoặc kiểm tra tính toàn vẹn |

Ví dụ manifest dataset:

~~~yaml
apiVersion: testing.example.invalid/v1
kind: TestDataset

metadata:
  id: orders-regression
  version: "4.2.0"
  owner: validation-team
  description: Dataset tổng hợp cho regression đơn hàng
  classification: synthetic
  created_at: "2026-04-12T09:00:00Z"
  expires_at: "2026-04-19T09:00:00Z"

spec:
  environment_scope:
    - ci
    - integration

  schema_version: "orders-schema-18"

  source:
    type: fixtures-and-factory
    revision: REPLACE_WITH_GIT_COMMIT
    seed_script: seed/orders-regression.yaml

  dependencies:
    - dataset: reference-catalog
      version: "3.1.0"
    - service: identity-test-provider
      contract_version: "2"

  expected:
    customers: 20
    orders: 120

  cleanup:
    policy: delete-after-expiry
    namespace_per_run: true
~~~

Đây là manifest minh họa; schema, API version và tên trường phải được công cụ của dự án định nghĩa. Thời điểm trong ví dụ là dữ liệu mẫu. Khi dùng TTL tương đối, cần xác định TTL bắt đầu từ lúc tạo dataset, lúc nạp vào môi trường hay lúc test run bắt đầu.

Metadata không nên chứa credential hoặc dữ liệu cá nhân. Nếu cần tham chiếu nguồn nhạy cảm, dùng ID hoặc URI nội bộ có phân quyền. Không lưu giá trị bí mật trực tiếp trong manifest.

## 4. Quản lý phiên bản dữ liệu

Phiên bản dữ liệu cho biết nội dung nào đã được dùng trong một lần chạy. Nếu file fixture, seed script hoặc reference data thay đổi nhưng không tăng version, kết quả cũ khó tái lập.

Một dataset version nên đại diện cho một tập nội dung xác định. Có thể sử dụng version theo quy ước của nhóm:

- **Major:** thay đổi cấu trúc hoặc ngữ nghĩa khiến test hiện tại không còn tương thích.
- **Minor:** bổ sung dữ liệu hoặc tình huống mới mà vẫn giữ tương thích.
- **Patch:** sửa lỗi dữ liệu hoặc metadata mà không thay đổi hợp đồng sử dụng.

Quy ước này chỉ là gợi ý; quan trọng là định nghĩa rõ khi nào tăng version. Nếu dữ liệu thay đổi mà test có thể quan sát được khác đi, cần phát hành version mới. Không sửa nội dung của version đã được dùng cho báo cáo phát hành hoặc điều tra lỗi.

### 4.1. Phiên bản logic và checksum

Dataset ID và version giúp con người tham chiếu. Checksum hoặc content hash giúp xác minh chính xác nội dung đã dùng. Có thể ghi hash của manifest, fixture và script seed cùng với Run ID.

Ví dụ metadata cho lần chạy:

~~~yaml
run_data:
  dataset_id: orders-regression
  dataset_version: "4.2.0"
  manifest_sha256: REPLACE_WITH_HASH
  seed_revision: REPLACE_WITH_GIT_COMMIT
  schema_version: orders-schema-18
  run_id: RUN-ORDER-042
~~~

Nếu dữ liệu được sinh động từ factory, cần lưu cả version factory, tham số đầu vào và random seed. Chỉ lưu dataset version có thể chưa đủ nếu factory hoặc thuật toán sinh dữ liệu đã thay đổi.

### 4.2. Không ghi đè version đã phát hành

Khi cần sửa dữ liệu của version cũ:

1. Tạo bản sao hoặc branch từ version hiện tại.
2. Sửa fixture hoặc seed script.
3. Chạy kiểm tra schema, ràng buộc và test phụ thuộc.
4. Tăng version theo quy ước.
5. Ghi changelog và lý do thay đổi.
6. Phát hành version mới.
7. Giữ version cũ theo retention để tái lập những lần chạy đã dùng nó.

Không tái sử dụng cùng một version cho hai nội dung khác nhau. Nếu cần lưu snapshot, đặt ID bất biến hoặc checksum để có thể phân biệt snapshot được tạo từ cùng tên nhưng khác nội dung.

## 5. Quản lý thời hạn, TTL và retention

Thời hạn sử dụng (TTL) và thời hạn lưu trữ (retention) có liên quan nhưng không đồng nghĩa:

- **TTL** xác định một tài nguyên hoặc bản dữ liệu được phép tồn tại hoặc được dùng đến khi nào.
- **Retention** xác định dữ liệu hoặc bằng chứng phải được giữ lại trong bao lâu trước khi xóa hoặc archive.

Ví dụ, database tạm cho một pull request có thể có TTL 8 giờ. Test report và log của lần chạy đó có thể được giữ 30 ngày theo chính sách CI. Dataset fixture chuẩn có thể được giữ trong repository lâu hơn nhiều vì nó là đầu vào có thể tái tạo.

Cần định nghĩa thời hạn theo loại dữ liệu:

| Loại dữ liệu | Chính sách thời hạn gợi ý | Hành động khi hết hạn |
|---|---|---|
| Dữ liệu sinh cho một test run | Đến khi test và evidence collection hoàn tất | Xóa hoặc reset |
| Database/schema ephemeral | TTL theo môi trường hoặc Run ID | Drop sau khi xác minh không còn consumer |
| Fixture trong repository | Theo vòng đời phiên bản và chính sách repository | Archive version cũ khi cần |
| Snapshot để điều tra | Thời hạn ngắn có owner và lý do | Xóa sau khi hết nhu cầu |
| Log và report | Theo retention của CI hoặc dự án | Archive hoặc xóa theo policy |
| Reference data | Theo phiên bản và nhu cầu tương thích | Phát hành version mới, giữ bản cũ cho run lịch sử |
| Dữ liệu nhạy cảm đã xử lý | Theo chính sách bảo vệ dữ liệu | Xóa an toàn hoặc hủy khóa theo quy định |

Thời hạn cần có nguồn quy định và owner. Không đặt một TTL chung cho mọi loại dữ liệu. Bằng chứng phục vụ điều tra, dữ liệu fixture chuẩn và database tạm có mục đích lưu trữ khác nhau.

### 5.1. Xác định thời điểm bắt đầu TTL

Ghi rõ TTL được tính từ:

- Thời điểm tạo dataset.
- Thời điểm nạp dataset vào môi trường.
- Thời điểm bắt đầu test run.
- Thời điểm kết thúc test run.
- Thời điểm owner phê duyệt giữ lại để điều tra.

Với tài nguyên tạm, nên gán ExpiresAt ngay lúc tạo thay vì chờ đến khi test kết thúc. Nếu pipeline bị hủy hoặc runner mất kết nối, TTL vẫn giúp sweeper nhận diện tài nguyên hết hạn.

### 5.2. Gia hạn có kiểm soát

Khi cần giữ dữ liệu lâu hơn, gia hạn phải có lý do, owner, thời điểm mới và lịch sử thay đổi. Không tự động gia hạn vô hạn chỉ vì một defect còn mở. Có thể giữ snapshot hoặc bản sao tối thiểu cần cho điều tra thay vì kéo dài toàn bộ môi trường.

## 6. Quan hệ phụ thuộc giữa các dữ liệu

Một test hiếm khi dùng một bản ghi độc lập. Ví dụ, một đơn hàng có thể phụ thuộc vào khách hàng, địa chỉ, sản phẩm, giá, tồn kho, phương thức thanh toán và tenant. Nếu thiếu một bản ghi tham chiếu, seed có thể thất bại hoặc test trả về kết quả sai.

Quan hệ phụ thuộc cần được mô tả như một đồ thị có hướng. Nếu A cần B tồn tại trước, biểu diễn B → A. Khi chuẩn bị dữ liệu, tạo theo thứ tự topo từ nút không có dependency đến nút phụ thuộc. Khi dọn, xử lý theo thứ tự ngược lại để không vi phạm khóa ngoại hoặc ràng buộc nghiệp vụ.

Ví dụ:

~~~text
Tenant
  |
  +------> Customer
  |           |
  |           v
  +------> Address
  |           |
  v           v
Product ---> Order
               |
               v
             Payment
~~~

Đây là mô hình khái niệm. Trong hệ thống thực tế, quan hệ có thể phức tạp hơn và có nhiều cạnh. Một số dependency là quan hệ dữ liệu, một số là dịch vụ hoặc cấu hình bên ngoài.

Các nhóm dependency thường gặp:

- **Referential dependency:** khóa ngoại hoặc bản ghi tham chiếu.
- **Business dependency:** khách hàng phải được xác minh trước khi tạo giao dịch; đơn hàng phải ở trạng thái chờ trước khi phê duyệt.
- **Schema dependency:** bảng, cột, enum hoặc migration phải tồn tại trước khi nạp fixture.
- **Environment dependency:** database, tenant, bucket hoặc service endpoint phải sẵn sàng.
- **Identity dependency:** user, role, group hoặc service account phải được tạo trước khi gán quyền.
- **Temporal dependency:** dữ liệu phải có ngày hiệu lực hoặc trạng thái phù hợp với thời điểm test.
- **External dependency:** sandbox hoặc dịch vụ giả lập cần sẵn sàng trước khi test gọi đến.

## 7. Khai báo dependency và thứ tự seed

Mỗi dataset hoặc fixture group nên khai báo dependency trực tiếp thay vì dựa vào thứ tự file hoặc thứ tự test chạy.

Ví dụ:

~~~yaml
datasets:
  reference-catalog:
    version: "3.1.0"
    depends_on: []

  customer-baseline:
    version: "2.0.0"
    depends_on:
      - reference-catalog

  order-regression:
    version: "4.2.0"
    depends_on:
      - customer-baseline
      - reference-catalog

  payment-regression:
    version: "1.5.0"
    depends_on:
      - order-regression
      - payment-sandbox
~~~

Bộ điều phối seed cần:

1. Đọc manifest và xác thực các dependency được khai báo.
2. Phát hiện dependency bị thiếu hoặc version không tương thích.
3. Phát hiện chu trình trong đồ thị.
4. Tính thứ tự chuẩn bị hợp lệ.
5. Kiểm tra dependency đã sẵn sàng trước khi seed dữ liệu phụ thuộc.
6. Ghi trạng thái và bằng chứng cho từng nhóm.
7. Khi cleanup, đi theo thứ tự ngược và chỉ xóa tài nguyên thuộc run.

Nếu đồ thị có chu trình, ví dụ A cần B và B lại cần A, không nên xử lý bằng cách thay đổi thứ tự thủ công một cách tùy tiện. Cần tách dữ liệu nền, dùng bước tạo trạng thái ban đầu trung gian hoặc thiết kế lại fixture để phá chu trình.

Không phải dependency nào cũng cần được tạo lại. Reference data dùng chung có thể được provision một lần và chỉ được xác minh version trước mỗi run. Manifest phải phân biệt dependency được sở hữu bởi run với dependency chỉ được tham chiếu.

## 8. Chuẩn bị dữ liệu theo fixture và data factory

Fixture phù hợp với các tình huống ổn định, nhỏ và có kết quả mong đợi rõ ràng. Data factory phù hợp khi test cần dữ liệu duy nhất, nhiều biến thể hoặc tham số hóa.

Một fixture nên có:

- ID hoặc tên rõ mục đích.
- Tiền điều kiện và dependency.
- Nội dung dữ liệu hoặc tham số tạo.
- Phiên bản.
- Quy tắc cleanup.
- Test case hoặc suite sử dụng.

Data factory nên có:

- API tạo dữ liệu có tham số.
- Giá trị mặc định hợp lệ.
- Khả năng tạo ID duy nhất theo Run ID hoặc test ID.
- Random seed có thể cố định nếu dùng dữ liệu ngẫu nhiên.
- Cơ chế ghi nhận ID tài nguyên đã tạo.
- Cách dọn dữ liệu do factory tạo.

Ví dụ factory tạo đơn hàng:

~~~python
def create_order(customer_id, product_id, quantity=1, seed=None):
    payload = {
        "customer_id": customer_id,
        "items": [
            {
                "product_id": product_id,
                "quantity": quantity
            }
        ],
        "test_data": True
    }
    return order_api.create(payload)
~~~

Đây là mã minh họa. Factory thực tế cần xác thực phản hồi, lưu ID được tạo và xử lý lỗi. Không dùng một ID cố định cho tất cả test chạy song song nếu các test có thể sửa hoặc xóa bản ghi đó.

Với dữ liệu sinh ngẫu nhiên, lưu seed và phiên bản thuật toán. Khi test fail, nhóm cần tái tạo được cùng dữ liệu đầu vào. Nếu không thể tái tạo chính xác, lưu payload đã loại bỏ thông tin nhạy cảm cùng metadata cần thiết.

## 9. Schema version và tương thích dữ liệu

Dataset phải tương thích với schema mà ứng dụng và test đang sử dụng. Schema thay đổi có thể ảnh hưởng tên cột, kiểu dữ liệu, ràng buộc, quan hệ và ý nghĩa trường.

Mỗi lần chạy nên ghi:

- Database engine và phiên bản.
- Schema version hoặc migration revision.
- Dataset version.
- Seed script revision.
- Phiên bản ứng dụng hoặc API contract.

Trước khi nạp dữ liệu, xác minh schema đã ở phiên bản tương thích. Không chạy seed của version mới trên schema cũ rồi cố khắc phục bằng cách bỏ qua lỗi. Cũng không giả định migration mới luôn tương thích ngược với fixture cũ.

Khi schema thay đổi:

1. Đánh giá dataset và fixture nào bị ảnh hưởng.
2. Cập nhật seed hoặc data factory.
3. Tạo dataset version mới nếu nội dung hoặc hợp đồng thay đổi.
4. Kiểm tra migration và ràng buộc dữ liệu.
5. Chạy test phụ thuộc và regression liên quan.
6. Cập nhật dependency metadata và tài liệu.
7. Giữ bản dataset cũ trong thời gian cần thiết để tái lập run lịch sử.

Nếu có thể, thiết kế migration theo hướng tương thích trong giai đoạn chuyển đổi: bổ sung trường trước, cập nhật ứng dụng và dữ liệu, sau đó mới loại bỏ cấu trúc cũ khi không còn consumer. Điều này giúp test suite và môi trường có thời gian chuyển đổi có kiểm soát.

## 10. Cô lập dữ liệu giữa các test run

Dữ liệu dùng chung có thể khiến test ảnh hưởng lẫn nhau. Ví dụ, test A cập nhật trạng thái đơn hàng, test B đọc cùng đơn hàng và mong đợi trạng thái ban đầu. Khi chạy riêng từng test, cả hai đều pass; khi chạy song song, kết quả không ổn định.

Các cách cô lập phổ biến:

- **Namespace per run:** tạo schema, tenant hoặc prefix riêng cho mỗi Run ID.
- **Fixture per test:** mỗi test có bản ghi riêng, được tạo và dọn trong vòng đời test.
- **Transaction rollback:** dùng transaction và rollback sau test nếu mọi thao tác nằm trong transaction đó.
- **Database per worker:** mỗi worker có database hoặc schema riêng.
- **Snapshot clone:** tạo bản sao từ dataset bất biến cho từng run.
- **Lease hoặc lock:** dùng khi tài nguyên không thể nhân bản và cần loại trừ truy cập đồng thời.

Không phải test nào cũng có thể dùng transaction rollback. Một số hệ thống ghi qua nhiều service, queue hoặc API ngoài transaction. Trong trường hợp đó, dùng namespace riêng, fixture có ID duy nhất hoặc cleanup theo inventory.

Nếu nhiều test phụ thuộc vào cùng một reference dataset chỉ đọc, có thể chia sẻ an toàn hơn. Tuy nhiên, cần bảo đảm test không sửa reference data và quyền ghi bị chặn ở tầng phù hợp.

## 11. Dữ liệu kiểm thử song song và tính xác định

Khi chạy test song song, mỗi test hoặc worker cần biết chính xác dữ liệu mà nó sở hữu. Có thể tạo ID theo cấu trúc:

~~~text
<environment-id>/<run-id>/<worker-id>/<test-case-id>/<entity-type>
~~~

Ví dụ ID logic:

~~~text
ci-17/run-842/worker-03/ORD-CREATE-001/order
~~~

Định dạng cụ thể tùy hệ thống. Không nhúng dữ liệu bí mật hoặc thông tin cá nhân vào ID. Nếu giới hạn độ dài hoặc ký tự, dùng hash hoặc ID ngắn có bảng ánh xạ.

Để tăng tính xác định:

- Cố định random seed cho test cần tái lập.
- Ghi timezone và clock policy.
- Dùng clock giả lập cho test phụ thuộc thời gian khi phù hợp.
- Tránh dùng ngày hiện tại hoặc dữ liệu bên ngoài thay đổi mà không kiểm soát.
- Ghi phiên bản reference data và feature flag.
- Không dựa vào thứ tự seed hoặc thứ tự test ngoài dependency được khai báo.
- Thu thập ID các bản ghi tạo ra để cleanup đúng scope.

Test dữ liệu theo thời gian cần đặc biệt chú ý ngày hiệu lực, múi giờ, thời điểm hết hạn và daylight saving nếu có. Dùng timestamp cố định trong fixture hoặc clock được điều khiển giúp tránh test thay đổi kết quả theo ngày chạy.

## 12. Bảo vệ dữ liệu và phân loại dữ liệu

Dữ liệu kiểm thử có thể chứa thông tin nhận diện, thông tin tài chính, dữ liệu nội bộ hoặc credential. Trước khi sử dụng, cần xác định phân loại dữ liệu và quy tắc xử lý.

Ưu tiên theo thứ tự:

1. Dữ liệu tổng hợp được tạo cho mục đích test.
2. Dữ liệu giả lập có cấu trúc và phân phối gần với dữ liệu thực.
3. Dữ liệu đã làm sạch hoặc giả danh hóa theo quy trình được phê duyệt.
4. Snapshot có nguồn gốc từ dữ liệu thật chỉ khi có căn cứ, quyền truy cập và biện pháp bảo vệ phù hợp.

Các biện pháp cần cân nhắc:

- Mask hoặc tokenize trường nhạy cảm.
- Loại bỏ trường không cần cho test.
- Giới hạn truy cập theo role và môi trường.
- Mã hóa dữ liệu khi truyền và lưu trữ.
- Không ghi dữ liệu nhạy cảm vào log hoặc screenshot.
- Áp dụng retention và xóa theo chính sách.
- Kiểm tra dữ liệu đã xử lý không thể dễ dàng tái nhận diện khi yêu cầu bảo vệ đòi hỏi.

Masking cần giữ được tính nhất quán quan hệ nếu test cần liên kết các bản ghi. Ví dụ, cùng một khách hàng phải nhận cùng một mã giả danh trong các bảng liên quan. Nếu mỗi bảng thay thế độc lập, khóa ngoại hoặc quy tắc nghiệp vụ có thể bị phá vỡ.

Không xem dữ liệu đã mask là tự động an toàn trong mọi trường hợp. Cần đánh giá nguy cơ tái nhận diện và giới hạn quyền truy cập vào bản nguồn.

## 13. Refresh, reset và cleanup dữ liệu

Các thao tác này có mục đích khác nhau:

- **Refresh:** cập nhật dataset hoặc snapshot lên version mới.
- **Reset:** đưa dữ liệu trong một namespace hoặc môi trường về trạng thái ban đầu.
- **Cleanup:** xóa dữ liệu và tài nguyên tạm sau khi hết nhu cầu.
- **Archive:** giữ bản dữ liệu hoặc metadata để truy vết theo retention.

Một quy trình refresh/reset nên:

1. Xác định dataset, version hiện tại và consumer đang sử dụng.
2. Kiểm tra dependency và schema tương thích.
3. Tạo snapshot hoặc backup nếu cần.
4. Nạp version mới vào namespace mới hoặc thực hiện migration có kiểm soát.
5. Kiểm tra số lượng, quan hệ và trạng thái dữ liệu.
6. Chuyển consumer sang version mới.
7. Giữ version cũ trong thời gian chuyển đổi nếu cần rollback.
8. Xóa bản cũ khi không còn consumer và đã hết retention.

Không reset một dataset dùng chung khi các test run khác đang hoạt động. Dùng lock, namespace riêng hoặc snapshot clone để tránh xung đột. Nếu reset thất bại giữa chừng, ghi trạng thái PARTIAL và không cho test tiếp tục trên dataset chưa được xác minh.

Cleanup dữ liệu cần đi theo dependency ngược. Nếu payment phụ thuộc order, xóa payment trước order; nếu order phụ thuộc customer và product, chỉ xóa customer/product sau khi mọi order thuộc run đã được xử lý.

## 14. Xử lý dữ liệu hết hạn và orphan

Dataset hoặc fixture tạm có thể hết hạn trong khi pipeline bị hủy, worker mất kết nối hoặc cleanup không chạy. Cần có bộ kiểm tra định kỳ để tìm dữ liệu orphan.

Một TTL sweeper có thể:

1. Liệt kê dataset, namespace và bản ghi có metadata quản lý.
2. Lọc đối tượng quá hạn.
3. Kiểm tra Run ID, Environment ID và trạng thái pipeline.
4. Kiểm tra owner, dependency và lease đang hoạt động.
5. Bỏ qua dữ liệu được preserve hợp lệ hoặc có retention dài hơn.
6. Tạo danh sách cleanup dự kiến.
7. Xóa hoặc archive theo policy.
8. Xác minh kết quả và ghi audit report.

Không xóa chỉ dựa vào ngày tạo hoặc tiền tố tên. Cần kiểm tra metadata và ownership để tránh xóa dữ liệu của run đang hoạt động. Với dataset không có metadata hoặc không xác định được owner, đưa vào danh sách cần xác minh thay vì tự động xóa.

Các trạng thái vòng đời dữ liệu có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| DRAFT | Đang xây dựng, chưa được dùng trong pipeline bắt buộc |
| VALIDATED | Đã kiểm tra cấu trúc và dữ liệu |
| ACTIVE | Được phép sử dụng trong phạm vi đã định |
| DEPRECATED | Không dùng cho run mới, còn giữ để tương thích |
| EXPIRED | Đã hết thời hạn sử dụng |
| ARCHIVED | Được lưu theo retention, không còn phục vụ test thường xuyên |
| DELETED | Đã xóa và xác minh |

Chỉ chuyển sang DELETED sau khi xác minh dữ liệu và tài nguyên thuộc phạm vi đã được xử lý. Nếu bản ghi vẫn được giữ vì yêu cầu lưu bằng chứng, trạng thái phải phản ánh điều đó.

## 15. Quan hệ dữ liệu với test case và bằng chứng

Một test case nên khai báo dataset hoặc fixture mà nó cần. Báo cáo thực thi cần lưu version và định danh dữ liệu thực tế được sử dụng.

Một liên kết truy vết có thể gồm:

~~~text
Requirement / Risk
       |
       v
Test Case ID
       |
       v
Fixture / Dataset ID + Version
       |
       v
Seed Run / Environment ID
       |
       v
Test Run ID + Attempt
       |
       v
Evidence ID / Defect ID
~~~

Ví dụ metadata cho một test case:

~~~yaml
test_case:
  id: ORD-CREATE-001
  purpose: Tạo đơn với dữ liệu hợp lệ
  data_requirements:
    - dataset: reference-catalog
      version: "3.1.0"
      access: read-only
    - dataset: customer-baseline
      version: "2.0.0"
      fixture: verified-customer
      access: read-only
    - factory: order-factory
      version: "1.4.0"
      output: unique-order-per-test
~~~

Đây là cấu trúc minh họa. Công cụ test management có thể lưu quan hệ này trong metadata, annotation hoặc file manifest. Dù dùng cách nào, báo cáo cần cho biết dữ liệu nào đã được sử dụng và có thể tái tạo nó.

Khi test FAIL, lưu ID của các bản ghi liên quan, dataset version, seed revision và random seed. Không cần đính kèm toàn bộ dataset vào defect nếu chỉ một vài ID và bằng chứng đã đủ. Giữ dữ liệu tối thiểu cần thiết giúp giảm rủi ro lộ thông tin và giảm dung lượng lưu trữ.

## 16. Tích hợp quản lý dữ liệu vào CI/CD

Quản lý dữ liệu nên là một stage rõ ràng trong pipeline, trước khi test phụ thuộc được chạy.

Luồng tham khảo:

~~~text
Resolve dataset manifest
        |
        v
Validate version and schema compatibility
        |
        v
Resolve dependencies
        |
        v
Provision isolated namespace
        |
        v
Seed reference data
        |
        v
Seed dependent fixtures in order
        |
        v
Verify counts, relations and states
        |
        v
Publish dataset metadata
        |
        v
Run selected tests
        |
        v
Collect evidence
        |
        v
Reset or cleanup run-scoped data
~~~

Các quy tắc vận hành:

- Pin dataset version và seed revision trong pipeline.
- Kiểm tra schema compatibility trước khi seed.
- Tạo namespace riêng cho run hoặc worker khi cần.
- Chạy seed theo dependency graph.
- Chặn test nếu dependency chưa sẵn sàng.
- Lưu dataset ID, version, checksum và Run ID.
- Dùng dữ liệu tổng hợp và secret manager.
- Chạy cleanup theo TTL hoặc trạng thái kết thúc.
- Có fallback cho trường hợp seed hoặc cleanup thất bại.
- Không để test tự tải một dataset không xác định version từ URL thay đổi.

Với dữ liệu lớn, có thể tạo snapshot hoặc cache bất biến theo dataset version để giảm thời gian seed. Cache cần key chứa version, schema version và checksum; không tái sử dụng cache nếu một trong các yếu tố này thay đổi.

## 17. Ví dụ: dataset regression cho đơn hàng

Giả sử một suite regression kiểm tra đơn hàng, thanh toán và tồn kho. Dữ liệu cần có tenant, customer, address, product, inventory, order và payment.

| Nhóm dữ liệu | Phiên bản hoặc fixture | Dependency | Quy tắc thời hạn |
|---|---|---|---|
| Reference catalog | catalog-v3.1 | Không có | Giữ theo version |
| Tenant baseline | tenant-v2.0 | Reference catalog | Theo vòng đời môi trường |
| Customer baseline | customer-v2.0 | Tenant baseline | Theo Run ID hoặc snapshot |
| Product inventory | inventory-v5.2 | Tenant, catalog | Reset sau run |
| Order regression | orders-v4.2 | Customer, product, inventory | Xóa sau evidence collection |
| Payment fixtures | payment-v1.5 | Order, payment sandbox | Xóa sau run; giữ report |
| Test evidence | report và trace của run | Run ID, dataset metadata | Theo retention của dự án |

Trình tự chuẩn bị:

1. Xác minh catalog version và schema.
2. Tạo tenant namespace riêng.
3. Nạp customer và address.
4. Nạp product và inventory.
5. Tạo order ở các trạng thái cần kiểm tra.
6. Tạo payment fixture hoặc sandbox reference.
7. Xác minh số lượng và quan hệ.
8. Ghi dataset version và ID bản ghi vào metadata của run.

Trình tự cleanup đi ngược dependency: xử lý payment, sau đó order, inventory, product/customer thuộc namespace và cuối cùng thu hồi tenant namespace. Catalog dùng chung chỉ được giữ nguyên.

Nếu test chạy song song, mỗi worker có thể nhận namespace hoặc tập order riêng. Không để một worker cập nhật inventory mà worker khác đang dùng nếu test không được thiết kế để kiểm tra cạnh tranh tài nguyên.

## 18. Mẫu manifest và checklist quản lý dữ liệu

Có thể dùng mẫu manifest đơn giản sau để bắt đầu:

~~~yaml
dataset:
  id: order-regression
  version: "4.2.0"
  owner: validation-team
  classification: synthetic
  schema_version: orders-schema-18

  source:
    type: fixture-and-factory
    revision: REPLACE_WITH_GIT_COMMIT

  dependencies:
    - id: reference-catalog
      version: "3.1.0"
    - id: customer-baseline
      version: "2.0.0"

  lifecycle:
    ttl: 8h
    cleanup: delete-run-scoped-data
    preserve_on_failure: false

  isolation:
    strategy: namespace-per-run

  validation:
    expected_order_count: 120
    verify_foreign_keys: true
    verify_business_states: true
~~~

Checklist trước khi dùng dataset:

~~~markdown
# Test data readiness checklist

## Định danh và phiên bản
- [ ] Dataset ID và version đã được xác định
- [ ] Manifest, fixture và seed revision đã được ghi
- [ ] Schema version tương thích
- [ ] Checksum hoặc integrity check đã được xác minh

## Dependency
- [ ] Các dependency đã được khai báo
- [ ] Không có dependency bị thiếu hoặc chu trình
- [ ] Thứ tự seed đã được xác định
- [ ] Dịch vụ và identity cần thiết đã sẵn sàng

## Chất lượng và bảo vệ
- [ ] Số lượng, quan hệ và trạng thái bản ghi đạt
- [ ] Dữ liệu phù hợp với mục tiêu test
- [ ] Phân loại dữ liệu và quyền truy cập đã được kiểm tra
- [ ] Secret và dữ liệu nhạy cảm không xuất hiện trong fixture/log

## Vòng đời
- [ ] TTL và retention được xác định
- [ ] Owner và cleanup policy đã được gán
- [ ] Namespace hoặc cơ chế cô lập đã sẵn sàng
- [ ] Có thể reset, tái tạo hoặc khôi phục dữ liệu
- [ ] Bằng chứng và metadata sẽ liên kết với Run ID
~~~

Mẫu cần được điều chỉnh theo công cụ và loại dữ liệu của dự án. Không đánh dấu dataset ACTIVE chỉ vì seed script chạy xong; cần kiểm tra tính toàn vẹn, dependency và khả năng sử dụng của test runner.

## 19. Theo dõi chất lượng và vận hành dữ liệu

Các chỉ số giúp phát hiện vấn đề trong quản lý dữ liệu:

- Tỷ lệ seed thành công theo dataset và môi trường.
- Thời gian chuẩn bị dữ liệu theo kích thước dataset.
- Số lần test bị BLOCKED do thiếu hoặc sai dữ liệu.
- Số lần dữ liệu bị thay đổi ngoài version đã công bố.
- Tỷ lệ dataset hết hạn nhưng chưa được cleanup.
- Số lượng orphan record, namespace hoặc snapshot.
- Tỷ lệ test bị flaky do chia sẻ hoặc phụ thuộc dữ liệu.
- Tỷ lệ dependency được khai báo đầy đủ.
- Tỷ lệ dataset có owner, version, TTL và cleanup policy.
- Thời gian khôi phục dataset sau khi refresh hoặc migration thất bại.

Rà soát định kỳ các dataset ít được sử dụng, version cũ, fixture trùng lặp và dữ liệu không còn test consumer. Loại bỏ dữ liệu thừa theo retention, nhưng giữ metadata đủ để biết version nào từng được dùng trong các Run ID lịch sử.

Khi một lỗi xuất hiện do dữ liệu, cần phân biệt lỗi ứng dụng, lỗi seed, lỗi fixture, sai schema, dependency chưa sẵn sàng và xung đột do chạy song song. Lưu bằng chứng về trạng thái dữ liệu trước và sau thao tác có thể giúp xác định nguồn thay đổi.

## 20. Nguyên tắc cần duy trì

Dữ liệu kiểm thử có thể tái lập khi nhóm biết nó đến từ đâu, version nào, schema nào, dependency nào, được giữ đến khi nào và được dọn theo quy tắc nào. Mỗi lần chạy cần ghi dataset ID, version, seed revision, checksum khi có, schema version, random seed và Run ID.

Quan hệ phụ thuộc quyết định thứ tự chuẩn bị và thu hồi. Thời hạn quyết định khi nào dữ liệu cần refresh, archive hoặc delete. Phiên bản quyết định khả năng tái lập và so sánh lịch sử. Ba yếu tố này cần được quản lý cùng nhau để tránh dữ liệu cũ, dữ liệu orphan, test phụ thuộc thứ tự và kết quả không ổn định.

Chuỗi truy vết nên được duy trì từ **test case → dataset/fixture version → dependency graph → seed run → environment → test run → evidence/defect → cleanup hoặc archive**. Khi chuỗi này được mô tả trong metadata và tự động hóa trong CI/CD, nhóm có thể chuẩn bị dữ liệu đúng thứ tự, chạy test độc lập, điều tra lỗi có căn cứ và kiểm soát vòng đời dữ liệu hiệu quả.

