# SqlSession và ranh giới một lần làm việc với dữ liệu

## 1. Vì sao cần xác định ranh giới một lần làm việc?

Một yêu cầu nghiệp vụ thường cần nhiều câu SQL: đọc trạng thái hiện tại, kiểm tra điều kiện, cập nhật một bản ghi rồi ghi thêm bản ghi liên quan. Nếu mỗi thao tác diễn ra trong một phiên và giao dịch riêng, ứng dụng có thể lưu được một nửa công việc rồi thất bại ở nửa còn lại.

Trong chương **Kiến trúc** của module **MYBATIS**, `SqlSession` là điểm nối giữa mã Java và hoạt động truy cập dữ liệu của MyBatis. Thông qua phiên, ứng dụng lấy Mapper, thực thi SQL, quản lý giao dịch trong cách dùng thuần MyBatis và kết thúc việc sử dụng tài nguyên.

MyBatis cho phép chủ động viết SQL, đồng thời ánh xạ tham số và kết quả về đối tượng Java một cách nhất quán. `SqlSession` bổ sung ranh giới thực thi cho những câu SQL đó: chúng được gọi trong phiên nào, chia sẻ trạng thái nào, thuộc giao dịch nào và kết thúc vào lúc nào.

Một **đơn vị công việc** là nhóm thao tác mà ứng dụng muốn xử lý như một lần làm việc có ý nghĩa. Ví dụ:

- Tra cứu một tài khoản để hiển thị chi tiết.
- Chuyển tiền giữa hai tài khoản.
- Tạo đơn hàng cùng các dòng hàng.
- Xử lý một phần dữ liệu nhập theo một giao dịch batch.

Đơn vị công việc do nghiệp vụ và yêu cầu nhất quán quyết định. Không thể chỉ đếm số phương thức Mapper hoặc số câu SQL để suy ra ranh giới giao dịch.

## 2. SqlSession nằm ở đâu trong kiến trúc?

```mermaid
flowchart TD
    A[Service xác định đơn vị công việc] --> B[SqlSessionFactory]
    B --> C[Mở SqlSession]
    C --> D[Lấy Mapper gắn với phiên]
    D --> E[Executor]
    E --> F[JDBC Connection và giao dịch]
    F --> G[Cơ sở dữ liệu]
    C -. dùng cấu hình chung .-> H[Configuration]
    A --> I[Thành công: commit khi cần]
    A --> J[Lỗi: rollback]
    I --> K[Đóng phiên]
    J --> K
```

Trong cách dùng MyBatis thuần, `SqlSessionFactory` được tạo sẵn và dùng lại. Mỗi đơn vị công việc mở một `SqlSession` thích hợp, lấy Mapper từ phiên đó, thực hiện thao tác rồi đóng phiên.

| Thành phần | Vai trò | Phạm vi dùng thông thường |
| --- | --- | --- |
| `Configuration` | Thiết lập và siêu dữ liệu của MyBatis | Dùng chung cùng factory |
| `SqlSessionFactory` | Tạo phiên theo cấu hình | Dùng chung, thường tồn tại lâu dài |
| `SqlSession` | API thực thi và trạng thái của một lần làm việc | Ngắn hạn, không chia sẻ đồng thời giữa các luồng |
| Mapper proxy lấy từ phiên | Chuyển phương thức Java thành lời gọi MyBatis | Gắn với phiên đã tạo proxy |
| `Executor` | Điều phối truy vấn, cập nhật, cache cục bộ và batch | Gắn với phiên trong cách dùng thông thường |
| JDBC `Connection` | Kênh giao tiếp với cơ sở dữ liệu | Được quản lý theo phiên/giao dịch và cách tích hợp |

`SqlSession` có thể lấy kết nối khi thực sự cần truy cập cơ sở dữ liệu, tùy cách triển khai và tích hợp. Vì vậy, không nên hiểu mọi lời gọi `openSession()` đều ngay lập tức thực hiện một vòng kết nối mạng.

## 3. Một phiên cung cấp những khả năng nào?

Các nhóm API quan trọng của `SqlSession` gồm:

| Nhóm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Truy vấn | `selectOne`, `selectList`, `selectCursor` | Lấy kết quả theo statement đã đăng ký |
| Thay đổi dữ liệu | `insert`, `update`, `delete` | Gửi thao tác ghi qua MyBatis |
| Mapper | `getMapper(AccountMapper.class)` | Lấy proxy dùng phiên hiện tại |
| Giao dịch | `commit`, `rollback` | Hoàn tất hoặc hủy giao dịch khi phiên do ứng dụng quản lý |
| Batch | `flushStatements` | Đẩy các lệnh batch đang chờ xuống JDBC |
| Cache cục bộ | `clearCache` | Xóa dữ liệu cache cục bộ của phiên |
| Vòng đời | `close` | Kết thúc phiên và giải phóng tài nguyên theo cơ chế tích hợp |

