# Thiết lập môi trường Spark cục bộ và cluster

Một môi trường Spark sẵn sàng khi chương trình có thể khởi động driver, nhận tài nguyên executor, chạy được tác vụ Python và JVM, đọc/ghi đúng nơi lưu trữ và để lại bằng chứng thực thi. Việc import được `pyspark` hoặc mở được một trang UI mới xác nhận một phần của chuỗi đó.

Bài học xây dựng lộ trình từ local mode đến Spark Standalone, sau đó chỉ ra các điều kiện khi chuyển sang nhiều máy, YARN hoặc Kubernetes. Mục đích là có môi trường thực hành biến đổi dữ liệu cho kho dữ liệu, lakehouse và các luồng DataOps với kết quả có thể đối chiếu.

Các lệnh dưới đây là hướng dẫn để người học thực hiện. Bài chưa khẳng định đã cài đặt phần mềm, khởi động cluster hoặc đo kết quả ở một máy cụ thể.

Sau bài học, người học có thể:

- Chọn một bộ Spark, Java và Python tương thích, ghi rõ cách cài và phiên bản.
- Chạy cùng một ứng dụng ở local mode và trên Standalone theo client deploy mode.
- Kiểm tra riêng tài nguyên, Python worker, lưu trữ và log.
- Phân biệt lỗi môi trường với lỗi xử lý dữ liệu.
- Xác định phần cần chuẩn bị thêm trước khi dùng cluster nhiều máy.

## 1. Phân biệt local mode, cluster manager và deploy mode

Ba câu hỏi khác nhau cần được trả lời:

| Câu hỏi | Cấu hình/khái niệm | Ví dụ |
|---|---|---|
| Spark xin tài nguyên ở đâu? | Master/cluster manager | local[2], Standalone, YARN, Kubernetes |
| Driver chạy ở đâu? | Deploy mode | client hoặc cluster tùy hệ quản lý |
| Chương trình kết nối bằng giao diện nào? | Kiểu client/API | PySpark cổ điển hoặc Spark Connect |

`local[2]` chạy trên một máy với hai luồng xử lý cục bộ. Nó không tạo hai worker node và không yêu cầu một Standalone master.

Trong Standalone, master quản lý việc cấp tài nguyên qua các worker. Driver điều phối ứng dụng; executor chạy task. Master không phải tên khác của driver.

```mermaid
flowchart LR
    C[spark-submit] --> D[Driver của ứng dụng]
    D --> M[Standalone master]
    M --> W1[Worker 1]
    M --> W2[Worker 2]
    W1 --> E1[Executor ứng dụng]
    W2 --> E2[Executor ứng dụng]
    D <--> E1
    D <--> E2
    E1 <--> S[Lưu trữ dùng chung]
    E2 <--> S
```

Với client mode, driver sống trong tiến trình phía máy submit. Máy submit phải giữ kết nối và có thể được executor liên lạc tới. Với cluster mode, hệ quản lý đặt driver vào tài nguyên của cluster theo khả năng hỗ trợ của nó.

