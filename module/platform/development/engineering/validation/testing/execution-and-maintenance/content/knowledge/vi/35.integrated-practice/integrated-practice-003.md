# Xây dựng integration test có database container và cleanup đáng tin cậy

Integration test cần kiểm tra cách nhiều thành phần phối hợp với nhau, thường gồm ứng dụng, database, migration, repository và một hoặc nhiều service phụ thuộc. Nếu test dùng database dùng chung hoặc dữ liệu còn sót lại từ lần chạy trước, kết quả có thể phụ thuộc thứ tự, chạy song song sẽ va chạm và lỗi khó tái hiện. Nếu database không được dọn dẹp sau khi test thất bại, những lần chạy tiếp theo có thể tiếp tục sai hoặc làm môi trường kiểm thử phình to.

Một cách tiếp cận đáng tin cậy là khởi chạy database thật trong container dùng cho test, tạo vùng dữ liệu riêng cho từng execution, chạy migration giống quy trình ứng dụng và dọn dẹp theo vòng đời fixture. Container cung cấp một dịch vụ database cô lập; database hoặc schema riêng cung cấp cách ly giữa các test; cleanup có thứ tự bảo đảm tài nguyên được giải phóng kể cả khi assertion hoặc setup lỗi.

Bài thực hành này xây dựng mô hình với PostgreSQL, Docker, Testcontainers và pytest. Các nguyên tắc tương tự áp dụng cho MySQL, SQL Server hoặc database container khác. Mục tiêu là tạo integration test có thể chạy local và CI, hỗ trợ chạy song song, có bằng chứng khi lỗi và không để lại dữ liệu hay container ngoài ý muốn.

## 1. Kết quả cần đạt

Sau bài thực hành, một bộ integration test nên đáp ứng:

- Dùng database engine thật trong container, với phiên bản được ghim rõ ràng.
- Chờ database sẵn sàng bằng health check hoặc readiness strategy, không dựa vào sleep cố định.
- Chạy migration của ứng dụng trên database test.
- Mỗi test execution có database hoặc schema riêng, tránh chia sẻ dữ liệu ngoài ý muốn.
- Ứng dụng và background worker được dừng trước khi xóa database.
- Database được xóa kể cả khi test hoặc migration thất bại.
- Container được dừng khi kết thúc suite và log cần thiết được lưu trước khi teardown.
- CI báo rõ lỗi test, lỗi hạ tầng, thiếu evidence và lỗi cleanup.

## 2. Kiến trúc thực hành

Mô hình được chọn là **một PostgreSQL container cho một pytest session, một database riêng cho mỗi test function**. Cách này cân bằng thời gian khởi động container với mức cách ly dữ liệu:

- Container khởi động một lần trong session và cung cấp PostgreSQL thật.
- Mỗi test tạo một database có tên ngẫu nhiên.
- Migration được chạy trên database mới trước khi test bắt đầu.
- Test nhận engine hoặc connection riêng trỏ vào database của nó.
- Khi test kết thúc, application pool được dispose, database bị drop.
- Khi session kết thúc, Testcontainers dừng container và giải phóng tài nguyên do nó quản lý.

~~~mermaid
flowchart TD
    A[pytest session bắt đầu] --> B[Khởi động PostgreSQL container]
    B --> C[Chờ database readiness]
    C --> D[Test execution bắt đầu]
    D --> E[Tạo database riêng]
    E --> F[Chạy application migrations]
    F --> G[Khởi tạo app và connection pool]
    G --> H[Chạy integration test]
    H --> I[Thu thập report và evidence]
    I --> J[Dừng worker và dispose connection pool]
    J --> K[Drop database của test]
    K --> L{Còn test?}
    L -->|Có| D
    L -->|Không| M[Thu thập container logs nếu cần]
    M --> N[Dừng và xóa container]
~~~

Nếu suite có hàng nghìn test, tạo database mới và chạy migration cho từng test có thể tốn thời gian. Khi đó có thể dùng schema riêng, database riêng theo worker hoặc transaction rollback cho các test đáp ứng điều kiện. Không giảm cách ly chỉ để tăng tốc mà chưa xác minh các test không chia sẻ trạng thái.

## 3. Chuẩn bị môi trường

Cần có:

- Docker Engine hoặc Docker Desktop đang chạy.
- Python và pytest theo phiên bản dự án.
- Testcontainers cho Python.
- SQLAlchemy và driver PostgreSQL tương ứng.
- Công cụ migration mà ứng dụng đang sử dụng, ví dụ Alembic.
- Quyền truy cập Docker daemon từ terminal local hoặc CI runner.

Ví dụ cài dependency trong môi trường dự án:

~~~bash
python -m pip install pytest testcontainers[postgres] sqlalchemy psycopg2-binary alembic
~~~

Trong dự án thực tế, hãy thêm các package vào file dependency lock và dùng đúng phiên bản đã được nhóm xác nhận. Không cài dependency ngẫu nhiên trong từng lần CI chạy vì kết quả có thể thay đổi theo thời điểm.

Kiểm tra Docker trước khi chạy:

~~~bash
docker version
docker info
~~~

Nếu Docker daemon không sẵn sàng, đây là lỗi chuẩn bị hạ tầng. Không phân loại mọi test là failed khi chưa có test nào được dispatch.

### Ghim phiên bản image

Không dùng tag latest cho database test. Tag có thể trỏ tới phiên bản khác sau một thời gian, làm thay đổi hành vi SQL, extension, collation hoặc migration.

Ví dụ:

~~~python
PostgresContainer("postgres:16-alpine")
~~~

Với yêu cầu tái lập nghiêm ngặt, có thể ghim image digest đã được tổ chức phê duyệt. Cần cập nhật phiên bản database test theo kế hoạch và chạy kiểm tra tương thích trước khi đổi.

## 4. Khởi động database container và chờ readiness

Testcontainers quản lý vòng đời container và chờ điều kiện sẵn sàng theo cấu hình của module. Dùng context manager hoặc pytest fixture dạng yield để bảo đảm container được dừng khi session kết thúc.

~~~python
import pytest
from testcontainers.postgres import PostgresContainer


@pytest.fixture(scope="session")
def postgres_server():
    with PostgresContainer("postgres:16-alpine") as postgres:
        yield postgres
~~~

Fixture session khởi động database một lần cho cả pytest session. Testcontainers cung cấp connection URL sau khi container khởi động:

~~~python
connection_url = postgres_server.get_connection_url()
~~~

Không giả định port bên trong container cũng là port trên máy host. Testcontainers thường ánh xạ port động; luôn dùng URL do container cung cấp. Điều này tránh xung đột khi nhiều test run chạy cùng lúc trên một máy.

### Readiness khác với container đang chạy

Container có trạng thái running chưa chắc database đã nhận kết nối. Database có thể đang khởi tạo user, tạo database mặc định hoặc chạy recovery. Cần chờ health check/readiness strategy của Testcontainers và có thể xác minh thêm bằng một kết nối thật:

~~~python
from sqlalchemy import create_engine, text


def assert_database_ready(connection_url):
    engine = create_engine(connection_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    finally:
        engine.dispose()
~~~

Nếu readiness thất bại, lưu container log và phân loại là setup/infra failure. Không thêm sleep cố định như giải pháp mặc định: máy nhanh có thể chờ thừa, máy chậm vẫn có thể chưa sẵn sàng sau thời gian đó.

## 5. Tạo database riêng cho mỗi test

Một database riêng giúp test không nhìn thấy dữ liệu của test khác. Nó cũng hỗ trợ test chạy song song mà không ghi đè bảng của nhau.

Ví dụ dưới đây dùng SQLAlchemy để tạo database tên ngẫu nhiên. Tên được tạo từ UUID hex, chỉ chứa ký tự an toàn; PostgreSQL không cho phép bind parameter cho database identifier trong câu CREATE DATABASE, nên cần giới hạn nguồn tên và đặt trong dấu nháy identifier.

~~~python
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


@pytest.fixture
def db_engine(postgres_server):
    admin_url = make_url(postgres_server.get_connection_url())
    database_name = "test_" + uuid.uuid4().hex

    admin_engine = create_engine(
        admin_url,
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )

    test_engine = None
    try:
        with admin_engine.connect() as connection:
            connection.execute(
                text(f'CREATE DATABASE "{database_name}"')
            )

        test_url = admin_url.set(database=database_name)
        test_engine = create_engine(test_url, pool_pre_ping=True)

        apply_project_migrations(test_engine)
        yield test_engine
    finally:
        try:
            if test_engine is not None:
                test_engine.dispose()
        finally:
            try:
                with admin_engine.connect() as connection:
                    connection.execute(
                        text(
                            f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)'
                        )
                    )
            finally:
                admin_engine.dispose()