Trong mã nghiệp vụ, dùng Mapper interface thường giúp tên phương thức và kiểu dữ liệu rõ ràng hơn việc rải các chuỗi statement ID. Hai cách vẫn đi qua phiên và cùng chịu các quy tắc vòng đời của phiên đó.

Không nên lấy `Connection` từ phiên rồi tự quản lý commit, rollback hoặc close ở tầng khác khi MyBatis đang quản lý giao dịch. Việc có thể truy cập kết nối không có nghĩa nên chia quyền sở hữu tài nguyên cho nhiều nơi.

## 4. Vòng đời thông thường của một SqlSession

Một vòng đời trong MyBatis thuần gồm:

1. Mở phiên từ factory đã được dựng.
2. Lấy Mapper hoặc gọi trực tiếp API của phiên.
3. Thực hiện các thao tác của đơn vị công việc.
4. Commit khi công việc ghi dữ liệu thành công; rollback khi cần hủy.
5. Đóng phiên trong mọi đường đi, kể cả khi có ngoại lệ.

### 4.1. Ví dụ chỉ đọc

Đoạn mã sau giả định `factory` đã được khởi tạo và `AccountMapper` đã được đăng ký:

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    Account account = mapper.findById(42L);
    return account;
}
```

Ví dụ này dùng một truy vấn thông thường, trả về đối tượng đã được nạp đầy đủ. `try-with-resources` bảo đảm gọi `close()` khi ra khỏi khối lệnh.

Không nhất thiết phải gọi `commit()` sau mọi truy vấn chỉ đọc thông thường. Tuy vậy, truy vấn có khóa như `SELECT ... FOR UPDATE`, truy vấn có tác dụng thay đổi dữ liệu hoặc kết quả được đọc dần cần được thiết kế vòng đời riêng, thay vì áp dụng máy móc mẫu tra cứu đơn giản này.

### 4.2. Ví dụ ghi dữ liệu

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        int changed = mapper.rename(42L, "Tên mới");
        if (changed != 1) {
            throw new IllegalStateException("Không cập nhật được đúng một tài khoản");
        }
        session.commit();
    } catch (RuntimeException failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

`openSession(false)` yêu cầu phiên không dùng auto-commit trong cách mở phiên thuần này. Ví dụ bắt lỗi lúc thực thi hoặc commit, cố gắng rollback rồi truyền lỗi ra ngoài. Nếu rollback cũng lỗi, ngoại lệ ban đầu vẫn được giữ làm nguyên nhân chính.

`close()` bảo đảm kết thúc sử dụng phiên; `commit()` thể hiện quyết định chấp nhận thay đổi. Hai thao tác có vai trò khác nhau và không thay thế cho nhau.

## 5. SqlSession và giao dịch: liên quan nhưng không đồng nhất

Trong cách dùng MyBatis thuần với giao dịch JDBC, một phiên thường cung cấp ranh giới thuận tiện để thực hiện một giao dịch. Tuy nhiên, hai khái niệm không có quan hệ đồng nhất trong mọi tình huống:

- Một phiên có thể chạy nhiều câu SQL trong cùng giao dịch.
- Một phiên auto-commit không gom nhiều thao tác ghi thành một giao dịch nguyên tử.
- Sau commit hoặc rollback, một phiên vẫn có thể tiếp tục được dùng, dù cách tổ chức này dễ làm ranh giới nghiệp vụ khó nhìn hơn.
- Khi Spring quản lý giao dịch, ranh giới giao dịch được xác định bởi cơ chế transaction của Spring và phạm vi được cấu hình.

Một quy ước dễ kiểm soát cho MyBatis thuần là **mỗi đơn vị công việc dùng một phiên ngắn hạn và một giao dịch được kết thúc rõ ràng**.

### 5.1. Mặc định của openSession

Trong cách dùng thông thường của `SqlSessionFactory` mặc định:

```java
SqlSession session = factory.openSession();
```

Phiên được mở với auto-commit tắt. Điều này không đồng nghĩa mọi thay đổi sẽ được commit khi đóng phiên.

Ngược lại:

```java
SqlSession session = factory.openSession(true);
```

Yêu cầu auto-commit cho phiên. Với kết nối JDBC hoạt động ở chế độ này, các câu lệnh được hoàn tất theo quy tắc auto-commit của JDBC và cơ sở dữ liệu. Nếu câu lệnh đầu đã commit, một `rollback()` sau khi câu lệnh thứ hai lỗi không thể thu hồi thay đổi đã được commit trước đó.

Ví dụ chuyển tiền gồm trừ tiền và cộng tiền cần một giao dịch chung. Mở auto-commit để “khỏi quên gọi commit” sẽ phá vỡ yêu cầu nguyên tử của nghiệp vụ đó.

### 5.2. Commit không khẳng định logic nghiệp vụ đúng

Commit thành công cho biết giao dịch đã được chấp nhận theo cơ chế của hệ thống dữ liệu. Nó không chứng minh rằng:

- `WHERE` chọn đúng bản ghi mong muốn.
- Số dòng bị thay đổi đúng như dự kiến.
- Ứng dụng đã kiểm tra đủ điều kiện nghiệp vụ.
- Giao dịch trên cơ sở dữ liệu khác cũng thành công.
- Email hoặc thông báo gửi ra ngoài được đồng bộ với dữ liệu.

Ứng dụng vẫn cần kiểm tra số dòng cập nhật, điều kiện cạnh tranh và các bất biến của dữ liệu.

### 5.3. Lỗi khi commit có thể để lại kết quả chưa xác định

Nếu lỗi xảy ra do mất kết nối đúng lúc commit, phía ứng dụng có thể chưa biết cơ sở dữ liệu đã commit hay chưa. Gọi rollback là bước dọn dẹp hợp lý khi kết nối còn cho phép, nhưng không phải bằng chứng chắc chắn rằng giao dịch trước đó chưa được ghi nhận.

Với nghiệp vụ cần retry như chuyển tiền hoặc tạo đơn, thiết kế phải có định danh nghiệp vụ và cơ chế chống thực hiện lặp phù hợp. Không tự chạy lại toàn bộ công việc chỉ vì nhận một lỗi kết nối mà chưa xác định được tính an toàn của retry.

## 6. Ví dụ đầy đủ: chuyển tiền trong một đơn vị công việc

### 6.1. Yêu cầu nghiệp vụ và giả định

Cần chuyển một khoản tiền dương từ tài khoản nguồn sang tài khoản đích:

- Hai tài khoản phải khác nhau và cùng tồn tại.
- Tài khoản nguồn phải đủ số dư.
- Trừ tiền và cộng tiền phải cùng thành công hoặc cùng bị hủy.
- Các giao dịch cạnh tranh phải được xử lý để tránh cùng sử dụng một số dư cũ.

Ví dụ dùng PostgreSQL và giả định `SqlSessionFactory` đã được cấu hình với `DataSource`, transaction factory JDBC và Mapper bên dưới. Bài học tập trung vào ranh giới phiên; đây chưa phải toàn bộ thiết kế của một hệ thống thanh toán.

Schema tối giản:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL,
    CONSTRAINT account_balance_non_negative CHECK (balance >= 0)
);

INSERT INTO account (id, balance)
VALUES (1, 1000.00), (2, 200.00);
```