**Standalone của nhánh Spark dùng trong bài không hỗ trợ cluster deploy mode cho ứng dụng Python.** Vì vậy lab Python dùng Standalone với `--deploy-mode client`. Không đổi cờ thành cluster chỉ vì đang chạy trên nhiều máy. [Cách submit và giới hạn deploy mode](https://spark.apache.org/docs/3.5.10/submitting-applications.html).

Spark Connect là kiến trúc client/server riêng, dùng địa chỉ và tập API tương ứng. Không đặt URL `sc://...` vào ví dụ `--master spark://...` của Standalone hoặc kỳ vọng mọi API SparkContext hoạt động như nhau.

## 2. Chốt bộ phiên bản và phạm vi của lab

Bài dùng một bộ tham chiếu cố định:

| Thành phần | Lựa chọn cho lab |
|---|---|
| Hệ điều hành thực hành chính | Ubuntu 22.04 LTS, máy/VM riêng; WSL2 có thể dùng cho phần một máy |
| Spark | 3.5.10 |
| Gói nhị phân | spark-3.5.10-bin-hadoop3.tgz, nhánh Scala mặc định của gói |
| Java | OpenJDK 17 |
| Python | Python 3.10 trong virtual environment |
| API | PySpark cổ điển |
| Cluster thực hành đầu tiên | Standalone một master và một worker trên cùng máy |
| Lưu trữ bước đầu | File cục bộ với đường dẫn tuyệt đối trên cùng máy |

Spark 3.5.10 công bố hỗ trợ Java 8/11/17 và Python 3.8 trở lên; khi dùng Scala phải khớp nhánh Scala của bản Spark. Lab chọn một bộ cụ thể để giảm số biến thay đổi. [Yêu cầu của Spark 3.5.10](https://spark.apache.org/docs/3.5.10/).

Đây không phải hướng dẫn lấy phiên bản “mới nhất” bằng lệnh không ghim. Trang tải chính thức có nhiều dòng phát hành; Spark 4 dùng nhánh Scala khác Spark 3 mặc định. Chọn runtime theo nền tảng cần dùng và đọc tài liệu cùng phiên bản. [Trang tải Apache Spark](https://spark.apache.org/downloads.html).

Bài không tự dựng YARN hoặc Kubernetes từ đầu. Hai hệ quản lý này cần hạ tầng và quyền quản trị riêng; các mục cuối cung cấp bản đồ chuẩn bị và mẫu submit cho một môi trường đã được cấp.

Nếu dùng Windows, có thể thực hiện lộ trình Bash bên dưới **trong Ubuntu WSL2 hoặc VM Linux**, từ đó giữ Java, Python, Spark và đường dẫn trong cùng môi trường Linux. Không chạy một nửa lệnh trong PowerShell rồi dùng đường dẫn Windows cho executor Linux. Tên Bash ở mỗi code block là một phần của ngữ cảnh thực thi.

## 3. Kiểm tra tài nguyên và tạo workspace riêng

Lab cần còn đủ tài nguyên cho hệ điều hành, driver, master, worker daemon, executor JVM và Python worker. Bộ nhớ executor ghi trong Spark không phải toàn bộ RAM mà tất cả tiến trình sẽ dùng.

Mốc thực hành gợi ý: máy có khoảng 8 GiB RAM hoặc hơn, còn ít nhất hai CPU logic và vài GiB đĩa trống. Đây là mức để bố trí lab nhỏ, không phải bảo đảm mọi laptop hoặc cấu hình VM sẽ chạy được.

Trong terminal Ubuntu:

```bash
uname -a
getconf _NPROCESSORS_ONLN
free -h
df -h .
```

Chọn một thư mục lab thuộc quyền của người học, ví dụ tạo workspace bên dưới thư mục hiện tại:

```bash
mkdir -p work/spark-env-lab
cd work/spark-env-lab
export SPARK_LAB_ROOT="$(pwd -P)"

mkdir -p downloads runtime apps data runs scratch logs events pids
printf 'SPARK_LAB_ROOT=%s\n' "$SPARK_LAB_ROOT"
```

Các lệnh tiếp theo coi `SPARK_LAB_ROOT` là gốc tuyệt đối của lab. Nếu mở terminal khác, đặt lại biến này trỏ đến đúng thư mục đã tạo. Không suy rằng một biến export ở terminal A tự có trong terminal B.

Đặt chương trình, dữ liệu thử và scratch trong workspace để có thể kiểm tra quyền sở hữu trước khi dọn. Không dùng thư mục production hoặc đường dẫn có dữ liệu chưa xác định.

## 4. Cài Java và Python trong Ubuntu

Phần này dành cho một Ubuntu lab do người học được phép cài gói. Nếu máy đã được quản lý tập trung, dùng các runtime đã được cấp đúng phiên bản thay cho thay cấu hình toàn hệ thống.

```bash
sudo apt-get update
sudo apt-get install -y openjdk-17-jdk python3.10 python3.10-venv curl ca-certificates
```

Kiểm tra:

```bash
java -version
python3.10 --version
command -v java
command -v python3.10
```

Nếu `java` đang trỏ đến một phiên bản khác do máy có nhiều JDK, xác định đường dẫn JDK 17 thực tế đã được cài. Trong lab chỉ có Java 17 đang được chọn, có thể suy thư mục JDK từ binary:

```bash
export JAVA_HOME="$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")"
"$JAVA_HOME/bin/java" -version
```

Chỉ tiếp tục khi kết quả đúng JDK 17. Không ghi một đường dẫn `JAVA_HOME` mẫu có kiến trúc CPU khác rồi mặc định nó tồn tại.

Tạo virtual environment riêng, dừng nếu đường dẫn đã có nội dung chưa được xác định:

```bash
test ! -e "$SPARK_LAB_ROOT/.venv" || {
    printf 'Thu muc .venv da ton tai; kiem tra truoc khi tai su dung.\n' >&2
    exit 1
}

python3.10 -m venv "$SPARK_LAB_ROOT/.venv"
source "$SPARK_LAB_ROOT/.venv/bin/activate"

python --version
python -c 'import sys; print(sys.executable)'
```

Đường dẫn Python này sẽ dùng cho driver và worker của lab một máy. Chưa cần cài `pyspark` bằng pip vì lộ trình chính dùng toàn bộ gói nhị phân Spark cùng công cụ `spark-submit`.

Không trộn một lệnh spark-submit từ gói Spark A với thư viện PySpark phiên bản B trong môi trường Python. Nếu chọn lộ trình pip riêng cho local mode, phải ghim phiên bản và kiểm tra lệnh nào thực sự được gọi; phần cluster của bài vẫn cần runtime đồng nhất trên các node.

## 5. Tải và kiểm tra gói Spark cố định

Tải gói Spark và checksum từ nơi phát hành chính thức:

```bash
cd "$SPARK_LAB_ROOT/downloads"

curl --fail --location --remote-name   https://downloads.apache.org/spark/spark-3.5.10/spark-3.5.10-bin-hadoop3.tgz

curl --fail --location --remote-name   https://downloads.apache.org/spark/spark-3.5.10/spark-3.5.10-bin-hadoop3.tgz.sha512

sha512sum --check spark-3.5.10-bin-hadoop3.tgz.sha512
```

Chỉ giải nén khi checksum đạt. Nếu bản phát hành đã chuyển khỏi máy chủ tải hiện hành, tìm đúng tên gói ở kho lưu trữ Apache qua trang tải; không đổi tùy tiện sang phiên bản khác rồi giữ nguyên các ghi chú phiên bản của lab. [Thư mục gói Spark 3.5.10](https://downloads.apache.org/spark/spark-3.5.10/).

Checksum giúp phát hiện nội dung khác với checksum được cung cấp; quy trình xác minh phát hành của tổ chức có thể yêu cầu thêm chữ ký và nguồn khóa đáng tin cậy. Không coi việc một tệp giải nén được là đủ để xác minh nó đúng gói.

Giải nén vào thư mục runtime mới:

```bash
export SPARK_PACKAGE_DIR="$SPARK_LAB_ROOT/runtime/spark-3.5.10-bin-hadoop3"

test ! -e "$SPARK_PACKAGE_DIR" || {
    printf 'Runtime dich da ton tai; khong ghi de.\n' >&2
    exit 1
}

tar -xzf "$SPARK_LAB_ROOT/downloads/spark-3.5.10-bin-hadoop3.tgz"   -C "$SPARK_LAB_ROOT/runtime"

export SPARK_HOME="$SPARK_PACKAGE_DIR"
export PATH="$SPARK_HOME/bin:$PATH"
export PYSPARK_PYTHON="$SPARK_LAB_ROOT/.venv/bin/python"
export PYSPARK_DRIVER_PYTHON="$SPARK_LAB_ROOT/.venv/bin/python"

cd "$SPARK_LAB_ROOT"
"$SPARK_HOME/bin/spark-submit" --version
```

Cụm từ `bin-hadoop3` chỉ gói client libraries đi kèm; nó không tự cài một HDFS cluster hoặc một YARN ResourceManager trên máy.

Kiểm tra nguồn lệnh:

```bash
command -v spark-submit
printf 'SPARK_HOME=%s\nJAVA_HOME=%s\n' "$SPARK_HOME" "$JAVA_HOME"
printf 'PYSPARK_PYTHON=%s\n' "$PYSPARK_PYTHON"
```

Trong các lệnh quan trọng, bài gọi đường dẫn `"$SPARK_HOME/bin/spark-submit"` rõ ràng để tránh một executable khác được tìm trước trên PATH.

## 6. Chương trình kiểm tra: Python worker, Spark SQL và tổng độc lập

Tạo file `apps/environment_probe.py` bằng editor, mã hóa UTF-8:

```python
import argparse
import json
import os
import platform
import socket
import sys

from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def inspect_partition(index, values):
    data = list(values)
    yield {
        "partition_id": index,
        "host": socket.gethostname(),
        "pid": os.getpid(),
        "python": platform.python_version(),
        "executable": sys.executable,
        "rows": len(data),
        "sum": sum(data),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-master", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output-uri")
    args = parser.parse_args()

    spark = SparkSession.builder.appName(
        "environment-probe-" + args.run_id
    ).getOrCreate()

    try:
        sc = spark.sparkContext
        if spark.version != "3.5.10":
            raise RuntimeError("Unexpected Spark version: " + spark.version)
        if sc.master != args.expected_master:
            raise RuntimeError("Unexpected master: " + sc.master)
        if sys.version_info[:2] != (3, 10):
            raise RuntimeError("Driver must use Python 3.10 for this lab")

        context = {
            "run_id": args.run_id,
            "spark_version": spark.version,
            "master": sc.master,
            "application_id": sc.applicationId,
            "driver_host": socket.gethostname(),
            "driver_pid": os.getpid(),
            "driver_python": platform.python_version(),
            "driver_executable": sys.executable,
            "ui": sc.uiWebUrl,
        }
        print("CONTEXT=" + json.dumps(context, sort_keys=True), flush=True)

        probes = (
            sc.parallelize(list(range(1, 101)), 4)
            .mapPartitionsWithIndex(inspect_partition)
            .collect()
        )
        probes = sorted(probes, key=lambda row: row["partition_id"])

        if len(probes) != 4:
            raise RuntimeError("Expected four partition reports")
        if sum(row["rows"] for row in probes) != 100:
            raise RuntimeError("Unexpected Python-worker row count")
        if sum(row["sum"] for row in probes) != 5050:
            raise RuntimeError("Unexpected Python-worker sum")
        if any(not row["python"].startswith("3.10.") for row in probes):
            raise RuntimeError("Python worker version differs from lab")

        print("WORKERS=" + json.dumps(probes, sort_keys=True), flush=True)

        source = spark.range(1, 101, 1, numPartitions=4)
        stats = source.agg(
            F.count("*").alias("row_count"),
            F.sum("id").alias("total"),
        ).first()

        if (stats["row_count"], stats["total"]) != (100, 5050):
            raise RuntimeError("Unexpected Spark SQL result")

        summary = (
            source
            .withColumn("bucket", (F.col("id") % 4).cast("int"))
            .groupBy("bucket")
            .agg(
                F.count("*").alias("row_count"),
                F.sum("id").alias("total"),
            )
        )

        actual = sorted(
            (row["bucket"], row["row_count"], row["total"])
            for row in summary.collect()
        )
        expected = [
            (0, 25, 1300),
            (1, 25, 1225),
            (2, 25, 1250),
            (3, 25, 1275),
        ]
        if actual != expected:
            raise RuntimeError("Unexpected grouped result: " + repr(actual))

        print("SUMMARY=" + json.dumps(actual), flush=True)

        if args.output_uri:
            summary.write.mode("errorifexists").parquet(args.output_uri)
            restored = spark.read.parquet(args.output_uri)
            restored_rows = sorted(
                (row["bucket"], row["row_count"], row["total"])
                for row in restored.collect()
            )
            if restored_rows != expected:
                raise RuntimeError("Parquet readback mismatch")
            print("IO_READBACK=PASS", flush=True)
        else:
            print("IO_READBACK=NOT_REQUESTED", flush=True)

        print("COMPUTE_CHECK=PASS", flush=True)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
```

Chương trình cố ý không gọi `.master("local[...]")` trong mã. Môi trường thực thi được chọn khi submit để cùng mã có thể chuyển sang cluster.

Phần RDD buộc thực hiện hàm Python ở các partition, giúp phát hiện lỗi interpreter của worker. Phần Spark SQL kiểm tra xử lý JVM, tổng hợp và kết quả. Ghi/đọc Parquet là một lớp kiểm tra tùy chọn riêng.

Ứng dụng chỉ đưa bốn báo cáo partition và bốn hàng tổng hợp về driver. Việc `list(values)` trong hàm probe được chấp nhận vì mỗi partition chỉ có 25 số; không dùng mẫu này với partition lớn không giới hạn.

## 7. Chạy local mode và kiểm tra kết quả

Từ gốc workspace, tạo mã lần chạy mới và nơi lưu log:

```bash
cd "$SPARK_LAB_ROOT"
export SPARK_LAB_RUN_ID="local-001"

mkdir "$SPARK_LAB_ROOT/runs/$SPARK_LAB_RUN_ID"
mkdir -p "$SPARK_LAB_ROOT/events/local"
```

Lệnh `mkdir` cho thư mục run được dùng không có `-p` để nhận biết mã chạy đã tồn tại. Nếu có lỗi tồn tại, chọn một run ID mới và dùng nhất quán cho cả log lẫn output.

Chạy chương trình với hai luồng local:

```bash
set -o pipefail

if "$SPARK_HOME/bin/spark-submit"   --master 'local[2]'   --deploy-mode client   --driver-memory 1g   --conf spark.pyspark.python="$PYSPARK_PYTHON"   --conf spark.pyspark.driver.python="$PYSPARK_DRIVER_PYTHON"   --conf spark.sql.shuffle.partitions=2   --conf spark.local.dir="$SPARK_LAB_ROOT/scratch/local"   --conf spark.eventLog.enabled=true   --conf spark.eventLog.dir="file://$SPARK_LAB_ROOT/events/local"   "$SPARK_LAB_ROOT/apps/environment_probe.py"   --expected-master 'local[2]'   --run-id "$SPARK_LAB_RUN_ID"   --output-uri "file://$SPARK_LAB_ROOT/data/$SPARK_LAB_RUN_ID"   2>&1 | tee "$SPARK_LAB_ROOT/runs/$SPARK_LAB_RUN_ID/submit.log"
then
  printf 'SUBMIT_EXIT=PASS\n'
else
  printf 'SUBMIT_EXIT=FAILED; doc log truoc khi chay lai.\n' >&2
  exit 1
fi
```

`pipefail` giúp lỗi spark-submit không bị che bởi việc tee ghi log thành công. Các cờ của Spark đứng trước file ứng dụng; đối số `--run-id`, `--output-uri` đứng sau file và do chương trình Python xử lý.

Kỳ vọng nhận được:

```text
CONTEXT=... master "local[2]", spark_version "3.5.10" ...
WORKERS=... bốn báo cáo partition ...
SUMMARY=[[0, 25, 1300], [1, 25, 1225], [2, 25, 1250], [3, 25, 1275]]
IO_READBACK=PASS
COMPUTE_CHECK=PASS
SUBMIT_EXIT=PASS
```

Các hostname, pid, application_id, UI URL và phiên bản vá Python phụ thuộc máy. Không chép các giá trị đó từ một máy khác làm bằng chứng.

Đáp án số học:

- Dãy 1 đến 100 có 100 hàng, tổng `100 × 101 / 2 = 5050`.
- Mỗi bucket modulo 4 có 25 hàng.
- Tổng bốn bucket `1300 + 1225 + 1250 + 1275 = 5050`.

Một chuỗi PASS không chứng minh đã chạy nhiều máy. `local[2]` chỉ xác nhận đường thực thi cục bộ với bộ runtime đã chốt.

## 8. Kiểm tra Parquet, event log và UI theo đúng vai trò

Sau khi chương trình kết thúc, kiểm tra thư mục output:

```bash
find "$SPARK_LAB_ROOT/data/$SPARK_LAB_RUN_ID" -maxdepth 1 -type f -printf '%f\n'
find "$SPARK_LAB_ROOT/events/local" -maxdepth 2 -type f -printf '%P\n'
```

Spark ghi một **thư mục dữ liệu**, có thể gồm nhiều part file và tệp đánh dấu. Không kỳ vọng `--output-uri` là tên của một tệp Parquet đơn lẻ. Số tệp còn phụ thuộc partition và tối ưu hóa thực thi; điều kiện đúng của lab là đọc lại được bốn hàng tổng hợp đã xác định.

Event log phục vụ khôi phục giao diện lịch sử. Nó không thay thế log stdout/stderr của driver và executor khi chẩn đoán lỗi khởi động, Python hoặc thư viện.

Ứng dụng nhỏ có thể kết thúc trước khi người học mở được UI trực tiếp. Spark UI mặc định chỉ tồn tại khi SparkContext đang hoạt động; event log và History Server cho phép xem sau khi hoàn tất. [Giám sát và event log](https://spark.apache.org/docs/3.5.10/monitoring.html).

Để xem UI tương tác trong một phiên local riêng:

```bash
"$SPARK_HOME/bin/pyspark" --master 'local[2]'
```

Trong Python shell:

```python
print(spark.version)
print(sc.master)
print(sc.uiWebUrl)
print(spark.range(1, 101).selectExpr("sum(id)").first()[0])
```

Giữ shell mở khi xem URL UI được in; khi kết thúc dùng `spark.stop()` và thoát shell. Nếu cổng 4040 đã có ứng dụng khác, Spark có thể chọn cổng tiếp theo. Không mặc định mọi URL 4040 đều thuộc ứng dụng vừa submit.

Trên WSL2, trình duyệt Windows có thể truy cập dịch vụ Linux tùy cấu hình mạng. Nếu không truy cập được UI, kiểm tra cổng và đường truy cập từ host; đừng kết luận ứng dụng tính toán sai chỉ vì trang web chưa mở.

## 9. Chuẩn bị Standalone một máy với tiến trình riêng

Mục tiêu là quan sát master, worker và executor tách khỏi driver nhưng vẫn giữ mạng và file trong một máy. Đây là mô hình lab, chưa xác nhận tính sẵn sàng của một cluster nhiều máy.

Trước khi chạy daemon:

- Dừng phiên PySpark local riêng nếu không còn cần để tránh cạnh tranh tài nguyên.
- Kiểm tra 7077, 7078, 8080 và 8081 chưa bị một dịch vụ khác dùng.
- Chỉ chạy trong máy/VM lab có truy cập mạng được giới hạn; không để các listener Spark của ví dụ này tiếp nhận kết nối từ mạng không tin cậy.
- Không thay cấu hình của một Standalone cluster đang được dùng chung.

Ví dụ kiểm tra listener trên Ubuntu:

```bash
ss -ltn
```

Tạo cấu hình riêng:

```bash
mkdir "$SPARK_LAB_ROOT/conf-standalone"
export SPARK_CONF_DIR="$SPARK_LAB_ROOT/conf-standalone"

mkdir -p   "$SPARK_LAB_ROOT/logs/standalone"   "$SPARK_LAB_ROOT/pids/standalone"   "$SPARK_LAB_ROOT/scratch/standalone"   "$SPARK_LAB_ROOT/runtime-worker"
```

Tạo `conf-standalone/spark-env.sh` bằng editor:

```bash
: "${SPARK_LAB_ROOT:?Can export SPARK_LAB_ROOT truoc khi khoi dong daemon}"
: "${JAVA_HOME:?Can export JAVA_HOME tro den JDK 17}"

export PYSPARK_PYTHON="$SPARK_LAB_ROOT/.venv/bin/python"
export SPARK_LOG_DIR="$SPARK_LAB_ROOT/logs/standalone"
export SPARK_PID_DIR="$SPARK_LAB_ROOT/pids/standalone"
export SPARK_LOCAL_DIRS="$SPARK_LAB_ROOT/scratch/standalone"
export SPARK_WORKER_DIR="$SPARK_LAB_ROOT/runtime-worker"

export SPARK_MASTER_HOST=127.0.0.1
export SPARK_MASTER_PORT=7077
export SPARK_MASTER_WEBUI_PORT=8080
```

Các biến trong file được giải quyết khi daemon khởi động. Do đó terminal gọi start-master/start-worker phải có SPARK_LAB_ROOT và JAVA_HOME đúng; nếu mở terminal mới phải khôi phục những biến đó.

Master/worker RPC của lab một máy dùng loopback. Không suy rằng cấu hình RPC này tự xác thực mọi UI hoặc mọi listener khác; duy trì giới hạn truy cập ở máy/VM lab. Spark không bật đầy đủ tính năng bảo mật mặc định, và cấu hình production cần được thiết kế theo mô hình triển khai. [Spark Security](https://spark.apache.org/docs/3.5.10/security.html).

## 10. Khởi động master và worker, xác nhận tài nguyên

Trên cùng terminal đã có các biến của lab:

```bash
"$SPARK_HOME/sbin/start-master.sh"   --host 127.0.0.1   --port 7077   --webui-port 8080
```

Đọc đường dẫn log được script in ra. Kiểm tra master UI qua `http://127.0.0.1:8080` và URL Spark master được báo. Địa chỉ submit của lab là:

```text
spark://127.0.0.1:7077
```

Đây không phải URL web. Không dùng `http://127.0.0.1:8080` cho `--master`.

Khởi động một worker:

```bash
"$SPARK_HOME/sbin/start-worker.sh"   --host 127.0.0.1   --port 7078   --webui-port 8081   --cores 2   --memory 2g   spark://127.0.0.1:7077
```

Kỳ vọng trong master UI có một worker ALIVE với tài nguyên đăng ký 2 core và 2 GiB memory. Đây là tài nguyên worker cho phép Spark cấp, không phải lượng RAM tổng của máy hoặc dung lượng đã sử dụng thực tế.

Tài liệu Standalone cung cấp các script start/stop cùng tham số tài nguyên của worker. Bài khởi động trực tiếp một worker để không phụ thuộc thiết lập SSH cho nhiều node. [Standalone mode](https://spark.apache.org/docs/3.5.10/spark-standalone.html).

Đọc log khi worker không xuất hiện:

```bash
find "$SPARK_LAB_ROOT/logs/standalone" -maxdepth 1 -type f -printf '%f\n'
```

Dùng tên tệp được tìm thấy hoặc được script in để đọc phần cuối log. Không chọn một log cũ khác chỉ vì có cùng chữ “worker”.

Các điều kiện độc lập cần xác nhận:

| Điều kiện | Bằng chứng |
|---|---|
| Master đang chạy | Listener, log và master UI |
| Worker kết nối master | Worker ALIVE trong master UI |
| Worker có tài nguyên | Số core/memory được đăng ký |
| Ứng dụng nhận executor | Cần submit và kiểm tra application/executor |
| Python worker hoạt động | Cần action Python trong chương trình probe |
| Đọc/ghi dữ liệu thành công | Cần bài kiểm tra I/O riêng |

Master UI có worker xanh chưa chứng minh đã chạy thành công một chương trình PySpark.

## 11. Submit cùng chương trình lên Standalone

Tạo mã chạy mới:

```bash
export SPARK_LAB_RUN_ID="standalone-001"
mkdir "$SPARK_LAB_ROOT/runs/$SPARK_LAB_RUN_ID"
mkdir -p "$SPARK_LAB_ROOT/events/standalone"
```

Submit với client deploy mode:

```bash
set -o pipefail

if "$SPARK_HOME/bin/spark-submit"   --master spark://127.0.0.1:7077   --deploy-mode client   --driver-memory 1g   --executor-memory 1g   --executor-cores 1   --total-executor-cores 2   --conf spark.driver.host=127.0.0.1   --conf spark.driver.bindAddress=127.0.0.1   --conf spark.pyspark.python="$SPARK_LAB_ROOT/.venv/bin/python"   --conf spark.pyspark.driver.python="$SPARK_LAB_ROOT/.venv/bin/python"   --conf spark.sql.shuffle.partitions=2   --conf spark.eventLog.enabled=true   --conf spark.eventLog.dir="file://$SPARK_LAB_ROOT/events/standalone"   "$SPARK_LAB_ROOT/apps/environment_probe.py"   --expected-master spark://127.0.0.1:7077   --run-id "$SPARK_LAB_RUN_ID"   --output-uri "file://$SPARK_LAB_ROOT/data/$SPARK_LAB_RUN_ID"   2>&1 | tee "$SPARK_LAB_ROOT/runs/$SPARK_LAB_RUN_ID/submit.log"
then
  printf 'SUBMIT_EXIT=PASS\n'
else
  printf 'SUBMIT_EXIT=FAILED; doc driver va executor log.\n' >&2
  exit 1
fi
```

Ở đây loopback hợp lệ vì mọi thành phần đều trên cùng máy. Các cấu hình driver loopback sẽ phải đổi khi executor ở máy khác.

Các giới hạn tài nguyên được đặt rõ cho lab nhỏ. `--total-executor-cores 2` giới hạn tổng core mà ứng dụng Standalone xin dùng; `--executor-cores 1` là số core mỗi executor. Không suy từ bốn partition đầu vào rằng bắt buộc có bốn executor hoặc bốn core chạy đồng thời.

Bằng chứng cần đọc:

- CONTEXT ghi master là `spark://127.0.0.1:7077`, không phải local.
- Master UI ghi nhận application đã được cấp tài nguyên.
- Application/worker log thể hiện executor được khởi động.
- WORKERS có các Python process chạy task và đúng Python 3.10.
- SUMMARY cùng giá trị như local.
- IO_READBACK và exit code đạt.

Không yêu cầu hostname khác nhau: đây là cluster một máy. Các Python worker PID có thể được tái sử dụng giữa task, và một ứng dụng nhỏ không bảo đảm mỗi executor đều nhận một task đủ để thấy trong bốn dòng probe. Xem thêm executor UI/log khi cần xác nhận tài nguyên thực tế.

Đường `file://...` ở bước này hoạt động vì driver và executor cùng nhìn một filesystem máy lab. Thành công đó chưa chứng minh cùng URI có thể dùng trên cluster nhiều máy.

## 12. Giữ cấu hình tách khỏi mã và khôi phục terminal mới

Mỗi môi trường nên có thư mục cấu hình riêng, thay vì sửa master trong ứng dụng. Lab đã dùng `SPARK_CONF_DIR` để tách cấu hình Standalone khỏi gói runtime.

Khi mở terminal Bash mới ở gốc workspace, khôi phục các biến:

```bash
export SPARK_LAB_ROOT="$(pwd -P)"
export SPARK_HOME="$SPARK_LAB_ROOT/runtime/spark-3.5.10-bin-hadoop3"
export SPARK_CONF_DIR="$SPARK_LAB_ROOT/conf-standalone"

export JAVA_HOME="$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")"
export PYSPARK_PYTHON="$SPARK_LAB_ROOT/.venv/bin/python"
export PYSPARK_DRIVER_PYTHON="$SPARK_LAB_ROOT/.venv/bin/python"
export PATH="$SPARK_HOME/bin:$PATH"

"$JAVA_HOME/bin/java" -version
"$PYSPARK_PYTHON" --version
"$SPARK_HOME/bin/spark-submit" --version
```

Chỉ dùng đoạn này khi cwd thực sự là gốc lab. Nếu terminal đang ở nơi khác, đặt SPARK_LAB_ROOT bằng đường dẫn tuyệt đối đã ghi trước đó.

Có thể tạo `spark-defaults.conf` trong thư mục cấu hình để giữ các giá trị chung, ví dụ:

```text
spark.sql.shuffle.partitions 2
spark.dynamicAllocation.enabled false
```

Không đặt `spark.master local[2]` vào một file chung rồi quên rằng môi trường cluster cũng đọc file đó. Bài tiếp tục truyền `--master` rõ trong mỗi lệnh.

Phân biệt các lớp cấu hình:

| Nơi đặt | Phù hợp cho |
|---|---|
| Biến môi trường mỗi máy | JAVA_HOME, Python, scratch, môi trường daemon |
| spark-defaults.conf hoặc properties file | Giá trị mặc định của ứng dụng |
| spark-submit | Master, deploy mode, tài nguyên và giá trị thay theo lượt chạy |
| SparkSession/SparkConf trong mã | Tham số ứng dụng cần kiểm soát bằng mã, tránh gắn cứng hạ tầng |
| Cấu hình của cluster manager | Queue, container, volume, quota và chính sách cấp tài nguyên |

Cấu hình được đặt trong mã có thể ghi đè lựa chọn bên ngoài theo quy tắc Spark; một số tham số khởi động như bộ nhớ driver phải được đặt trước khi JVM driver bắt đầu. Kiểm tra cấu hình hiệu lực thay vì chỉ đọc một file. [Cấu hình Spark](https://spark.apache.org/docs/3.5.10/configuration.html).

Không in toàn bộ môi trường hoặc SparkConf vào báo cáo nếu có thể chứa token, khóa lưu trữ hoặc thông tin kết nối. Ghi danh sách thuộc tính cần cho phép kiểm tra và che dữ liệu nhạy cảm phù hợp.

## 13. Mở rộng Standalone sang nhiều máy: mạng và vị trí driver

Một topology ví dụ:

| Vai trò | Tên minh họa | Yêu cầu |
|---|---|---|
| Máy submit/driver client | spark-gateway.lab | Luôn hoạt động trong thời gian job và executor truy cập được |
| Master | spark-master.lab | Driver và worker kết nối được master RPC |
| Worker 1 | spark-worker-1.lab | Có runtime, Python, scratch và tài nguyên được cấp |
| Worker 2 | spark-worker-2.lab | Cùng bộ phiên bản, kết nối được các thành phần liên quan |
| Lưu trữ | Endpoint được cấp riêng | Driver/executor có connector, danh tính và quyền phù hợp |

Các tên `.lab` là giá trị minh họa cần thay bằng hostname thật. Tên phải phân giải nhất quán trên các máy. Không dùng `127.0.0.1` cho master hoặc driver khi các thành phần cần gọi qua máy khác: ở mỗi máy, địa chỉ đó chỉ trỏ về chính máy ấy.

Trước khi dùng nhiều máy, quản trị viên chuẩn bị mạng riêng và cấu hình truy cập, xác thực/mã hóa phù hợp với môi trường. Không sao chép nguyên cấu hình một máy vào một mạng mở.

Các đường liên lạc cần được thiết kế:

```mermaid
flowchart LR
    G[Gateway: driver] --> M[Master RPC]
    W1[Worker 1] --> M
    W2[Worker 2] --> M
    E1[Executor 1] <--> G
    E2[Executor 2] <--> G
    E1 <--> E2
    G --> S[Lưu trữ và metadata]
    E1 --> S
    E2 --> S
```

Mở được cổng master chưa đủ. Executor còn cần liên lạc driver và các đường dữ liệu cần thiết; driver client ở laptop sau NAT thường gây lỗi khi executor gọi ngược lại.

Một số nhóm cổng thường phải xét theo phiên bản và cấu hình: master RPC, worker RPC, driver RPC, block transfer giữa các tiến trình, UI cho người vận hành. UI 8080 không thay cho RPC 7077. Dùng danh sách cổng đã được chốt cho deployment thực tế; không mở toàn bộ firewall để thử.

Trên mỗi node, cài đúng gói Spark, JDK và môi trường Python; chuẩn bị cấu hình node đã được quản trị. Ví dụ khởi động theo máy, với SPARK_HOME/SPARK_CONF_DIR tương ứng:

```bash
# Tren may master, gia tri la hostname that cua master.
"$SPARK_HOME/sbin/start-master.sh"   --host spark-master.lab   --port 7077   --webui-port 8080
```

```bash
# Tren worker 1, dung hostname cua worker 1.
"$SPARK_HOME/sbin/start-worker.sh"   --host spark-worker-1.lab   --port 7078   --webui-port 8081   --cores 2   --memory 2g   spark://spark-master.lab:7077
```

Worker 2 dùng hostname của worker 2 trong lệnh tương tự. Những lệnh này chỉ trình bày phần vai trò và tài nguyên; cấu hình bảo mật/mạng đã chuẩn bị vẫn phải được nạp qua môi trường node. Không dùng thư mục conf-standalone có SPARK_MASTER_HOST loopback của lab một máy cho topology này.

Trước tiên submit **không yêu cầu I/O** để cô lập lỗi tính toán:

```bash
"$SPARK_HOME/bin/spark-submit"   --master spark://spark-master.lab:7077   --deploy-mode client   --driver-memory 1g   --executor-memory 1g   --executor-cores 1   --total-executor-cores 2   --conf spark.driver.host=spark-gateway.lab   --conf spark.driver.bindAddress=0.0.0.0   --conf spark.pyspark.driver.python=/opt/spark-python/bin/python   --conf spark.pyspark.python=/opt/spark-python/bin/python   "$SPARK_LAB_ROOT/apps/environment_probe.py"   --expected-master spark://spark-master.lab:7077   --run-id multinode-compute-001
```

Đường `/opt/spark-python/bin/python` trong mẫu là một quy ước **phải được tạo sẵn** trên gateway và các worker với Python 3.10 tương thích. Nếu môi trường thực khác, thay bằng đường đã cấp hoặc chọn cơ chế đóng gói Python phù hợp.

`spark.driver.host` là địa chỉ được quảng bá cho phía cần liên lạc driver. `bindAddress` là địa chỉ lắng nghe trên máy driver; `0.0.0.0` không phải hostname executor có thể dùng để kết nối. Giá trị bind rộng trong mẫu chỉ dùng cùng chính sách mạng và cấu hình bảo vệ đã chuẩn bị.

Với ứng dụng nhỏ, một số worker có thể không nhận task dù đã đăng ký. Dùng master/application UI để xác nhận executor được cấp; nếu mục tiêu bắt buộc chứng minh nhiều node thực sự chạy task, cần bài probe có đủ công việc đại diện và ghi hostname/task thực tế, không chỉ nhìn số worker ALIVE.

## 14. Lưu trữ: file cục bộ không tự trở thành dữ liệu dùng chung

Spark gửi mã và lập lịch task; nó không tự biến filesystem của máy submit thành một filesystem chung cho mọi executor.

| Loại đường dẫn | Cách hiểu | Điều kiện |
|---|---|---|
| file:///... | File trên máy/namespace filesystem của tiến trình đọc | Các máy khác không tự có cùng dữ liệu |
| hdfs://... | Dữ liệu qua HDFS endpoint | Hadoop config, DNS, quyền và dịch vụ HDFS hợp lệ |
| s3a://... | Dữ liệu qua connector tương ứng | Connector/JAR, endpoint và danh tính được cấu hình đúng |
| Đường dùng volume/mount | Dữ liệu theo bố trí mount | Driver và executor nhìn đúng nội dung với quyền phù hợp |
| local:///... trong một số lệnh Kubernetes | Tài nguyên đã có trong image/container | Không tương đương file cục bộ của laptop |

Đặc biệt, file output đã ghi trên worker A không tự xuất hiện tại cùng đường dẫn của worker B. Cùng một chuỗi `/data/orders` không chứng minh cùng một tập dữ liệu.

Chương trình probe tách I/O khỏi compute bằng `--output-uri`. Sau khi multinode compute đạt, chạy lại với một URI mới ở nơi lưu trữ dùng chung đã được cấp, ví dụ:

```text
--output-uri hdfs://namenode.lab:8020/labs/team_a/environment-probe/run-001
```

Đây chỉ là ví dụ hình dạng URI. Nó không dựng NameNode, không tạo quyền ghi và không xác minh rằng port 8020 là cổng của HDFS thực tế. Dùng URI thật do nền tảng cung cấp.

Cần kiểm tra cả bốn bước:

1. Driver nhận diện được filesystem và metadata.
2. Executor ghi được các part file.
3. Commit đầu ra hoàn tất theo cơ chế của filesystem/định dạng.
4. Một lượt đọc lại qua Spark trả về đúng bốn hàng tổng hợp.

Không dùng write mode overwrite để vượt qua output đã tồn tại trong bài kiểm tra môi trường. Mỗi run có đường dẫn mới và `errorifexists` giúp phát hiện dùng nhầm output cũ.

Một bài kiểm tra output Parquet chưa xác nhận mọi đặc tính của một lakehouse table. Delta, Iceberg hoặc Hudi còn cần runtime/connector, catalog, cấu hình transaction và tương thích Spark/Scala riêng. Chỉ bổ sung định dạng đó sau khi môi trường Spark và lưu trữ cơ bản đã chạy được, rồi kiểm tra read/write/commit theo tài liệu đúng phiên bản.

Event log cũng cần nơi mà driver ghi được và History Server đọc được. Nếu driver ở nhiều máy hoặc có cluster deploy mode, một đường local cố định trên gateway có thể không còn đúng nơi log được tạo.

## 15. Đóng gói mã Python và thư viện của executor

Có ba nhóm cần quản lý riêng:

| Nhóm | Ví dụ | Cách cung cấp |
|---|---|---|
| Mã Python thuần của ứng dụng | Module helper, package nội bộ | --py-files, zip/package hoặc image phù hợp |
| Python interpreter và thư viện ngoài | Python, pandas, pyarrow, thư viện native | Cài đồng nhất, môi trường đóng gói hoặc image |
| Thư viện JVM/connector | JDBC, connector storage, format bảng | JAR/package đúng nhánh Spark/Scala và cấu hình classpath |

`--py-files` hỗ trợ các tệp Python/zip/egg nhưng không phải cách phân phối mọi wheel hoặc thư viện native. Một môi trường virtualenv đóng gói cũng có yêu cầu về interpreter và hệ điều hành các node; không coi việc sao chép thư mục venv là giải pháp di động cho mọi máy. [Quản lý Python package của Spark 3.5.10](https://raw.githubusercontent.com/apache/spark/v3.5.10/python/docs/source/user_guide/python_packaging.rst).

Ví dụ nhỏ tùy chọn để kiểm tra module riêng. Tạo `apps/bucket_labels.py`:

```python
def bucket_label(value):
    return "B" + str(value % 2)
```

Tạo `apps/dependency_probe.py`:

```python
from pyspark.sql import SparkSession


def label_in_worker(value):
    from bucket_labels import bucket_label
    return bucket_label(value)


spark = SparkSession.builder.appName("dependency-probe").getOrCreate()
try:
    observed = sorted(
        spark.sparkContext.parallelize([1, 2, 3, 4], 4)
        .map(label_in_worker)
        .collect()
    )
    if observed != ["B0", "B0", "B1", "B1"]:
        raise RuntimeError("Dependency probe mismatch")
    print("PYTHON_MODULE_CHECK=PASS", flush=True)
finally:
    spark.stop()
```

Trên Standalone một máy đã chạy, gửi helper rõ ràng:

```bash
"$SPARK_HOME/bin/spark-submit"   --master spark://127.0.0.1:7077   --deploy-mode client   --executor-memory 1g   --executor-cores 1   --total-executor-cores 2   --conf spark.pyspark.python="$SPARK_LAB_ROOT/.venv/bin/python"   --conf spark.pyspark.driver.python="$SPARK_LAB_ROOT/.venv/bin/python"   --py-files "$SPARK_LAB_ROOT/apps/bucket_labels.py"   "$SPARK_LAB_ROOT/apps/dependency_probe.py"
```

Import helper được đặt trong hàm task để kiểm tra ở Python worker. Import thành công trên driver không đủ nếu executor thiếu module.

Không đặt mật khẩu, khóa truy cập hoặc file credential vào zip dùng `--py-files`. Cung cấp danh tính theo cơ chế bảo mật của nền tảng. Khi dùng JAR/connector, khóa phiên bản và kiểm tra phụ thuộc thay vì thêm nhiều JAR ngẫu nhiên cho đến khi hết ClassNotFoundException.

## 16. Chuyển sang YARN hoặc Kubernetes khi đã có hạ tầng

Không cần dựng mọi cluster manager để học xử lý dữ liệu. Chọn hệ quản lý theo nền tảng được cấp; giữ chương trình kiểm tra và các tiêu chí kết quả nhất quán.

### YARN đã được quản trị

Cần có Hadoop client configuration đúng cluster, quyền tài khoản/queue, storage và runtime Python trên các container. Master URL dùng `yarn`; địa chỉ ResourceManager được lấy từ cấu hình Hadoop. Cluster mode đặt driver vào ApplicationMaster do YARN quản lý. [Spark trên YARN](https://spark.apache.org/docs/3.5.10/running-on-yarn.html).

Mẫu submit, chỉ dùng khi các đường và queue đã được cấp:

```bash
export HADOOP_CONF_DIR=/etc/hadoop/conf
unset PYSPARK_DRIVER_PYTHON

"$SPARK_HOME/bin/spark-submit"   --master yarn   --deploy-mode cluster   --queue team_a_lab   --driver-memory 1g   --executor-memory 1g   --executor-cores 1   --num-executors 2   --conf spark.pyspark.python=/opt/spark-python/bin/python   "$SPARK_LAB_ROOT/apps/environment_probe.py"   --expected-master yarn   --run-id yarn-compute-001
```

Đường Python phải tồn tại ở nơi driver và executor YARN chạy. File `HADOOP_CONF_DIR` và queue mẫu không tự có trên máy lab một node.

Không giữ `PYSPARK_DRIVER_PYTHON` trỏ đến venv cục bộ của gateway khi driver chuyển sang cluster mode. Theo dõi application ID và đọc log YARN của đúng lần chạy; shell phía submit không phải lúc nào cũng là nơi chứa toàn bộ log driver.

### Kubernetes đã được quản trị

Cần Kubernetes API và context đúng, namespace/quota, service account/RBAC, image Spark/Python phù hợp, mạng pod và lưu trữ. Driver và executor chạy trong pod; image phải có các runtime cần thiết. [Spark trên Kubernetes](https://spark.apache.org/docs/3.5.10/running-on-kubernetes.html).

Mẫu lệnh thể hiện cấu trúc, không phải một cluster sẵn dùng:

```bash
unset PYSPARK_DRIVER_PYTHON
export SPARK_LAB_K8S_MASTER='k8s://https://api.lab.example:6443'

"$SPARK_HOME/bin/spark-submit"   --master "$SPARK_LAB_K8S_MASTER"   --deploy-mode cluster   --name environment-probe   --conf spark.kubernetes.namespace=spark-lab   --conf spark.kubernetes.authenticate.driver.serviceAccountName=spark-runner   --conf spark.kubernetes.container.image=registry.lab.example/spark-python:3.5.10-py310   --conf spark.executor.instances=2   --conf spark.executor.cores=1   --conf spark.executor.memory=1g   --conf spark.pyspark.python=/usr/bin/python3.10   local:///opt/spark/apps/environment_probe.py   --expected-master "$SPARK_LAB_K8S_MASTER"   --run-id k8s-compute-001
```

Registry, image tag, đường ứng dụng, Python và địa chỉ API đều là ví dụ cần thay bằng tài nguyên thực được cấp. Ứng dụng được ghi trong image tại đường `local:///` đó; nó không tự lấy file apps trên laptop.

Chương trình probe giữ kiểm tra Spark 3.5.10/Python 3.10 nên image khác bộ này sẽ bị từ chối có chủ đích. Không xóa assertion chỉ để ẩn việc runtime ngoài dự kiến; quyết định bộ phiên bản mới rồi cập nhật môi trường và kỳ vọng cùng nhau.

Ở cả hai nền tảng, trước hết kiểm tra compute không I/O, sau đó kiểm tra storage với URI mới. Việc submit được chấp nhận chưa đồng nghĩa driver đã chạy, executor đã được cấp hoặc job đã hoàn tất.

## 17. Chẩn đoán lỗi theo lớp thay vì cài lại toàn bộ

Khi có lỗi, giữ lệnh submit, run ID, phiên bản và log trước khi thay cấu hình. Chọn một thay đổi để kiểm chứng mỗi lần.

| Dấu hiệu | Lớp cần kiểm tra trước | Hành động |
|---|---|---|
| java không chạy hoặc sai phiên bản | JDK/PATH/JAVA_HOME | Kiểm tra binary thực tế và Java được daemon dùng |
| Java gateway exited | Khởi động JVM driver | Đọc lỗi đầu tiên trong stderr, Java, quyền và tham số JVM |
| Python worker failed to connect | Interpreter/mạng/quyền | Kiểm tra Python trên executor, log worker, hostname và bind |
| Python version mismatch | Driver và worker | Đối chiếu minor version và đường executable ở cả hai |
| Worker không xuất hiện trong master | Daemon/mạng/master URL | Kiểm tra log worker, DNS và RPC URL |
| Worker ALIVE nhưng ứng dụng chờ tài nguyên | Tài nguyên/scheduler | So yêu cầu core/memory với tài nguyên còn lại và chính sách |
| Executor khởi động rồi thoát | Runtime/quyền/dependency | Đọc stdout/stderr executor của đúng application |
| ModuleNotFoundError chỉ trên task | Python dependency executor | Kiểm tra --py-files, package hoặc image trên worker |
| FileNotFound chỉ trên một số task | File cục bộ/mount/storage | Xác nhận nơi file tồn tại và URI được từng executor đọc |
| No FileSystem for scheme | Connector/classpath | Kiểm tra connector cùng version và cấu hình scheme |
| Permission denied khi ghi | Danh tính/quyền/output path | Kiểm tra vai trò tiến trình và quyền đường đích |
| Output already exists | Run ID và write mode | Chọn output mới; giữ output cũ để điều tra |
| UI không mở nhưng job thành công | Đường truy cập UI | Kiểm tra driver URL, cổng, ứng dụng đã dừng và event log |
| Standalone Python báo không hỗ trợ cluster mode | Deploy mode | Dùng client mode hoặc hệ quản lý hỗ trợ Python cluster mode |
| Kết quả sum sai dù môi trường chạy | Mã/dữ liệu | Kiểm tra input và logic; không chỉ tăng memory để chữa |

Lỗi Java gateway là một lớp bao nhiều nguyên nhân, không phải chẩn đoán cuối. Tương tự, thông báo mất executor có thể là hậu quả của OOM, mất tiến trình hoặc lỗi node. Đọc nguyên nhân đầu tiên có liên quan và mã thoát, không chỉ dòng cuối stack trace.

Một trình tự thu hẹp:

```text
Runtime binary đúng?
→ Driver khởi động?
→ Master/cluster manager nhận ứng dụng?
→ Có executor?
→ Task Python chạy?
→ Spark SQL đúng?
→ Ghi/đọc storage đúng?
→ Log và quan sát giữ được?
```

Các kiểm tra nguồn lệnh và tiến trình trên Ubuntu lab:

```bash
"$JAVA_HOME/bin/java" -version
"$PYSPARK_PYTHON" -c 'import sys; print(sys.version); print(sys.executable)'
"$SPARK_HOME/bin/spark-submit" --version
jps -l
ss -ltn
```

Một cảnh báo thư viện Hadoop native không tự đồng nghĩa mọi phép Spark đã thất bại, cũng không được dùng để bỏ qua một lỗi native có ảnh hưởng chức năng cần dùng. Phân biệt warning với lỗi thực thi, rồi chạy bài kiểm tra đúng filesystem và tính năng yêu cầu.

Trên Windows native, đừng tải một binary Hadoop helper không rõ nguồn chỉ vì một hướng dẫn chung nhắc đến nó. Đọc đúng lỗi và chọn runtime/phương án đóng gói được quản lý; lộ trình Bash của bài có thể dùng trong Linux VM/WSL2 để giữ môi trường nhất quán.

Nếu thay biến môi trường của worker, executor đang chạy không tự nhận lại mọi giá trị. Khởi động lại đúng daemon/ứng dụng thuộc lab khi cần, rồi dùng run ID mới. Không dừng daemon dùng chung của một cluster khác.

## 18. Xem lịch sử và dừng tài nguyên lab đúng phạm vi

Để xem application Standalone một máy sau khi kết thúc, dùng event log đã được ghi tại mục 11.

Trong terminal có SPARK_HOME, SPARK_CONF_DIR và các biến của lab:

```bash
export SPARK_HISTORY_OPTS="-Dspark.history.fs.logDirectory=file://$SPARK_LAB_ROOT/events/standalone -Dspark.history.ui.port=18080"

"$SPARK_HOME/sbin/start-history-server.sh"
```

Mở `http://127.0.0.1:18080` theo đường truy cập phù hợp máy lab. Nếu chưa thấy application, kiểm tra đúng thư mục event, quyền đọc, log History Server và khoảng cập nhật. History Server đọc event log, không tự dựng lịch sử chỉ từ submit.log.

Ở lab này driver ghi event log trên cùng máy History Server nên file URI phù hợp. Khi chuyển sang driver trên máy khác, dùng nơi log được quản lý mà cả driver và History Server truy cập được.

Không để UI/log của bài trên mạng không tin cậy. Đây là nơi có thể lộ tên ứng dụng, đường dẫn và thông tin thực thi; áp dụng chính sách truy cập của môi trường cần dùng, không mặc định UI là chỉ đọc vô hại.

Khi đã lưu bằng chứng, dừng đúng các dịch vụ lab một máy đã khởi động:

```bash
"$SPARK_HOME/sbin/stop-history-server.sh"
"$SPARK_HOME/sbin/stop-worker.sh"
"$SPARK_HOME/sbin/stop-master.sh"
```

Chỉ gọi stop-history-server nếu đã khởi động nó. Giữ cùng SPARK_CONF_DIR và SPARK_PID_DIR của lab để script nhận đúng pid. Nếu các giá trị môi trường không còn rõ, kiểm tra lại thay vì gọi kill theo một mẫu tên chung.

Kiểm tra sau dừng:

```bash
jps -l
ss -ltn
```

Kỳ vọng master/worker/history của lab không còn chạy. Các tiến trình Java khác của máy có thể vẫn hợp lệ; không xóa hoặc dừng chúng để làm danh sách trống.

Ứng dụng probe tự `spark.stop()` trong finally, nhưng việc dừng ứng dụng không tự dừng Standalone master và worker daemon. Ngược lại, dừng worker trước khi application hoàn tất có thể khiến job lỗi.

Giữ lại chương trình, checksum, log và kết quả nếu cần đánh giá. Bài không yêu cầu xóa đệ quy workspace. Khi muốn dọn thủ công, xác nhận đường tuyệt đối thuộc lab và không còn tác vụ dùng dữ liệu đó; đặc biệt phân biệt scratch với output hoặc event log cần giữ.

## 19. Tiêu chí môi trường sẵn sàng cho bài thực hành dữ liệu

Không cần mọi hệ quản lý đều PASS để hoàn thành lộ trình. Một người chỉ có máy cá nhân có thể hoàn thành local và Standalone một máy, đồng thời ghi phần nhiều node/YARN/Kubernetes là chưa thực hiện.

Ma trận kiểm tra:

| Hạng mục | Local | Standalone một máy | Nhiều máy |
|---|---|---|---|
| Runtime được chốt | Spark/Java/Python rõ | Daemon và ứng dụng cùng bộ | Mỗi node/image được kiểm soát |
| Master thực tế | local[2] | spark://loopback:7077 | Master thật theo deployment |
| Python worker | Đúng interpreter | Chạy trong task executor | Worker trên node được quan sát |
| Tính toán | 100 hàng, tổng 5050 | Cùng kết quả | Cùng kết quả |
| Nhóm dữ liệu | 4 bucket đúng | Cùng kết quả | Cùng kết quả |
| Storage | Ghi/đọc file lab | Cùng filesystem máy | URI dùng chung và quyền hợp lệ |
| Quan sát | Driver log/event log | Thêm master/worker/executor | Đường log tập trung/cluster manager |
| Dừng tài nguyên | Ứng dụng đã dừng | Daemon lab đã dừng khi xong | Theo quyền và quy trình nền tảng |

Phân biệt các kết luận:

- Import PySpark đạt: xác nhận Python tìm thấy thư viện ở nơi kiểm tra.
- SparkSession tạo được: xác nhận một phần khởi động driver/runtime.
- Probe compute đạt: xác nhận task Python và Spark SQL cho tập nhỏ đã chạy đúng.
- Probe I/O đạt: xác nhận đường ghi/đọc thử đã dùng được trong lượt chạy.
- Cluster nhiều node được xác minh: cần bằng chứng executor/task trên các node liên quan, không chỉ master UI.
- Sẵn sàng production: còn phụ thuộc workload, bảo mật, lịch vận hành, quan sát, khôi phục, quyền và năng lực được đánh giá riêng.

Một smoke test 100 số không đo năng lực xử lý hàng TB, độ ổn định lâu dài hay đầy đủ connector của một lakehouse. Nó cung cấp điểm kiểm tra nhỏ, nhanh và có đáp án rõ để tách lỗi môi trường khỏi lỗi bài toán dữ liệu.

Ghi lại môi trường dưới dạng hồ sơ:

```text
Ngay, nguoi thuc hien, may/VM/cluster:
He dieu hanh va kien truc:
Spark version va ten goi:
Nguon tai, checksum va ket qua xac minh:
Java binary va version:
Python driver/worker: version, duong executable:
SPARK_HOME va thu muc cau hinh:
Master, deploy mode va application_id:
Tai nguyen yeu cau / tai nguyen thuc te:
Run ID va lenh submit:
Compute: row count, sum, grouped result:
Storage URI va readback:
Log driver/executor/event log va UI:
Cac node thuc su da chay task:
Cac phan chua thuc hien:
Trang thai tai nguyen sau khi ket thuc:
```

Không ghi bí mật vào hồ sơ. Với đường dẫn và hostname nội bộ, lưu theo nơi được phép chia sẻ của nhóm.

Để tái lập, giữ cả mã ứng dụng và cấu hình cần thiết. Chỉ có `pip freeze` không mô tả được JDK, Spark distribution, Hadoop connector, danh tính storage, network và tài nguyên cluster.

## 20. Bài tập và tự đối chiếu

### Đề bài

1. `local[2]` có tạo hai worker node không? Muốn khẳng định ứng dụng dùng Standalone thì cần nhìn giá trị nào trong CONTEXT?
2. Vì sao chương trình không gắn cứng master trong SparkSession builder?
3. Tính độc lập số hàng, tổng dãy 1–100 và bốn tổng theo modulo 4.
4. Master UI có worker ALIVE nhưng probe báo ModuleNotFoundError trong task. Điều gì đã được xác nhận và phần nào còn lỗi?
5. Một job Spark SQL range chạy được, nhưng RDD map Python không chạy. Vì sao probe phải có cả hai phần?
6. Lệnh được đổi từ local sang Standalone Python với deploy-mode cluster và bị từ chối. Cách sửa đúng theo nhánh Spark của bài là gì?
7. Vì sao `spark.driver.host=127.0.0.1` hoạt động ở lab một máy nhưng thường sai với executor ở máy khác?
8. Parquet local được đọc lại thành công ở Standalone một máy. Có thể dùng nguyên file URI đó trên nhiều worker và kết luận là shared storage không?
9. Một bảng tổng hợp ghi ra nhiều part file thay vì một tệp. Có phải bài kiểm tra thất bại không? Điều kiện đúng cần dùng là gì?
10. `--py-files` có thay thế việc cung cấp Python interpreter và mọi thư viện native không?
11. Nếu log được pipe qua tee và không bật pipefail, có thể báo nhầm thành công trong tình huống nào?
12. UI 4040 biến mất sau chương trình. Cần chuẩn bị gì để xem lịch sử?
13. Mở terminal mới rồi không thấy SPARK_HOME. Có cần cài lại Spark không?
14. Hãy hoàn thành local và Standalone một máy nếu có môi trường phù hợp; ghi “chưa thực hiện” cho những phần chưa có hạ tầng. Không dùng kết quả kỳ vọng làm log thực nghiệm.

### Tự đối chiếu

1. Không. Đó là hai luồng cục bộ. Với Standalone phải thấy master dạng spark://... của lần submit, cùng bằng chứng application/executor phù hợp.
2. Để lựa chọn hạ tầng nằm ở bước triển khai và cùng mã có thể chạy trên môi trường khác. Gắn cứng local có thể khiến cờ submit hoặc kỳ vọng vận hành bị sai lệch.
3. Có 100 hàng, tổng 5050. Bucket 0 = 1300, bucket 1 = 1225, bucket 2 = 1250, bucket 3 = 1275; mỗi bucket 25 hàng.
4. Worker đã đăng ký với master. Chưa xác nhận dependency task Python đầy đủ; cần kiểm tra package/interpreter trên executor và cách phân phối mã.
5. Spark SQL có thể chạy bằng JVM mà không dùng đường thực thi Python worker cần cho các phép Python khác. Bài cần kiểm tra cả hai lớp để không bỏ sót lỗi worker.
6. Dùng Standalone client mode cho ứng dụng Python của lab, giữ driver ở gateway truy cập được. Nếu cần Python cluster mode, chọn nền tảng hỗ trợ như YARN/Kubernetes và chuẩn bị theo mô hình đó.
7. Loopback trên worker khác trỏ về chính worker, không trỏ tới driver ở gateway. Cần một địa chỉ driver có thể được phân giải và truy cập từ executor, cùng bind/network phù hợp.
8. Không. File local thuộc filesystem nơi tiến trình chạy; cần nơi dùng chung được cấu hình đúng hoặc một mô hình mount có cùng nội dung và quyền đã xác minh.
9. Không nhất thiết. Điều kiện là ghi hoàn tất rồi Spark đọc lại đúng bốn hàng và các giá trị đã cho. Số part file không phải đáp án nghiệp vụ.
10. Không. Nó phân phối mã Python theo dạng được hỗ trợ, không cung cấp một runtime native đầy đủ cho mọi nền tảng.
11. spark-submit lỗi nhưng tee ghi log thành công, khiến trạng thái pipeline có thể phản ánh tee thay vì lỗi ứng dụng.
12. Bật event log trước khi chạy và cấu hình History Server đọc đúng nơi log. UI trực tiếp mặc định gắn với vòng đời ứng dụng.
13. Thường chỉ cần khôi phục biến và kiểm tra đường dẫn runtime đúng. Biến export của một terminal không tự xuất hiện ở terminal khác.
14. Báo cáo phải có application_id, cấu hình, log và kết quả quan sát thật; phần nhiều node chưa chạy không được ghi PASS.

Lộ trình thiết lập tốt đi từ một phép tính nhỏ có đáp án độc lập đến kiểm tra worker, storage và quan sát trên môi trường đích. Nhờ giữ cùng chương trình giữa local và cluster, người học có thể xác định lớp nào thay đổi khi chuyển hạ tầng và xử lý lỗi dựa trên bằng chứng.