~~~

apply_project_migrations đại diện cho lệnh migration thực tế của dự án. Hãy gọi Alembic, Flyway hoặc công cụ migration đang dùng; không thay bằng metadata.create_all() nếu mục tiêu là kiểm tra đường migration giống triển khai thật. Ví dụ WITH (FORCE) yêu cầu phiên bản PostgreSQL hỗ trợ cú pháp này; image PostgreSQL 16 ở trên đáp ứng điều kiện đó.

Các khối try/finally lồng nhau bảo đảm bước drop database và dispose admin engine vẫn được thử ngay cả khi dispose test engine gặp lỗi. test_engine.dispose() đóng pool thuộc fixture trước khi drop database. Nếu ứng dụng tạo engine riêng, ứng dụng phải được shutdown và dispose engine đó trước khi fixture db_engine teardown. Trong dự án thật, ghi nhận riêng lỗi test và lỗi teardown để cleanup exception không che mất nguyên nhân ban đầu.

### Vì sao không chỉ truncate toàn bộ bảng?

Truncate có thể phù hợp với một số suite, nhưng dễ bỏ sót:

- Bảng mới được thêm nhưng chưa có trong danh sách cleanup.
- Sequence, materialized view, large object hoặc extension state.
- Dữ liệu được ghi qua một connection khác.
- Background worker tiếp tục ghi sau khi cleanup.
- Transaction đã commit hoặc test thay đổi schema.

Database riêng giúp dọn dẹp theo một thao tác ở cấp database và giảm phụ thuộc vào danh sách bảng. Đổi lại, việc tạo database và chạy migration cho từng test tốn thời gian hơn.

## 6. Gắn application với database test

Ứng dụng nên nhận cấu hình database hoặc engine từ test fixture thay vì tự kết nối vào database mặc định của developer. Cách inject phụ thuộc kiến trúc ứng dụng.

Ví dụ fixture khởi tạo app với engine đã được tạo:

~~~python
@pytest.fixture
def app(db_engine):
    application = create_app(database_engine=db_engine)
    try:
        yield application
    finally:
        application.stop_background_workers()
~~~

Vì app phụ thuộc db_engine, pytest sẽ teardown app trước db_engine. Nhờ đó, background worker được dừng trước, rồi engine được dispose và database mới bị drop.

Một integration test có thể kiểm tra cả đường đi HTTP và dữ liệu đã ghi:

~~~python
from sqlalchemy import text


def test_order_is_persisted(app, db_engine):
    response = app.post(
        "/orders",
        json={"customer_id": "customer-test-01", "items": [{"sku": "A1", "quantity": 2}]},
    )

    assert response.status_code == 201
    order_id = response.json()["id"]

    with db_engine.connect() as connection:
        row = connection.execute(
            text("SELECT id, status FROM orders WHERE id = :order_id"),
            {"order_id": order_id},
        ).one()

    assert row.status == "created"
~~~

Test trên kiểm tra ứng dụng xử lý request và ghi dữ liệu vào PostgreSQL thật. Trong dự án, dùng factory, client và repository thật của ứng dụng; chỉ thay cấu hình kết nối và các dependency ngoài phạm vi cần kiểm tra.

## 7. Chạy migration và seed data có kiểm soát

Database mới cần có schema đúng như ứng dụng mong đợi. Nên chạy migration thực tế thay vì tạo bảng theo một cách riêng chỉ dành cho test, vì nếu hai đường tạo schema khác nhau, integration test có thể pass trong khi triển khai thật thất bại.

Quy trình:

1. Tạo database trống.
2. Chạy migration từ phiên bản nền tới head theo cách ứng dụng triển khai.
3. Xác minh migration hoàn tất và schema version đúng.
4. Seed dữ liệu tối thiểu cho test.
5. Chạy test.
6. Dispose kết nối và drop database.

Seed data nên:

- Có ID xác định hoặc được tạo riêng cho execution.
- Chỉ chứa dữ liệu cần thiết cho hành vi đang kiểm tra.
- Không phụ thuộc dữ liệu tồn dư từ test khác.
- Có quan hệ khóa ngoại hợp lệ.
- Có cleanup hoặc nằm trong database sẽ bị xóa sau test.