### 6.2. Mapper interface

```java
package com.example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface AccountTransferMapper {
    BigDecimal lockBalance(@Param("id") long id);

    int debit(
        @Param("id") long id,
        @Param("amount") BigDecimal amount
    );

    int credit(
        @Param("id") long id,
        @Param("amount") BigDecimal amount
    );
}
```

XML Mapper, được ứng dụng đăng ký khi dựng factory:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.AccountTransferMapper">
  <select id="lockBalance" resultType="java.math.BigDecimal">
    SELECT balance
    FROM account
    WHERE id = #{id}
    FOR UPDATE
  </select>

  <update id="debit">
    UPDATE account
    SET balance = balance - #{amount}
    WHERE id = #{id}
      AND balance &gt;= #{amount}
  </update>

  <update id="credit">
    UPDATE account
    SET balance = balance + #{amount}
    WHERE id = #{id}
  </update>
</mapper>
```

`FOR UPDATE` giữ khóa hàng theo giao dịch của PostgreSQL. Nếu dùng hệ quản trị khác, phải chọn cơ chế khóa và kiểm tra cú pháp tương ứng. Cột `balance` là `NOT NULL`, nên kết quả `null` từ `lockBalance` có thể được dùng trong ví dụ để nhận biết không có hàng tương ứng.

### 6.3. Service sở hữu phiên và quyết định commit

```java
package com.example.service;

import java.math.BigDecimal;
import java.util.Objects;
import com.example.persistence.AccountTransferMapper;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class TransferService {
    private final SqlSessionFactory factory;

    public TransferService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void transfer(long fromId, long toId, BigDecimal amount) {
        Objects.requireNonNull(amount, "amount");
        if (fromId == toId) {
            throw new IllegalArgumentException("Hai tài khoản phải khác nhau");
        }
        if (amount.signum() <= 0
                || amount.stripTrailingZeros().scale() > 2) {
            throw new IllegalArgumentException("Số tiền phải dương, tối đa hai chữ số thập phân");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                AccountTransferMapper mapper =
                    session.getMapper(AccountTransferMapper.class);

                long firstId = Math.min(fromId, toId);
                long secondId = Math.max(fromId, toId);
                BigDecimal firstBalance = mapper.lockBalance(firstId);
                BigDecimal secondBalance = mapper.lockBalance(secondId);

                if (firstBalance == null || secondBalance == null) {
                    throw new IllegalStateException("Không tìm thấy đủ hai tài khoản");
                }

                BigDecimal sourceBalance =
                    fromId == firstId ? firstBalance : secondBalance;
                if (sourceBalance.compareTo(amount) < 0) {
                    throw new IllegalStateException("Số dư không đủ");
                }

                if (mapper.debit(fromId, amount) != 1) {
                    throw new IllegalStateException("Trừ tiền không thành công");
                }
                if (mapper.credit(toId, amount) != 1) {
                    throw new IllegalStateException("Cộng tiền không thành công");
                }

                session.commit();
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Service cố ý dùng `ExecutorType.SIMPLE` để số dòng trả về sau từng lệnh cập nhật có ý nghĩa trực tiếp trong đoạn kiểm tra này. Không chuyển sang `BATCH` rồi giữ nguyên cách diễn giải giá trị trả về của từng lần gọi Mapper.

Hai hàng được khóa theo thứ tự ID tăng dần. Nếu các luồng đều tuân thủ cùng thứ tự, cách này giảm nguy cơ deadlock do khóa hai tài khoản theo chiều ngược nhau. Nó không loại bỏ mọi deadlock của cả hệ thống, vì còn có thể tồn tại các giao dịch và tài nguyên khác.

Để luồng khóa này không bị thay thế bởi một kết quả cache cấp hai trước đó, Mapper giao dịch này không khai báo `<cache>` hoặc `<cache-ref>` trong ví dụ. Nếu áp dụng cache trong ứng dụng thật, các truy vấn dùng để khóa và quyết định cập nhật cần được xem xét riêng.

### 6.4. Điều gì xảy ra trên hai đường đi?

Khi chuyển `100.00` từ tài khoản `1` sang `2` thành công, số dư thành `900.00` và `300.00` sau commit.

Nếu lệnh cộng tiền thất bại sau khi lệnh trừ tiền đã chạy, ngoại lệ đi tới nhánh rollback. Với giao dịch JDBC và các bảng hỗ trợ giao dịch như trong giả định, cả thay đổi trừ tiền chưa commit cũng bị hủy.

Điểm tạo nên tính nguyên tử không phải hai phương thức Java nằm cạnh nhau. Cả hai Mapper call phải sử dụng phiên và giao dịch chung, sau đó chỉ commit khi toàn bộ đơn vị công việc thành công.

## 7. Đặt ranh giới phiên ở tầng nào?

Với MyBatis thuần, tầng điều phối nghiệp vụ thường phù hợp để sở hữu phiên vì tầng này biết một công việc bao gồm những thao tác nào.

Một cách tổ chức là:

```text
Service mở phiên
  ├─ Mapper tài khoản dùng phiên đó
  ├─ Mapper lịch sử dùng phiên đó
  └─ Service quyết định commit hoặc rollback
Service đóng phiên
```

Không nhất thiết mỗi Mapper phải có một phiên riêng. Có thể lấy nhiều Mapper từ cùng `SqlSession` để chúng cùng tham gia một giao dịch.

### Cách tổ chức làm vỡ tính nguyên tử

```java
void debitInOwnSession(long id, BigDecimal amount) {
    try (SqlSession session = factory.openSession(true)) {
        session.getMapper(AccountTransferMapper.class).debit(id, amount);
    }
}

void creditInOwnSession(long id, BigDecimal amount) {
    try (SqlSession session = factory.openSession(true)) {
        session.getMapper(AccountTransferMapper.class).credit(id, amount);
    }
}
```

Nếu một service gọi hai hàm này liên tiếp, tiền có thể bị trừ và commit trước khi bước cộng tiền thất bại. Hai hàm cùng nằm trong một request HTTP không khiến chúng tự động dùng chung giao dịch.

Một cách tổ chức khác cũng cần tránh là helper tự gọi `commit()` trên phiên mà service truyền xuống. Helper đó có thể chấp nhận cả những thay đổi khác trong cùng phiên trước khi service hoàn tất nghiệp vụ. Quyền quyết định commit nên thuộc nơi sở hữu đơn vị công việc.

## 8. SqlSession không an toàn để dùng chung giữa các luồng

Một `SqlSession` thông thường chứa trạng thái liên quan đến executor, giao dịch, cache cục bộ và tài nguyên JDBC. Không đặt một phiên như vậy vào biến `static`, singleton service hoặc HTTP session để tái sử dụng đồng thời.

```java
// Mẫu sai: nhiều request có thể cùng dùng một phiên mutable.
final class UnsafeAccountRepository {
    private final SqlSession sharedSession;

    UnsafeAccountRepository(SqlSessionFactory factory) {
        this.sharedSession = factory.openSession();
    }
}
```

Các hậu quả có thể gặp:

- Một request commit hoặc rollback công việc của request khác.
- Một luồng đóng phiên khi luồng khác còn đang đọc kết quả.
- Trạng thái batch hoặc cache cục bộ bị sử dụng sai phạm vi.
- Tài nguyên JDBC bị giữ quá lâu hoặc bị truy cập đồng thời ngoài thiết kế.

Dùng chung `SqlSessionFactory`; mở phiên ngắn hạn cho công việc thích hợp. Quy tắc này cũng áp dụng cho Mapper proxy lấy trực tiếp từ `session.getMapper`: proxy đó gắn với phiên, nên không giữ lại để dùng sau khi phiên đóng hoặc chia sẻ tùy ý giữa các luồng.

Một công việc bất đồng bộ chạy ở luồng khác cần xác lập phạm vi phiên và giao dịch của chính nó. Việc truyền cùng một object Mapper hoặc `SqlSession` sang `CompletableFuture` không tự mang theo giao dịch một cách an toàn.

## 9. Cache cục bộ ảnh hưởng “một lần làm việc” như thế nào?

Với phạm vi local cache `SESSION`, MyBatis có thể tái sử dụng kết quả truy vấn trong cùng phiên khi các điều kiện của khóa cache phù hợp. Cache cục bộ không đơn giản chỉ được định danh bằng tên phương thức Java; nó liên quan statement, SQL, tham số và các thông tin thực thi cần thiết.

Ví dụ khái niệm:

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    Account first = mapper.findById(42L);
    Account second = mapper.findById(42L);
}
```

Trong điều kiện thích hợp, lần thứ hai có thể được phục vụ từ local cache thay vì gửi thêm truy vấn xuống cơ sở dữ liệu. Vì vậy:

- Mở một phiên quá lâu có thể làm ứng dụng sử dụng lại kết quả cũ hơn mong muốn.
- Các đối tượng kết quả có thể được dùng lại trong phạm vi cache; sửa chúng có thể ảnh hưởng lần đọc sau trong cùng phiên.
- Việc gọi lại Mapper không luôn đồng nghĩa đã đọc lại dữ liệu mới từ cơ sở dữ liệu.

Các thao tác cập nhật thông thường, commit, rollback và close có cơ chế làm sạch local cache theo vòng đời MyBatis. Có thể chủ động gọi `session.clearCache()` khi cần xóa cache cục bộ hoặc chọn `localCacheScope=STATEMENT` nếu phù hợp với thiết kế.

Tuy nhiên, xóa cache không thay đổi mức cô lập giao dịch. Sau khi xóa local cache và gửi SQL thật, cơ sở dữ liệu vẫn có thể trả dữ liệu theo snapshot của giao dịch hiện tại. Muốn hiểu tính mới của dữ liệu, phải xem đồng thời cache và isolation của cơ sở dữ liệu.

## 10. Ranh giới phiên với cursor và lazy loading

### 10.1. Cursor cần tài nguyên còn sống

Cursor cho phép ứng dụng duyệt kết quả dần thay vì tạo toàn bộ danh sách ngay lập tức. Điều đó khiến thời điểm kết thúc xử lý dữ liệu gắn chặt với vòng đời phiên và JDBC resources.

Giả định Mapper khai báo:

```java
Cursor<Account> scanAll();
```

Mẫu sử dụng trong MyBatis thuần:

```java
try (SqlSession session = factory.openSession();
     Cursor<Account> cursor = session
         .getMapper(AccountMapper.class)
         .scanAll()) {
    for (Account account : cursor) {
        consume(account);
    }
}
```

`Cursor` thuộc `org.apache.ibatis.cursor.Cursor`. `scanAll` phải có SQL và ánh xạ phù hợp; `consume` là xử lý của ứng dụng. Cấu trúc `try-with-resources` đóng cursor trước rồi mới đóng session.

Không trả một cursor từ helper đã đóng phiên rồi mong tầng gọi tiếp tục đọc bình thường. Nếu cần truyền dữ liệu qua nhiều tầng, thiết kế phải chỉ rõ tầng nào sở hữu cursor, phiên và thời điểm đóng tài nguyên.

Cursor cũng không tự bảo đảm driver chỉ giữ lượng bộ nhớ nhỏ trong mọi cấu hình. Fetch size, chế độ driver và cách xử lý kết quả vẫn cần được kiểm tra khi làm việc với tập dữ liệu lớn.

### 10.2. Lazy loading làm việc đọc dữ liệu xảy ra muộn

Nếu đối tượng kết quả có thuộc tính tải lười, một lần gọi getter sau đó có thể dẫn tới truy vấn bổ sung. Hành vi sau khi phiên gốc đóng phụ thuộc cấu hình và cơ chế lazy loading; không nên xem nó là việc tiếp tục giao dịch ban đầu.

Để ranh giới rõ ràng, có thể nạp đủ dữ liệu cần dùng và chuyển sang DTO trước khi kết thúc đơn vị công việc. Cách này giúp tầng hiển thị hoặc tuần tự hóa JSON không bất ngờ phát sinh SQL ngoài phạm vi mà service dự kiến.

## 11. Batch: flush, commit và close là ba việc khác nhau

Với executor `BATCH`, nhiều thao tác ghi có thể được giữ lại để thực thi theo lô:

```java
try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
    try {
        ImportMapper mapper = session.getMapper(ImportMapper.class);
        for (ImportRow row : rows) {
            mapper.insert(row);
        }

        session.flushStatements();
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`ImportMapper`, `ImportRow` và `rows` đại diện các thành phần của tác vụ nhập dữ liệu. Đoạn mã minh họa vòng đời, không định nghĩa toàn bộ bài toán nhập.

- **Flush** gửi các lệnh đang chờ xuống JDBC và có thể làm lộ lỗi thực thi batch. Nó không đồng nghĩa chấp nhận giao dịch.
- **Commit** chấp nhận thay đổi của giao dịch và cũng xử lý những công việc batch cần thiết trong luồng thực thi của MyBatis.
- **Close** kết thúc việc sử dụng phiên; không dùng nó để thay một quyết định commit rõ ràng.

Giá trị trả về ngay từ từng lần gọi `insert` hoặc `update` với batch không được diễn giải như số dòng cuối cùng đã cập nhật. Muốn kiểm tra kết quả batch cần xem thông tin sau khi batch được thực thi và hiểu giới hạn mà JDBC driver cung cấp.

Một truy vấn xen giữa các cập nhật batch có thể khiến MyBatis flush các lệnh đang chờ. Vì vậy, không suy ra thời điểm SQL đến cơ sở dữ liệu chỉ dựa trên vị trí gọi `commit()`.

Với dữ liệu lớn, cần chọn kích thước mỗi đơn vị công việc theo bộ nhớ, thời gian giữ khóa và khả năng phục hồi. Nếu commit sau mỗi phần, toàn bộ tệp nhập không còn là một giao dịch nguyên tử duy nhất; nghiệp vụ phải chấp nhận và theo dõi trạng thái từng phần.

## 12. Khi Spring quản lý phiên và giao dịch

Trong tích hợp MyBatis–Spring, ứng dụng thường inject Mapper do framework tạo và dùng `SqlSessionTemplate` bên dưới. Service không tự mở một phiên cho mỗi phương thức Mapper bằng mã thuần như các ví dụ trước.

`SqlSessionTemplate` là lớp cung cấp truy cập phiên theo cơ chế tích hợp Spring, được thiết kế để dùng chung an toàn. Nó khác với một `DefaultSqlSession` cụ thể chứa trạng thái mà ứng dụng tự mở.

Ví dụ khái niệm:

```java
@Service
public class OrderService {
    private final OrderMapper orderMapper;
    private final OrderLineMapper orderLineMapper;

    public OrderService(
            OrderMapper orderMapper,
            OrderLineMapper orderLineMapper) {
        this.orderMapper = orderMapper;
        this.orderLineMapper = orderLineMapper;
    }

    @Transactional
    public void create(Order order, List<OrderLine> lines) {
        orderMapper.insert(order);
        for (OrderLine line : lines) {
            orderLineMapper.insert(line);
        }
    }
}
```

Để hai Mapper cùng tham gia giao dịch, phải cấu hình đúng factory, data source và transaction manager tương ứng. Annotation không tự gom tùy ý mọi kết nối của mọi nguồn dữ liệu thành một giao dịch chung.

Trong cách tích hợp này:

- Đặt ranh giới giao dịch ở phương thức service phù hợp và để lời gọi đi qua cơ chế proxy giao dịch của Spring.
- Không tự gọi `commit`, `rollback` hoặc `close` trên `SqlSessionTemplate`.
- Không trộn một phiên tự mở bằng `factory.openSession()` vào giữa luồng Mapper do Spring quản lý rồi cho rằng tất cả cùng được rollback.
- Kiểm tra quy tắc rollback cho loại ngoại lệ thực tế. Mặc định phổ biến của Spring phân biệt ngoại lệ unchecked và checked; nếu cần rollback với checked exception, phải cấu hình tương ứng.

Cùng nằm trong một phương thức Java chưa đủ chứng minh có giao dịch Spring đang hoạt động. Cần chú ý cách gọi phương thức, cấu hình proxy, transaction manager và các trường hợp tự gọi nội bộ trong cùng đối tượng.

## 13. Các lỗi thiết kế thường gặp

| Tình huống | Hệ quả | Cách tổ chức phù hợp |
| --- | --- | --- |
| Lưu `SqlSession` thuần vào singleton | Nhiều request trộn trạng thái và giao dịch | Dùng chung factory, tạo phiên theo đơn vị công việc |
| Mỗi Mapper tự mở phiên riêng | Các thay đổi liên quan khó cùng rollback | Service điều phối phiên chung hoặc dùng transaction Spring |
| Chỉ gọi `close()` sau ghi | Không thể hiện quyết định chấp nhận thay đổi | Commit rõ ràng khi thành công trong MyBatis thuần |
| Dùng auto-commit cho nghiệp vụ nhiều bước | Bước đầu đã lưu dù bước sau thất bại | Dùng giao dịch chung và commit ở cuối |
| Helper tự commit phiên của caller | Chấp nhận sớm cả thay đổi ngoài phạm vi helper | Chỉ chủ sở hữu đơn vị công việc quyết định commit |
| Giữ Mapper từ phiên đã đóng | Gọi vào phiên không còn hợp lệ | Lấy Mapper trong vòng đời phiên đang dùng |
| Trả cursor ra ngoài sau khi đóng phiên | Không đọc tiếp được dữ liệu như mong muốn | Giữ phạm vi đọc nằm trong phạm vi tài nguyên |
| Chờ gọi mạng trong lúc giữ giao dịch | Giữ kết nối, khóa và tài nguyên lâu | Thiết kế ranh giới để giảm thời gian giữ giao dịch |
| Bắt lỗi, ghi log rồi vẫn commit | Ghi nhận trạng thái nghiệp vụ dở dang | Hủy công việc và truyền lỗi phù hợp |
| Mở một phiên cho toàn bộ tệp nhập rất lớn | Bộ nhớ và khóa tồn tại lâu | Chọn phần xử lý có ranh giới và khả năng phục hồi rõ ràng |

Gửi email hay gọi một dịch vụ ngoài không được JDBC rollback tự động. Với yêu cầu đồng bộ dữ liệu và thông báo, cần thiết kế cơ chế như outbox hoặc điều phối phù hợp, thay vì chỉ đặt lời gọi mạng vào cùng khối `try`.

## 14. Kiểm tra ranh giới phiên và giao dịch

Kiểm tra cấu hình và số lần gọi Mapper chưa đủ chứng minh giao dịch hoạt động. Với ví dụ chuyển tiền, cần kiểm tra trên cơ sở dữ liệu thực hoặc môi trường tích hợp có hành vi giao dịch phù hợp.

Các tình huống có giá trị gồm:

1. **Thành công:** số dư nguồn giảm, số dư đích tăng và tổng hai số dư giữ nguyên sau commit.
2. **Nguồn không đủ tiền:** nghiệp vụ thất bại và cả hai số dư giữ nguyên.
3. **Đích không tồn tại:** không có thay đổi nào được commit.
4. **Lỗi sau bước trừ tiền:** tạo lỗi có kiểm soát trước hoặc trong bước cộng tiền, rồi xác nhận số dư nguồn không bị mất tiền sau rollback.
5. **Hai giao dịch cạnh tranh:** dùng hai phiên và hai kết nối riêng để quan sát khóa và tính nhất quán, thay vì dùng lại cùng một phiên.
6. **Giải phóng tài nguyên:** lặp lại các đường thành công và lỗi, kiểm tra pool không mất dần kết nối khả dụng.

Sau khi đơn vị công việc kết thúc, nên dùng một phiên mới để đọc dữ liệu xác minh. Việc đọc lại ngay trong cùng phiên có thể chịu ảnh hưởng của local cache và không thể hiện góc nhìn của một giao dịch khác.

Nếu kiểm thử tích hợp chạy bên trong một giao dịch do framework kiểm thử tạo sẵn, cần hiểu giao dịch đó có thể che khuất thời điểm commit thật. Chọn phạm vi kiểm thử sao cho có thể quan sát ranh giới mà ứng dụng cần chứng minh.

## 15. Bài tập tự kiểm tra

### Bài tập 1: Tìm chủ sở hữu commit

Một service mở phiên, truyền Mapper cho hai helper. Helper thứ nhất cập nhật tài khoản và commit, helper thứ hai ghi lịch sử rồi thất bại. Thiết kế hiện tại có bảo đảm cập nhật tài khoản và ghi lịch sử cùng bị hủy không?

**Gợi ý:** không. Commit trong helper thứ nhất đã kết thúc giao dịch cho các thay đổi trước đó. Chuyển quyết định commit về service sau khi cả hai helper thành công.

### Bài tập 2: Phân biệt trạng thái dùng chung

Trong một ứng dụng có factory dùng chung, hãy xác định có thể dùng chung thành phần nào giữa nhiều request: `SqlSessionFactory`, một `SqlSession` tự mở, Mapper lấy từ phiên tự mở, Mapper do MyBatis–Spring inject.

**Gợi ý:** factory được dùng chung; phiên tự mở và Mapper gắn với phiên đó không chia sẻ đồng thời. Mapper do tích hợp Spring quản lý có vòng đời và cơ chế lấy phiên riêng, nên không áp dụng kết luận về Mapper của phiên thuần một cách máy móc.

### Bài tập 3: Giải thích kết quả đọc lại

Trong cùng một phiên, gọi `findById` hai lần với cùng tham số và thấy cơ sở dữ liệu chỉ nhận một truy vấn. Có thể kết luận hệ quản trị đã bỏ qua truy vấn thứ hai không?

**Gợi ý:** chưa thể kết luận như vậy. MyBatis có thể trả kết quả từ local cache. Cần quan sát ở tầng MyBatis, kiểm tra phạm vi cache và xác định có SQL thật được gửi hay không.

### Bài tập 4: Chia phần dữ liệu nhập

Một tác vụ nhập một triệu bản ghi commit sau mỗi một nghìn bản ghi. Nếu phần thứ sáu thất bại, năm phần trước có tự bị rollback theo không?

**Gợi ý:** không. Các phần đã commit là các giao dịch hoàn tất. Thiết kế cần định danh phần, theo dõi trạng thái và quy tắc chạy lại để xử lý phần còn lại an toàn.

## 16. Những điểm cần ghi nhớ

`SqlSession` xác lập phạm vi thực thi SQL và trạng thái liên quan cho một lần làm việc với MyBatis. Phiên thường ngắn hạn, không dùng chung đồng thời giữa các luồng và phải được đóng sau khi kết thúc công việc.

Với MyBatis thuần, nơi điều phối nghiệp vụ thường mở phiên, dùng các Mapper cần thiết, commit khi toàn bộ công việc thành công và rollback khi thất bại. Với MyBatis–Spring, giữ ranh giới nghiệp vụ rõ ràng nhưng để cơ chế giao dịch và quản lý phiên của Spring thực hiện quyền sở hữu tài nguyên.

Cache, cursor, lazy loading và batch đều có quan hệ với vòng đời phiên. Hiểu các quan hệ đó giúp tránh dữ liệu cũ, tài nguyên bị giữ lâu và những thao tác tưởng như cùng một công việc nhưng thực chất đã bị tách thành nhiều giao dịch.