Không seed một bộ dữ liệu lớn cho mọi test nếu phần lớn test chỉ cần vài record. Fixture nhỏ giúp test nhanh hơn và làm rõ điều kiện cần thiết để tái hiện lỗi.

## 8. Khi nào dùng transaction rollback thay cho database riêng?

Transaction rollback có thể nhanh hơn nếu ứng dụng và test cùng sử dụng một connection/transaction, và mọi thao tác ghi đều nằm trong transaction đó.

Mô hình khái niệm:

~~~python
@pytest.fixture
def db_connection(engine):
    connection = engine.connect()
    transaction = connection.begin()
    try:
        yield connection
    finally:
        transaction.rollback()
        connection.close()
~~~

Mô hình này phù hợp với test repository hoặc service có thể inject connection và không tự commit transaction bên ngoài. Nó không đủ tin cậy nếu:

- Ứng dụng mở connection khác từ pool.
- Code gọi commit() trên transaction độc lập.
- Background worker ghi dữ liệu qua process/connection khác.
- Test kiểm tra transaction boundary hoặc nhiều transaction đồng thời.
- DDL hoặc thao tác database không được rollback theo cách dự kiến.

Với integration test đi qua HTTP server thật, worker hoặc nhiều connection, database/schema riêng thường an toàn hơn. Có thể dùng transaction rollback cho test đơn giản và database riêng cho test end-to-end/tích hợp phức tạp. Phải ghi rõ chiến lược cleanup theo tầng test.

## 9. Cleanup đáng tin cậy theo đúng thứ tự

Cleanup cần chạy cả khi setup, assertion hoặc teardown một bước khác thất bại. Thứ tự khuyến nghị:

1. Ngừng nhận công việc mới từ test hoặc application.
2. Dừng background worker, scheduler, consumer và task bất đồng bộ.
3. Đóng session, connection và dispose application connection pool.
4. Thu thập log/evidence cần giữ trước khi tài nguyên biến mất.
5. Drop database hoặc schema riêng của test.
6. Dispose admin engine và các client quản trị.
7. Khi toàn bộ session kết thúc, dừng container và xóa tài nguyên do Testcontainers tạo.

Nếu drop database trước khi worker dừng, worker có thể tiếp tục kết nối và tạo lỗi nhiễu. Nếu dừng container trước khi thu thập log, bằng chứng về lỗi khởi động hoặc query có thể mất.

### Các nguyên tắc cleanup

- Dùng yield fixture hoặc try/finally, không chỉ viết cleanup ở cuối test.
- Cleanup phải an toàn khi chạy hơn một lần (idempotent) nếu framework gọi teardown sau lỗi một phần.
- Dùng tên tài nguyên có namespace theo test/run để tránh xóa nhầm tài nguyên khác.
- Không dùng lệnh dọn dẹp toàn cục như xóa mọi container đang chạy trên máy.
- Nếu cleanup thất bại, báo riêng cleanup failure và giữ log; không ghi test là pass hoàn chỉnh.
- Đặt timeout cho shutdown worker và connection close để teardown không treo vô hạn.

### Xử lý lỗi cleanup

Nếu test fail và cleanup cũng fail, cần giữ cả hai thông tin. Lỗi assertion là kết quả test; lỗi drop database là lỗi teardown. Không để exception cleanup ghi đè hoàn toàn exception gốc. Framework hoặc fixture manager cần ghi exception gốc cùng teardown error vào report.

Trong CI, có thể có job dọn tài nguyên còn sót theo run ID nếu runner bị terminate đột ngột và không chạy được fixture teardown. Job đó phải chỉ xóa tài nguyên có nhãn/ID thuộc pipeline hiện tại, có quyền giới hạn và lưu kết quả cleanup.

## 10. Chạy song song an toàn

Database riêng theo test cho phép nhiều test chạy cùng lúc mà không ghi đè bảng của nhau. Tên database ngẫu nhiên giảm xung đột, nhưng vẫn cần quản lý giới hạn kết nối và tài nguyên.

Khi chạy song song:

- Mỗi execution tạo database hoặc schema riêng.
- Không chia sẻ connection hoặc transaction giữa test không liên quan.
- Đặt giới hạn worker phù hợp với CPU, RAM và max_connections của PostgreSQL.
- Tránh mỗi test khởi động một container nếu một container dùng chung với database riêng đáp ứng được isolation.
- Nếu dùng database theo worker để giảm chi phí migration, bảo đảm test trong cùng worker không chạy đồng thời trên cùng database.
- Dùng namespace/labels gắn với run ID để có thể dọn tài nguyên sau sự cố.

Một database server dùng chung vẫn là tài nguyên chung. Test có thể tranh chấp CPU, I/O hoặc connection pool dù dữ liệu tách biệt. Nếu tải làm test flaky, phân tích resource metrics và giảm concurrency thay vì tăng timeout tùy tiện.

## 11. Thu thập evidence trước teardown

Database container giúp tái hiện gần môi trường thật, nhưng khi test fail cần đủ bằng chứng để hiểu điều gì đã xảy ra.

Nên lưu:

- Test ID, test run ID, execution ID, attempt và commit SHA.
- Image name/tag hoặc digest, PostgreSQL version và container ID.
- Migration revision và schema version.
- Database name hoặc test namespace.
- Connection error, SQLSTATE, query context đã làm sạch và thời điểm.
- Container logs, application logs và trace/correlation ID.
- Kết quả setup, readiness và cleanup.
- JUnit/XML report cùng artifact liên quan.

Không ghi password, connection string đầy đủ có credential, token hoặc dữ liệu cá nhân vào log. Dùng connection URL đã che mật khẩu và fixture giả lập.

Nếu test fail, lấy container log trước khi container dừng. Nếu test pass, không cần giữ mọi log dài hạn; có thể lưu metadata và report theo retention policy. Với failure, giữ evidence đủ để tái hiện trong thời gian điều tra.

## 12. Tích hợp vào CI/CD

CI runner cần quyền sử dụng Docker hoặc một Testcontainers-compatible runtime. Cách cấu hình phụ thuộc nhà cung cấp CI:

- Docker-in-Docker hoặc Docker socket binding.
- Runner self-hosted có Docker daemon.
- Remote Docker host với kết nối được bảo vệ.
- Service container được khai báo sẵn nếu pipeline không cho phép Testcontainers tự quản lý.

Không giả định mọi runner đều có quyền truy cập Docker socket. Xác minh chính sách bảo mật, quyền truy cập và cleanup của runner trước khi dùng. Tránh cấp quyền privileged rộng hơn mức cần thiết.

Một job test điển hình:

~~~yaml
integration-tests:
  runs-on: ubuntu-latest
  timeout-minutes: 20
  steps:
    - uses: actions/checkout@v4
    - uses: actions/setup-python@v5
      with:
        python-version: "3.12"
    - name: Install locked dependencies
      run: python -m pip install -r requirements-test.txt
    - name: Run database integration tests
      run: pytest tests/integration --junitxml=artifacts/integration.xml
    - name: Upload test report
      if: always()
      uses: actions/upload-artifact@v4
      with:
        name: integration-test-report
        path: artifacts/
~~~

Đây là ví dụ rút gọn. Trong workflow thật, tạo thư mục artifacts trước khi chạy hoặc cấu hình report vào thư mục đã tồn tại. Có thể thêm bước thu thập Docker/container logs khi test fail và trước khi Testcontainers teardown; cơ chế cụ thể phụ thuộc fixture/plugin của dự án.

CI cần phân biệt:

- Test assertion failure.
- Database container startup/readiness failure.
- Migration failure.
- Test data/setup failure.
- Teardown/cleanup failure.
- Artifact upload/evidence failure.

Nếu database container không khởi động, không báo toàn bộ test như failed assertion. Đó là lỗi hạ tầng/setup và cần được phân loại riêng trong dashboard.

## 13. Quản lý tài nguyên còn sót sau khi runner bị dừng đột ngột

Fixture teardown không thể chạy nếu process bị kill, máy runner mất điện hoặc job bị terminate cứng. Vì vậy, cần một cơ chế bảo vệ bổ sung:

- Gắn label hoặc metadata cho container/network/volume theo test run.
- Đặt timeout tổng cho job và cleanup grace period.
- Dùng Testcontainers resource reaper nếu môi trường hỗ trợ và được cấu hình đúng.
- Có scheduled cleanup chỉ nhắm tới tài nguyên test đã hết hạn và thuộc runner/project được quản lý.
- Giới hạn retention cho volume/log/artifact để tránh chiếm disk.
- Theo dõi số container, volume và network tồn dư theo runner.

Không chạy lệnh prune toàn cục hoặc xóa mọi container trên runner dùng chung để xử lý một test. Lệnh toàn cục có thể xóa tài nguyên của job khác. Cleanup phải dựa trên owner label, run ID và thời hạn.

## 14. Kiểm tra tính đáng tin cậy của bài thực hành

Sau khi xây dựng fixture, hãy kiểm tra cả trường hợp thành công và lỗi:

1. Chạy một test pass và xác nhận database được tạo rồi drop.
2. Cố ý làm assertion fail; xác nhận report còn failure và database vẫn được dọn.
3. Làm migration fail trong một nhánh kiểm tra; xác nhận finally vẫn drop database đã tạo.
4. Chạy hai test song song; xác nhận mỗi test dùng database khác nhau và không đọc dữ liệu của test kia.
5. Dừng hoặc làm lỗi background worker; xác nhận shutdown diễn ra trước khi drop database.
6. Tắt Docker daemon hoặc dùng image không hợp lệ trong môi trường thử; xác nhận setup failure được phân loại riêng.
7. Kiểm tra container không còn sau khi session kết thúc bình thường.
8. Kiểm tra artifact/report được upload ngay cả khi test thất bại.

Không để lại lỗi cố ý trong nhánh chính. Dùng test fixture hoặc nhánh thử nghiệm để kiểm tra các đường teardown.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng database dùng chung cho mọi test | Dữ liệu tồn dư và test phụ thuộc thứ tự | Database/schema riêng hoặc transaction phù hợp |
| Chỉ kiểm tra container đang running | Test kết nối trước khi database sẵn sàng | Dùng readiness strategy và thử kết nối thật |
| Dùng tag latest | Kết quả thay đổi khi image được cập nhật | Ghim version/digest và nâng cấp có kiểm soát |
| Dùng sleep cố định | Chậm trên máy nhanh, vẫn flaky trên máy chậm | Chờ health/readiness condition |
| Chỉ cleanup ở cuối test | Exception làm bỏ qua cleanup | Dùng fixture yield và finally |
| Drop database khi app còn connection | Teardown lỗi hoặc worker tiếp tục ghi | Dừng worker và dispose pool trước |
| Chỉ dùng transaction rollback cho app nhiều connection | Commit ở connection khác không được rollback | Dùng database/schema riêng hoặc kiểm soát transaction boundary |
| Xóa mọi container khi CI kết thúc | Ảnh hưởng job khác trên runner dùng chung | Dọn theo label/run ID và owner |
| Không lưu log trước khi container dừng | Mất bằng chứng điều tra | Thu thập log trước teardown |
| Phân loại startup error thành test failure | Báo cáo sai chất lượng sản phẩm | Tách setup/infra, test và cleanup result |

## 16. Tiêu chí hoàn thành

Integration test với database container có thể xem là đáng tin cậy khi:

- Database image và toolchain được ghim phiên bản.
- Container được khởi động và readiness được xác minh tự động.
- Migration thực tế của ứng dụng chạy trên database mới.
- Test có database/schema riêng hoặc chiến lược transaction được chứng minh phù hợp.
- Ứng dụng, worker và connection pool được đóng trước khi xóa database.
- Cleanup chạy trong finally/fixture teardown và xử lý được cả setup failure.
- Tài nguyên được định danh theo test/run; không xóa tài nguyên ngoài phạm vi.
- Có evidence đủ để điều tra test failure, startup failure và cleanup failure.
- Chạy song song không gây va chạm dữ liệu và CI có thể phân loại kết quả rõ ràng.

Hãy chạy bài thực hành theo thứ tự: khởi động PostgreSQL container, tạo database riêng, chạy migration, thực hiện một test ghi/đọc dữ liệu, rồi xác nhận database bị xóa. Lặp lại với một test cố ý thất bại và hai test chạy song song. Khi cả đường thành công lẫn đường lỗi đều để lại report hữu ích, không để lại tài nguyên và không ảnh hưởng execution khác, bạn đã có nền tảng integration test có database container và cleanup đáng tin cậy.
